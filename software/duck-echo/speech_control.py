"""Local English recognition and one cancellable, bounded command queue."""
import array
from collections import deque
import json
import logging
import os
from pathlib import Path
import sys
import threading
import time

from voice_commands import parse_commands,updates_allowed

LOG = logging.getLogger('duck-echo')

# Enable only during debugging to log raw recognized text (off by default for privacy).
DEBUG_TEXT = os.environ.get('ECHO_DEBUG_TEXT') == '1'

# Keep an unknown-speech alternative and negative/quoted forms. A grammar
# containing only positive commands would force unrelated speech into commands.
COMMAND_GRAMMAR = [
    'sit', 'sit down', 'stand', 'stand up', 'get up', 'rise',
    'duck sit', 'duck sit down', 'duck stand', 'duck stand up',
    'little duck sit', 'little duck stand up', 'please sit', 'please stand up',
    'sit down please', 'stand up please',
    'duck duck sit', 'duck duck sit down', 'duck duck stand', 'duck duck stand up',
    'duck duck walk', 'duck duck step forward', 'duck duck stop', 'duck duck halt',
    'walk', 'walk forward', 'step forward', 'take a step', 'stop', 'halt', 'stop walking', 'hold',
    "don't sit", "don't stand", "don't stand up", 'do not sit', 'do not stand up',
    'no sit', 'no stand', 'never sit', 'never stand',
    'repeat sit', 'repeat stand up', 'he said sit', 'i said sit',
    '[unk]',
]

ACTION_PHRASES = {
    'roulade': ['roll', 'forward roll', 'roulade', 'somersault'],
    'ground_pick': ['pick up', 'ground pick', 'bend down'],
    'chirp': ['chirp', 'quack', 'speak'],
    'greet': ['greet', 'say hello', 'hello'],
    'nod': ['nod', 'nod head'],
    'shake': ['shake', 'shake head'],
    'tilt': ['tilt', 'tilt head'],
}


def _grammar_entries(phrases):
    """Expand an action's spoken phrases with wake words, polite forms, and negations."""
    out = []
    for phrase in phrases:
        out.extend([phrase, 'duck duck ' + phrase, 'duck ' + phrase, 'please ' + phrase,
                    'do not ' + phrase, "don't " + phrase, 'no ' + phrase])
    return out


COMMAND_GRAMMAR += [entry for phrases in ACTION_PHRASES.values()
                    for entry in _grammar_entries(phrases)]


class EnglishRecognizer:
    def __init__(self, model_path, dependencies=None):
        if dependencies:
            sys.path.insert(0, str(dependencies))
        from vosk import KaldiRecognizer, Model, SetLogLevel
        SetLogLevel(-1)
        if not (Path(model_path) / 'am/final.mdl').is_file():
            raise RuntimeError('English speech model is not installed')
        self.model = Model(str(model_path))
        self.recognizer_type = KaldiRecognizer
        self._grammar_key = ()
        self.grammar = self._make_grammar(self._custom_key() or ())

    @staticmethod
    def _custom_key():
        """Custom commands uploaded from Studio Models; return None on read error."""
        try:
            from voice_commands import custom_skills
            return tuple(sorted(custom_skills().items()))
        except Exception:
            return None

    def _make_grammar(self, key):
        phrases = list(COMMAND_GRAMMAR)
        for command, _skill in key:
            phrases.extend(_grammar_entries([command.lower()]))
        grammar = [phrase for phrase in dict.fromkeys(phrases)
                   if all(self.model.vosk_model_find_word(word) >= 0 for word in phrase.split())]
        self._grammar_key = key
        return json.dumps(grammar, ensure_ascii=False)

    def _grammar_for(self):
        key = self._custom_key()
        if key is not None and key != self._grammar_key:
            self.grammar = self._make_grammar(key)
        return self.grammar

    def recognize(self, stereo, rate=48000):
        samples = array.array('h')
        samples.frombytes(stereo[:len(stereo) // 4 * 4])
        # Input is already the selected microphone duplicated into stereo by
        # prepare_audio. Keep one channel; Kaldi's model config resamples 48k.
        mono = samples[::2].tobytes()
        recognizer = self.recognizer_type(self.model, rate, self._grammar_for())
        recognizer.SetWords(True)
        parts = []
        for offset in range(0, len(mono), 8000):
            if recognizer.AcceptWaveform(mono[offset:offset + 8000]):
                parts.append(json.loads(recognizer.Result()))
        parts.append(json.loads(recognizer.FinalResult()))
        scores = [word.get('conf', 0) for part in parts for word in part.get('result', [])]
        return {'text': ' '.join(part.get('text', '') for part in parts).strip(),
                'confidence': min(scores, default=0)}


MandarinRecognizer = EnglishRecognizer


class VoiceControl:
    def __init__(self, recognizer_factory, executor, fallback, execute_commands=True,
                 cue=None, ttl=6, clock=time.monotonic, recognize_speech=True,guard=updates_allowed):
        self.factory, self.executor, self.fallback = recognizer_factory, executor, fallback
        self.execute_commands, self.cue = execute_commands, cue
        self.recognize_speech = recognize_speech
        self.guard=guard
        self._recognizer = None
        self.ttl, self.clock = ttl, clock
        self.condition = threading.Condition()
        self.queue = deque(maxlen=1)
        self.generation, self.closed = 0, False
        self.ready, self.idle = threading.Event(), threading.Event()
        self.idle.set()
        self.last_result = None
        self.last_at = 0.
        self.last_seq = 0
        self.thread = threading.Thread(target=self._run, name='local-speech', daemon=True)
        self.thread.start()

    def _record(self, result):
        """Record the most recent recognized command status without saving raw speech transcript."""
        with self.condition:
            self.last_result = result
            self.last_at = self.clock()
            self.last_seq += 1

    def last_view(self):
        """Read-only status view for the control socket and mobile UI."""
        with self.condition:
            item, at, seq = self.last_result, self.last_at, self.last_seq
        if not isinstance(item, dict):
            return None
        command = item.get('command')
        if command is None:
            return None
        accepted = item.get('accepted')
        view = {'command': str(command)[:32],
                'accepted': accepted if type(accepted) is bool else None,
                'age': round(max(0., self.clock() - at), 2),
                'seq': seq}
        reason = item.get('reason')
        if isinstance(reason, str) and reason:
            view['reason'] = reason[:160]
        return view

    @property
    def recognizer(self):
        """Ready shared Model owner; consumers create their own Kaldi decoder."""
        return self._recognizer if self.ready.is_set() else None

    def submit(self, pcm):
        with self.condition:
            if not self.guard():
                self.cancel();return
            if self.closed:
                return
            self.queue.append((self.generation, self.clock(), pcm))
            self.idle.clear()
            self.condition.notify()

    def cancel(self):
        with self.condition:
            self.generation += 1
            self.queue.clear()

    def valid(self, job):
        with self.condition:
            if not self.guard():
                self.cancel();return False
            return not self.closed and job[0] == self.generation and self.clock() - job[1] <= self.ttl

    def _echo(self, job):
        # Hold the short generation check through starting playback so a new
        # R3 press can always cancel first, then stop any already-started echo.
        with self.condition:
            if self.valid(job):
                self.fallback(job[2])

    def _run(self):
        try:
            recognizer = self.factory()
            self._recognizer = recognizer
            LOG.info('local English speech recognition ready; mode=%s',
                     'actions' if self.execute_commands else 'shadow')
        except Exception:
            recognizer = None
            LOG.exception('speech model unavailable; ordinary echo remains available')
        finally:
            self.ready.set()
        while True:
            with self.condition:
                while not self.queue and not self.closed:
                    self.condition.wait()
                if self.closed:
                    return
                job = self.queue.popleft()
            try:
                if not self.valid(job):
                    continue
                if recognizer is None or not self.recognize_speech:
                    self._echo(job)
                    continue
                result = recognizer.recognize(job[2])
                commands = parse_commands(result.get('text', ''), result.get('confidence', 0))
                if not self.valid(job):
                    continue
                # Do not retain arbitrary conversation transcriptions in logs.
                if DEBUG_TEXT:
                    LOG.info('speech text=%r', str(result.get('text', ''))[:120])
                LOG.info('speech command=%s confidence=%.2f',
                         ' '.join(commands) or 'none', result.get('confidence', 0))
                if not commands or not self.execute_commands:
                    self._echo(job)
                    self._record({'command': commands[-1] if commands else None,
                                  'shadow': not self.execute_commands})
                    continue
                outcome, command = None, None
                for command in commands:
                    outcome = self.executor.execute(command, allowed=lambda: self.valid(job))
                    LOG.info('voice action: %s',
                             json.dumps({'command': command, **outcome}, ensure_ascii=False))
                    if outcome.get('accepted') is not True:
                        break
                self._record({'command': command, **outcome})
                if self.cue is not None and self.valid(job) and not outcome.get('quiet'):
                    try:
                        self.cue(outcome.get('accepted') is True)
                    except Exception:
                        LOG.exception('voice acknowledgement sound unavailable')
            except Exception:
                LOG.exception('speech processing failed; preserving ordinary echo')
                self._echo(job)
            finally:
                with self.condition:
                    if not self.queue:
                        self.idle.set()

    def close(self):
        with self.condition:
            self.closed = True
            self.generation += 1
            self.queue.clear()
            self.condition.notify_all()
        self.thread.join(timeout=2)
