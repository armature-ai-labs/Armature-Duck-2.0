"""Exact English posture commands over the existing robotd JSON-RPC contract."""
import json
import math
import re
import socket
import time
import os
import stat
import sys
import threading
from pathlib import Path
from contextlib import contextmanager
from pad_mapping import PAD_MAPPING

UPDATE_MARKER=Path('/run/microduck-updater/installing')
NATIVE_JOURNAL='/var/lib/microduck-helper/native-update/journal.json'
NATIVE_EXCLUSIONS=('/var/lib/microduck-helper/native-update/active',
    '/run/microduck-helper/native-update-restore', *(
    '/etc/systemd/system/'+unit+'.service.d/zzzzzzz-microduck-native-update.conf'
    for unit in ('robotd','padd','gamesir-xboxd','duck-echo')))


class NativeUpdateGuard:
    """Standalone mirror of helper.native_update_state's public busy contract.

    Never imports managed Studio code or runs sudo in the audio path. Metadata
    changes invalidate a bounded JSON cache, including atomic journal replacement.
    Contract tests compare every journal flag and exclusion with the helper.
    """
    def __init__(self, root='/'):
        self.root=Path(root)
        parts=NATIVE_JOURNAL.strip('/').split('/')
        self.parents=[self.root.joinpath(*parts[:i]) for i in range(1,len(parts))]
        self.path=self.root/NATIVE_JOURNAL.lstrip('/')
        self.exclusions=[self.root/p.lstrip('/') for p in NATIVE_EXCLUSIONS]
        self.key=None;self.busy=False;self.lock=threading.Lock()

    def active(self):
        with self.lock:
            try:
                metadata=[]
                for path in (*self.parents,self.path,*self.exclusions):
                    try:
                        st=path.lstat()
                        metadata.append((st.st_mode,st.st_uid,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns))
                    except FileNotFoundError: metadata.append(None)
                key=tuple(metadata)
                if key==self.key:return self.busy
                self.busy=self._read(metadata)
                self.key=key
                return self.busy
            except (OSError,ValueError,TypeError,AttributeError,RecursionError):
                self.key=None;self.busy=True;return True

    def _read(self, metadata):
        if self.root == Path('/') and not sys.platform.startswith('linux') and not (self.root / 'run/microduck-updater/installing').exists():
            return False
        journal=metadata[len(self.parents)]
        exclusions=any(item is not None for item in metadata[len(self.parents)+1:])
        for index,entry in enumerate(metadata[:len(self.parents)+1]):
            if entry is None:continue
            mode,uid,*_=entry
            kind=stat.S_ISREG if index==len(self.parents) else stat.S_ISDIR
            if not kind(mode) or (self.root==Path('/') and sys.platform.startswith('linux') and (uid!=0 or mode&0o022)):
                return True
        if journal is None:return exclusions
        if journal[3]>65536:return True
        descriptor=os.open(self.path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
        with os.fdopen(descriptor,'rb') as stream:
            raw=stream.read(65537)
        if len(raw)>65536:return True
        value=json.loads(raw)
        if (not isinstance(value,dict) or value.get('schema')!='microduck-native-update/1'
            or type(value.get('active')) is not bool
            or type(value.get('restore_pending',False)) is not bool
            or type(value.get('cleanup_pending',False)) is not bool
            or not re.fullmatch(r'[0-9a-f]{32}',value.get('transaction_id',''))
            or value.get('phase') not in ('prepared','guarding','guarded','replacing','replaced','verified_commissioning',
                'restoring_normal','verified_motion','factory_handoff_pending','completed','rolled_back',
                'recovering','old_restored','recovery_required')
            or (value.get('reason') is not None and (not isinstance(value['reason'],str) or len(value['reason'])>300))):
            return True
        return value['active'] or value.get('restore_pending',False) or value.get('cleanup_pending',False) or exclusions


NATIVE_GUARD=NativeUpdateGuard()

class UpdateLocked(RuntimeError): pass

def updates_allowed(): return not UPDATE_MARKER.exists() and not NATIVE_GUARD.active() and not PAD_MAPPING.blocked()

@contextmanager
def motion_lease(marker=UPDATE_MARKER,lock=None):
    """Finish existing actions before root's EX preflight; reject new actions."""
    marker=Path(marker);lock=Path(lock) if lock else marker.parent/'motion.lock'
    if PAD_MAPPING.blocked():raise UpdateLocked('controller mapping in progress')
    if marker.exists() or NATIVE_GUARD.active():raise UpdateLocked('software / native update in progress')
    descriptor=None
    try:
        try:descriptor=os.open(lock,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
        except FileNotFoundError:
            # Legacy installation without the updater has no update lease yet.
            if marker.exists() or NATIVE_GUARD.active():raise UpdateLocked('software / native update in progress')
        if descriptor is not None:
            import fcntl
            try:fcntl.flock(descriptor,fcntl.LOCK_SH|fcntl.LOCK_NB)
            except BlockingIOError:raise UpdateLocked('software update in progress') from None
        if marker.exists() or NATIVE_GUARD.active():raise UpdateLocked('software / native update in progress')
        if PAD_MAPPING.blocked():raise UpdateLocked('controller mapping in progress')
        yield
    finally:
        if descriptor is not None:os.close(descriptor)


# ---------------- Supported Voice Actions ----------------
SKILL_COMMANDS = {'roulade': 'roulade', 'ground_pick': 'ground_pick'}   # robot.do {skill}
SOUND_COMMANDS = {'chirp': 'chirp', 'greet': 'greet'}                   # robot.sound {tag}
HEAD_COMMANDS = ('nod', 'shake', 'tilt')                                # robot.head notifications
ALL_COMMANDS = ('sit', 'stand', 'walk', 'stop', 'roulade', 'ground_pick',
                'chirp', 'greet', 'nod', 'shake', 'tilt')

CUSTOM_MODELS = Path('/var/lib/microduck-studio/models')
_CUSTOM_TTL_S = 1.0
_custom_cache = {'at': -1e9, 'value': {}}
_custom_lock = threading.Lock()


def custom_skills():
    now = time.monotonic()
    with _custom_lock:
        if now - _custom_cache['at'] < _CUSTOM_TTL_S:
            return dict(_custom_cache['value'])
    found = {}
    try:
        for child in CUSTOM_MODELS.iterdir():
            if child.is_symlink() or not child.is_dir():
                continue
            meta = child / '.studio-model.json'
            try:
                if meta.is_symlink() or meta.stat().st_size > 64 << 10:
                    continue
                record = json.loads(meta.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if not isinstance(record, dict) or record.get('kind') != 'custom':
                continue
            command, skill = record.get('command'), record.get('skill')
            if (isinstance(command, str) and command.strip() and len(command.strip()) <= 20
                    and isinstance(skill, str) and re.fullmatch(r'custom_[a-f0-9]{8}', skill)
                    and (child / 'policy.onnx').is_file()):
                found[command.strip().lower()] = skill
    except OSError:
        found = {}
    with _custom_lock:
        _custom_cache['at'] = now
        _custom_cache['value'] = found
    return dict(found)

HEAD_TICK_S = 0.04                       # 25 Hz, matching pad_combo.TICK_S
NOD_AMP, NOD_PERIOD_S, NOD_TIMES = 0.5, 0.7, 2
SHAKE_AMP, SHAKE_PERIOD_S, SHAKE_TIMES = 0.6, 0.8, 2
TILT_AMP, TILT_S, TILT_RAMP_S = 0.4, 1.2, 0.25
HEAD_ZERO = {'neck_pitch': 0.0, 'head_pitch': 0.0, 'head_yaw': 0.0, 'head_roll': 0.0}

POLICY_START_S = 3.0
POLICY_RETRY_S = 0.5
_POLICY_SETTLING = ('cannot enter hold', 'confirming home', 'actual home', 'joint actual position',
                    'servo feedback', 'feedback stale', 'upright', 'return home', 'imu')


def _policy_settling(reason):
    """Return True when refusal indicates transient posture/feedback settling."""
    low = (reason or '').lower()
    return any(word in low for word in _POLICY_SETTLING)


def _policy_refusal(bus):
    """Extract robotd refusal string from busStatus."""
    if not isinstance(bus, dict):
        return None
    why = bus.get('last_enable_refusal')
    if isinstance(why, str) and why:
        return why
    guard = bus.get('home_start_guard')
    if isinstance(guard, dict):
        why = guard.get('reason')
        if isinstance(why, str) and why:
            return why
    return None


def head_seconds(command):
    """Duration in seconds for a head gesture command."""
    if command == 'nod':
        return NOD_PERIOD_S * NOD_TIMES
    if command == 'shake':
        return SHAKE_PERIOD_S * SHAKE_TIMES
    if command == 'tilt':
        return TILT_S
    return 0.0


def head_frame(command, t):
    """Compute head target dictionary at time t, or None if not a head gesture."""
    if command == 'nod':
        pitch = NOD_AMP * math.sin(2 * math.pi * t / NOD_PERIOD_S)
        return {'neck_pitch': 0.0, 'head_pitch': pitch, 'head_yaw': 0.0, 'head_roll': 0.0}
    if command == 'shake':
        yaw = SHAKE_AMP * math.sin(2 * math.pi * t / SHAKE_PERIOD_S)
        return {'neck_pitch': 0.0, 'head_pitch': 0.0, 'head_yaw': yaw, 'head_roll': 0.0}
    if command == 'tilt':
        total = TILT_S
        ramp = min(TILT_RAMP_S, total / 3)
        k = min(1.0, t / ramp) if t < total - ramp else max(0.0, (total - t) / ramp)
        return {'neck_pitch': 0.0, 'head_pitch': 0.0, 'head_yaw': 0.0, 'head_roll': TILT_AMP * k}
    return None


MIN_CONFIDENCE = 0.50

EXACT = {
    'sit': 'sit', 'sit down': 'sit',
    'stand': 'stand', 'stand up': 'stand', 'get up': 'stand', 'rise': 'stand',
    'walk': 'walk', 'walk forward': 'walk', 'step forward': 'walk', 'take a step': 'walk',
    'stop': 'stop', 'halt': 'stop', 'stop walking': 'stop', 'hold': 'stop',
    'roll': 'roulade', 'forward roll': 'roulade', 'roulade': 'roulade', 'somersault': 'roulade',
    'pick up': 'ground_pick', 'ground pick': 'ground_pick', 'bend down': 'ground_pick',
    'chirp': 'chirp', 'quack': 'chirp', 'speak': 'chirp',
    'greet': 'greet', 'say hello': 'greet', 'hello': 'greet', 'hi': 'greet',
    'nod': 'nod', 'nod head': 'nod',
    'shake': 'shake', 'shake head': 'shake',
    'tilt': 'tilt', 'tilt head': 'tilt',
}

NEGATIVE_RE = re.compile(r"\b(no|not|never|don't|dont|do not|cannot|can't|won't|wont)\b")
QUOTED_PREFIXES = ('repeat ', 'he said ', 'she said ', 'i said ', 'you said ')
SEQUENCE_RE = re.compile(r'\b(and then|then|after that)\b')
ADDRESS_RE = re.compile(r'\b(?:little duck|hey duck|duck duck|duck)\b')
MAX_COMMANDS_PER_UTTERANCE = 3


def _squash(text):
    """Collapse repeated spoken phrases such as 'stand up stand up' into 'stand up'."""
    words = text.split()
    while len(words) > 1:
        shrunk = False
        for cut in range(1, len(words) // 2 + 1):
            if len(words) % cut == 0:
                unit = words[:cut]
                if unit * (len(words) // cut) == words:
                    words, shrunk = unit, True
                    break
        if not shrunk:
            break
    return ' '.join(words)


def _match_clause(text):
    text = re.sub(r'\s+', ' ', text).strip()
    if text.startswith('please '):
        text = text[len('please '):].strip()
    if text.endswith(' please'):
        text = text[:-len(' please')].strip()
    if any(text.startswith(p) for p in QUOTED_PREFIXES):
        return None
    phrase = _squash(text)
    command = EXACT.get(phrase)
    if command:
        return command
    if phrase in custom_skills():
        return phrase
    return None


def parse_command(text, confidence):
    """Parse one utterance into a single action key, or None if unrecognized/unsafe."""
    commands = parse_commands(text, confidence)
    return commands[0] if len(commands) == 1 else None


def parse_commands(text, confidence):
    """Allow splitting complete commands on wake words; reject if any clause is unclear."""
    if (not isinstance(text, str) or not isinstance(confidence, (int, float))
            or not math.isfinite(confidence) or confidence < MIN_CONFIDENCE):
        return []
    cleaned = re.sub(r'[,\.!?;:\u201c\u201d\u2018\u2019"\'\[\]]', lambda m: ' ' if m.group(0) in ',.!?;:' else m.group(0), text.lower())
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    if (NEGATIVE_RE.search(cleaned) or SEQUENCE_RE.search(cleaned)
            or re.search(r'''\[unk\]|unk\b|["'\u201c\u201d\u2018\u2019?]''', cleaned, re.IGNORECASE)):
        return []
    clauses = [c.strip() for c in ADDRESS_RE.split(cleaned)]
    if clauses and not clauses[0]:
        clauses = clauses[1:]
    if clauses and not clauses[-1]:
        clauses = clauses[:-1]
    commands = []
    for clause in clauses:
        if not clause:
            return []
        command = _match_clause(clause)
        if command is None:
            return []
        if not commands or commands[-1] != command:
            commands.append(command)
    if 'stop' in commands:
        return ['stop']
    return commands if len(commands) <= MAX_COMMANDS_PER_UTTERANCE else []


class RobotClient:
    """JSON-RPC client for robotd (calls for requests, persistent notify for head/move/mouth)."""

    def __init__(self, path='/run/robotd.sock', timeout=1.5, opener=None):
        self.path, self.timeout = path, timeout
        self._opener = opener or (lambda: socket.socket(socket.AF_UNIX))
        self._notify_socket = None
        self._notify_lock = threading.Lock()

    def notify(self, method, params=None):
        """Send a one-way notification, reconnecting once if the socket dropped."""
        line = (json.dumps({'jsonrpc': '2.0', 'method': method, 'params': params or {}},
                           separators=(',', ':')) + '\n').encode()
        with self._notify_lock:
            for attempt in (1, 2):
                try:
                    if self._notify_socket is None:
                        client = self._opener()
                        self._notify_socket = client
                        client.settimeout(self.timeout)
                        client.connect(self.path)
                    self._notify_socket.sendall(line)
                    return
                except OSError:
                    self._close_notify()
                    if attempt == 2:
                        raise

    def _close_notify(self):
        if self._notify_socket is not None:
            try:
                self._notify_socket.close()
            except OSError:
                pass
            self._notify_socket = None

    def call(self, method, params=None):
        request = {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}}
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(self.timeout)
            client.connect(self.path)
            client.sendall((json.dumps(request) + '\n').encode())
            with client.makefile('rb') as stream:
                response = stream.readline(1024 * 1024 + 1)
            if not response or len(response) > 1024 * 1024:
                raise RuntimeError('invalid or oversized robotd response')
            result = json.loads(response)
            if result.get('id') != 1 or 'error' in result:
                raise RuntimeError('robotd refused ' + method + ': ' + str(result.get('error')))
            data = result.get('result')
            if not isinstance(data, dict):
                raise RuntimeError('robotd returned an unexpected result for ' + method)
            return data


class PostureCommands:
    """Voice-executable posture, skill, sound, and head actions."""
    def __init__(self, robot, timeout=5, sleep=time.sleep,guard=updates_allowed,lease=motion_lease,
                 clock=time.monotonic):
        self.robot, self.timeout, self.sleep = robot, timeout, sleep
        self.guard,self.lease=guard,lease
        self.clock=clock

    def state(self):
        policies = self.robot.call('robot.policies')
        bus = self.robot.call('robot.busStatus')
        if not isinstance(policies.get('sitting'), bool):
            raise RuntimeError('cannot read current sitting state')
        if bus.get('phase') != 'control' or bus.get('mode') != 'motion':
            raise RuntimeError('robot is not in motion control mode')
        return policies, bus

    def _require_driving(self, policies, bus, request=None, allowed=None):
        """Require upright, homed, torque confirmed, and running policy before skills or head gestures."""
        torque = bus.get('native', {}).get('torque_state_confirmed') is True
        homed = policies.get('homed') is True or bus.get('homed') is True
        if not torque or not homed:
            raise RuntimeError('robot must be upright and homed with torque confirmed')
        if policies['sitting']:
            raise RuntimeError('robot is sitting; stand up first')
        if bus.get('policy_enabled') is not True:
            if request is None:
                raise RuntimeError('walking policy is not running; stand up and start it first')
            self._ensure_policy(request, allowed or (lambda: True))

    def _ensure_policy(self, request, allowed):
        """Start the walking policy and poll policy_enabled until ready or refusal."""
        deadline = self.clock() + POLICY_START_S
        next_try, last, bus = 0.0, None, None
        while True:
            _, bus = self.state()
            if bus.get('policy_enabled') is True:
                return
            if not allowed():
                raise RuntimeError('cancelled')
            now = self.clock()
            if now >= next_try:
                try:
                    request('robot.stop')
                    request('robot.enable', {'on': True, 'toggle': False})
                except RuntimeError as error:
                    last = str(error)
                    if not _policy_settling(last):
                        raise
                next_try = now + POLICY_RETRY_S
            if now >= deadline:
                raise RuntimeError(_policy_refusal(bus) or last or 'walking policy was not started')
            self.sleep(0.1)

    def _play_head(self, command, allowed):
        """Stream robot.head notifications and always re-center head to zero afterwards."""
        total = max(0.2, float(head_seconds(command)))
        start = self.clock()
        try:
            while True:
                if not allowed():
                    return {'accepted': False, 'reason': 'cancelled'}
                elapsed = self.clock() - start
                if elapsed >= total:
                    break
                self.robot.notify('robot.head', head_frame(command, elapsed) or dict(HEAD_ZERO))
                left = total - (self.clock() - start)
                if left <= 1e-6:
                    break
                self.sleep(min(HEAD_TICK_S, left))
            return {'accepted': True, 'head': command}
        finally:
            try:
                self.robot.notify('robot.head', dict(HEAD_ZERO))
            except OSError:
                pass

    def execute(self, command, allowed=lambda: True):
        if command == 'walk':
            return {'accepted': False, 'reason': 'On-board voice cannot steer walking; please use Mobile Mic or Gamepad.'}
        try:
            if not self.guard():raise UpdateLocked('software update in progress')
            with self.lease():
                return self._execute(command,lambda:allowed() and self.guard())
        except UpdateLocked as error:return {'accepted':False,'reason':str(error)}

    def _execute(self,command,allowed):
        custom = custom_skills()
        if command not in ALL_COMMANDS and command not in custom:
            return {'accepted': False, 'reason': 'unknown command'}
        try:
            policies, bus = self.state()
            if not allowed():
                return {'accepted': False, 'reason': 'cancelled'}
            desired = command == 'sit'
            torque = bus.get('native', {}).get('torque_state_confirmed') is True
            homed = policies.get('homed') is True or bus.get('homed') is True
            initialized = False

            def request(method, params=None):
                if not allowed():
                    raise RuntimeError('cancelled')
                result = self.robot.call(method, params)
                if result.get('accepted') is not True:
                    raise RuntimeError(str(result.get('reason', method + ' was refused')))

            if command in SOUND_COMMANDS:
                request('robot.sound', {'tag': SOUND_COMMANDS[command]})
                return {'accepted': True, 'sound': SOUND_COMMANDS[command], 'quiet': True}

            if command in SKILL_COMMANDS:
                self._require_driving(policies, bus, request, allowed)
                skill = SKILL_COMMANDS[command]
                request('robot.do', {'skill': skill})
                return {'accepted': True, 'skill': skill}

            if command in custom:
                self._require_driving(policies, bus, request, allowed)
                skill = custom[command]
                request('robot.do', {'skill': skill})
                return {'accepted': True, 'skill': skill}

            if command in HEAD_COMMANDS:
                self._require_driving(policies, bus, request, allowed)
                return self._play_head(command, allowed)

            if command == 'stop':
                if not torque or not homed:
                    raise RuntimeError('robot must be upright and homed with torque confirmed')
                if policies['sitting']:
                    raise RuntimeError('robot is sitting; stand up first')
                request('robot.stop')
                return {'accepted': True, 'changed': True, 'sitting': False, 'stopped': True}

            if policies['sitting'] == desired and (desired or (torque and homed)):
                if command == 'stand':
                    self._ensure_policy(request, allowed)
                return {'accepted': True, 'changed': False, 'sitting': desired}
            if command == 'stand' and not policies['sitting'] and not torque:
                request('robot.init')
                initialized = True
            else:
                if not torque or not homed:
                    raise RuntimeError('robot must be upright and homed with torque confirmed')
                if not any(isinstance(slot, dict) and slot.get('slot') == 'sitstand'
                           and slot.get('path') and not slot.get('error')
                           for slot in policies.get('slots', [])):
                    raise RuntimeError('sit/stand policy is not installed')
                if bus.get('policy_enabled') is not True:
                    if policies['sitting']:
                        raise RuntimeError('sitting with policy off; use the existing recovery procedure')
                    self._ensure_policy(request, allowed)
                # Refresh the toggle state immediately before using the toggle API.
                policies, _ = self.state()
                if policies['sitting'] != desired:
                    request('robot.do', {'skill': 'sit_toggle'})
            deadline = time.monotonic() + self.timeout
            while allowed():
                policies, bus = self.state()
                ready = policies['sitting'] == desired
                if initialized:
                    ready = ready and (policies.get('homed') is True or bus.get('homed') is True)
                    ready = ready and bus.get('native', {}).get('torque_state_confirmed') is True
                if ready:
                    if command == 'stand':
                        self._ensure_policy(request, allowed)
                    return {'accepted': True, 'changed': True, 'sitting': desired}
                if time.monotonic() >= deadline:
                    raise RuntimeError('posture request accepted but target state not confirmed')
                self.sleep(0.08)
            return {'accepted': False, 'reason': 'cancelled'}
        except (OSError, ValueError, RuntimeError) as error:
            return {'accepted': False, 'reason': str(error)}
