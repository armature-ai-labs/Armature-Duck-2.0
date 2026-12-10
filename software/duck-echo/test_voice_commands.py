import json
import unittest
import os
import tempfile
from pathlib import Path

import voice_commands as voice


class ParserTests(unittest.TestCase):
    def test_english_command_with_optional_address_and_politeness(self):
        self.assertEqual(voice.parse_command('Duck, please sit down.', 0.95), 'sit')
        self.assertEqual(voice.parse_command('stand up', 0.95), 'stand')
        self.assertEqual(voice.parse_command('rise', 0.95), 'stand')

    def test_negation_quotes_and_long_sentences_are_not_commands(self):
        for text in ["don't sit", 'no stand up', 'repeat sit', 'he said sit',
                     'sit then stand up', 'sit down and then say hello', 'you should not stand up']:
            self.assertIsNone(voice.parse_command(text, 1.0), text)

    def test_low_confidence_and_nonfinite_results_are_rejected(self):
        for score in [0.1, 0.49, float('nan'), float('inf')]:
            self.assertIsNone(voice.parse_command('sit', score))
        self.assertEqual(voice.parse_command('sit', 0.54), 'sit')

    def test_repeated_and_clear_commands_still_resolve(self):
        cases = [
            ('stand up stand up stand up', 0.56, 'stand'),
            ('forward roll', 0.73, 'roulade'),
            ('stand up', 0.54, 'stand'),
        ]
        for text, score, want in cases:
            self.assertEqual(voice.parse_command(text, score), want, text)

    def test_several_commands_in_one_utterance_split_on_address(self):
        cases = [
            ('nod duck duck shake duck duck tilt', 0.69, ['nod', 'shake', 'tilt']),
            ('duck duck forward roll duck duck pick up', 1.00, ['roulade', 'ground_pick']),
            ('duck duck walk duck duck stop', 1.00, ['stop']),
            ('duck chirp duck duck nod duck duck', 0.80, ['chirp', 'nod']),
            ('duck tilt duck duck forward roll', 0.73, ['tilt', 'roulade']),
            ('duck duck chirp', 0.95, ['chirp']),
            ('halt duck duck nod', 0.90, ['stop']),
        ]
        for text, score, want in cases:
            self.assertEqual(voice.parse_commands(text, score), want, text)

    def test_unsafe_or_incomplete_clauses_do_not_dispatch_other_commands(self):
        for text in ("don't make duck stand up", 'he said duck sit', 'no duck forward roll', '"duck forward roll"',
                     '[unk] forward roll', 'stand up rise [unk]', 'forward pick roll', 'roll maybe',
                     'unknown duck shake', 'blah duck tilt', 'duck nod duck what duck shake',
                     'duck nod duck no shake', 'nod duck duck duck duck tilt', 'will it do forward roll',
                     'it is doing forward roll', 'duck please'):
            with self.subTest(text=text):
                self.assertIsNone(voice.parse_command(text, 0.95))
                self.assertEqual(voice.parse_commands(text, 0.95), [])

    def test_utterance_without_command_is_empty(self):
        for text, score in [('duck duck', 0.96), ('', 1.0), ('how are you', 1.0),
                            ('do not nod', 1.0), ('duck duck duck duck', 1.0)]:
            self.assertEqual(voice.parse_commands(text, score), [], text)

    def test_at_most_three_commands_per_utterance(self):
        text = 'duck duck nod duck duck shake duck duck tilt duck duck chirp duck duck greet'
        self.assertEqual(voice.parse_commands(text, 1.0), [])
        self.assertEqual(voice.parse_commands(text + ' duck duck stop', 1.0), ['stop'])

    def test_wake_word_duckduck_prefix_is_the_same_as_bare_command(self):
        self.assertEqual(voice.parse_command('duck duck stand up', 0.95), 'stand')
        self.assertEqual(voice.parse_command('duck duck, sit.', 0.95), 'sit')
        self.assertEqual(voice.parse_command('duck duck walk', 0.95), 'walk')
        self.assertEqual(voice.parse_command('duck duck stop', 0.95), 'stop')
        self.assertEqual(voice.parse_command('little duck stand up', 0.95), 'stand')
        self.assertEqual(voice.parse_command('duck stop', 0.95), 'stop')

    def test_walk_and_stop_are_exact_and_negation_still_wins(self):
        self.assertEqual(voice.parse_command('walk', 0.95), 'walk')
        self.assertEqual(voice.parse_command('step forward', 0.95), 'walk')
        self.assertEqual(voice.parse_command('stop walking', 0.95), 'stop')
        for text in ['do not walk', "don't walk", 'should we walk', 'walk and then say']:
            self.assertIsNone(voice.parse_command(text, 1.0), text)

    def test_every_mobile_action_is_recognised(self):
        cases = {
            'walk': 'walk', 'stop': 'stop',
            'forward roll': 'roulade', 'somersault': 'roulade',
            'pick up': 'ground_pick', 'ground pick': 'ground_pick', 'bend down': 'ground_pick',
            'chirp': 'chirp', 'quack': 'chirp',
            'greet': 'greet', 'say hello': 'greet',
            'nod': 'nod', 'nod head': 'nod',
            'shake': 'shake', 'shake head': 'shake',
            'tilt': 'tilt', 'tilt head': 'tilt',
        }
        for text, want in cases.items():
            self.assertEqual(voice.parse_command(text, 0.95), want, text)
            self.assertEqual(voice.parse_command('duck duck ' + text, 0.95), want, 'duck duck ' + text)
            self.assertEqual(voice.parse_command('duck duck, ' + text + '.', 0.95), want, text)
            self.assertEqual(voice.parse_command('please ' + text, 0.95), want, 'please ' + text)

    def test_new_actions_still_lose_to_negation(self):
        for text in ['do not nod', "don't shake", 'no forward roll', "don't chirp", 'do not pick up',
                     "don't greet", 'no tilt', 'never bend down']:
            self.assertIsNone(voice.parse_command(text, 1.0), text)

    def test_unrelated_speech_about_the_new_actions_is_not_a_command(self):
        for text in ['nod then shake', 'chirp and then sit', 'is forward roll good', 'its head is tilted']:
            self.assertIsNone(voice.parse_command(text, 1.0), text)


class FakeRobot:
    def __init__(self, sitting=False, enabled=True, torque=True, homed=True):
        self.sitting, self.enabled, self.torque, self.homed = sitting, enabled, torque, homed
        self.calls = []
        self.notified = []
        self.refuse = None

    def notify(self, method, params=None):
        # robot.head is notification-only (no reply)
        self.calls.append((method, params or {}))
        self.notified.append(method)

    def call(self, method, params=None):
        self.calls.append((method, params or {}))
        if method == 'robot.policies':
            return {'sitting': self.sitting, 'homed': self.homed,
                    'slots': [{'slot': 'sitstand', 'path': '/models/sit-network.onnx'}]}
        if method == 'robot.busStatus':
            return {'phase': 'control', 'mode': 'motion', 'homed': self.homed,
                    'policy_enabled': self.enabled, 'native': {'torque_state_confirmed': self.torque}}
        if method == self.refuse:
            return {'accepted': False, 'reason': 'test refusal'}
        if method == 'robot.do':
            self.sitting = not self.sitting
        elif method == 'robot.enable':
            self.enabled = True
        elif method == 'robot.init':
            self.torque, self.homed = True, True
        return {'accepted': True}

    def mutations(self):
        return [(method, params) for method, params in self.calls
                if method not in ('robot.policies', 'robot.busStatus')]


class MotionTests(unittest.TestCase):
    @unittest.skipUnless(os.name=='posix','Linux updater motion lease')
    def test_motion_lease_refuses_root_exclusive_even_before_marker_observed(self):
        import fcntl
        with tempfile.TemporaryDirectory() as tmp:
            lock=Path(tmp)/'motion.lock';lock.touch();marker=Path(tmp)/'installing'
            with lock.open('rb') as root:
                fcntl.flock(root,fcntl.LOCK_EX)
                with self.assertRaises(voice.UpdateLocked):
                    with voice.motion_lease(marker):self.fail('exclusive lease was bypassed')
            with voice.motion_lease(marker):pass

    def test_update_appearing_between_state_and_dispatch_prevents_enable_and_toggle(self):
        blocked=[False]
        class Late(FakeRobot):
            def call(self,method,params=None):
                result=super().call(method,params)
                if method=='robot.stop':blocked[0]=True
                return result
        robot=Late(enabled=False)
        result=voice.PostureCommands(robot,guard=lambda:not blocked[0]).execute('sit')
        self.assertFalse(result['accepted'])
        self.assertNotIn('robot.enable',[method for method,_ in robot.calls])
        self.assertNotIn('robot.do',[method for method,_ in robot.calls])

    def test_sit_from_standing_and_repeated_sit_is_idempotent(self):
        robot = FakeRobot()
        motion = voice.PostureCommands(robot)
        self.assertTrue(motion.execute('sit')['accepted'])
        self.assertTrue(motion.execute('sit')['accepted'])
        self.assertEqual(robot.mutations(), [('robot.do', {'skill': 'sit_toggle'})])

    def test_stand_from_sitting_uses_sit_model_once(self):
        robot = FakeRobot(sitting=True)
        motion = voice.PostureCommands(robot)
        self.assertTrue(motion.execute('stand')['accepted'])
        self.assertTrue(motion.execute('stand')['accepted'])
        self.assertEqual(robot.mutations(), [('robot.do', {'skill': 'sit_toggle'})])

    def test_limp_standing_request_uses_init_and_starts_policy(self):
        robot = FakeRobot(torque=False, homed=False, enabled=False)
        self.assertTrue(voice.PostureCommands(robot).execute('stand')['accepted'])
        self.assertEqual(robot.mutations(), [
            ('robot.init', {}), ('robot.stop', {}),
            ('robot.enable', {'on': True, 'toggle': False}),
        ])

    def test_stand_starts_walking_policy_for_the_next_command(self):
        robot = FakeRobot(sitting=False, enabled=False)
        self.assertTrue(voice.PostureCommands(robot).execute('stand')['accepted'])
        self.assertEqual(robot.mutations(), [
            ('robot.stop', {}), ('robot.enable', {'on': True, 'toggle': False}),
        ])

    def test_sit_from_homed_hold_enables_policy_before_sit(self):
        robot = FakeRobot(enabled=False)
        self.assertTrue(voice.PostureCommands(robot).execute('sit')['accepted'])
        self.assertEqual(robot.mutations(), [
            ('robot.stop', {}), ('robot.enable', {'on': True, 'toggle': False}),
            ('robot.do', {'skill': 'sit_toggle'}),
        ])

    def test_unknown_sitting_and_limp_sitting_do_not_move(self):
        for robot in [FakeRobot(sitting=None), FakeRobot(sitting=True, torque=False, enabled=False)]:
            self.assertFalse(voice.PostureCommands(robot).execute('stand')['accepted'])
            self.assertEqual(robot.mutations(), [])

    def test_enable_refusal_prevents_toggle(self):
        robot = FakeRobot(enabled=False)
        robot.refuse = 'robot.enable'
        self.assertFalse(voice.PostureCommands(robot).execute('sit')['accepted'])
        self.assertNotIn(('robot.do', {'skill': 'sit_toggle'}), robot.mutations())

    def test_cancelled_command_does_not_issue_motion(self):
        robot = FakeRobot()
        self.assertFalse(voice.PostureCommands(robot).execute('sit', allowed=lambda: False)['accepted'])
        self.assertEqual(robot.mutations(), [])


def fake_clock():
    """Fake monotonic clock advancing on sleep()."""
    now = [0.0]
    return now, lambda seconds: now.__setitem__(0, now[0] + seconds), lambda: now[0]


class ShortStepTests(unittest.TestCase):
    def test_board_walk_reports_unsupported_without_touching_robotd(self):
        for enabled in (True, False):
            robot = FakeRobot(enabled=enabled)
            _, sleep, clock = fake_clock()
            result = voice.PostureCommands(robot, sleep=sleep, clock=clock).execute('walk')
            self.assertFalse(result['accepted'], result)
            self.assertIn('Mobile Mic', result['reason'])
            self.assertEqual(robot.calls, [])

    def test_board_stop_still_clears_motion(self):
        robot = FakeRobot()
        self.assertTrue(voice.PostureCommands(robot).execute('stop')['accepted'])
        self.assertEqual(robot.mutations(), [('robot.stop', {})])


class SoundSkillTests(unittest.TestCase):
    def test_sound_commands_only_play_a_sound(self):
        for command, tag in (('chirp', 'chirp'), ('greet', 'greet')):
            robot = FakeRobot()
            result = voice.PostureCommands(robot).execute(command)
            self.assertTrue(result['accepted'], command)
            self.assertEqual(robot.mutations(), [('robot.sound', {'tag': tag})], command)
            self.assertTrue(result['quiet'], command)

    def test_sound_works_without_policy_running(self):
        robot = FakeRobot(enabled=False, torque=False, homed=False)
        self.assertTrue(voice.PostureCommands(robot).execute('chirp')['accepted'])
        self.assertEqual(robot.mutations(), [('robot.sound', {'tag': 'chirp'})])

    def test_skill_commands_go_through_robot_do(self):
        for command, skill in (('roulade', 'roulade'), ('ground_pick', 'ground_pick')):
            robot = FakeRobot()
            self.assertTrue(voice.PostureCommands(robot).execute(command)['accepted'], command)
            self.assertEqual(robot.mutations(), [('robot.do', {'skill': skill})], command)

    def test_skill_and_head_refuse_when_sitting_or_limp(self):
        for command in ('roulade', 'ground_pick', 'nod', 'shake', 'tilt'):
            for robot in (FakeRobot(sitting=True), FakeRobot(torque=False)):
                result = voice.PostureCommands(robot, sleep=lambda _: None).execute(command)
                self.assertFalse(result['accepted'], (command, robot.sitting, robot.enabled, robot.torque))
                self.assertEqual(robot.mutations(), [], command)

    def test_skill_and_head_start_policy_when_upright_without_manual_step(self):
        _, sleep, clock = fake_clock()
        for command in ('roulade', 'ground_pick'):
            robot = FakeRobot(enabled=False)
            result = voice.PostureCommands(robot, sleep=sleep, clock=clock).execute(command)
            self.assertTrue(result['accepted'], command)
            self.assertEqual(robot.mutations(), [
                ('robot.stop', {}), ('robot.enable', {'on': True, 'toggle': False}),
                ('robot.do', {'skill': command}),
            ], command)
        for command, axis in (('nod', 'head_pitch'), ('shake', 'head_yaw'), ('tilt', 'head_roll')):
            robot = FakeRobot(enabled=False)
            result = voice.PostureCommands(robot, sleep=sleep, clock=clock).execute(command)
            self.assertTrue(result['accepted'], command)
            mutations = robot.mutations()
            self.assertEqual(mutations[:2], [
                ('robot.stop', {}), ('robot.enable', {'on': True, 'toggle': False})], command)
            heads = [params for method, params in mutations if method == 'robot.head']
            self.assertTrue(any(abs(params[axis]) > 0.01 for params in heads), command)
            self.assertEqual(heads[-1], voice.HEAD_ZERO, command)

    def test_skill_refusal_is_reported(self):
        robot = FakeRobot()
        robot.refuse = 'robot.do'
        result = voice.PostureCommands(robot).execute('roulade')
        self.assertFalse(result['accepted'])
        self.assertEqual(result['reason'], 'test refusal')


class PolicyStartTests(unittest.TestCase):
    """Verify robot.enable retry loop against transient home_start_guard refusals."""

    def test_transient_home_guard_refusal_is_retried_until_policy_starts(self):
        class Guarded(FakeRobot):
            def __init__(self):
                super().__init__(enabled=False)
                self.refusals = 2

            def call(self, method, params=None):
                if method == 'robot.enable' and self.refusals > 0:
                    self.refusals -= 1
                    self.calls.append((method, params or {}))
                    return {'accepted': False,
                            'reason': 'Cannot enter hold: confirming actual HOME and upright pose (3 frames)'}
                return super().call(method, params)

        robot = Guarded()
        _, sleep, clock = fake_clock()
        result = voice.PostureCommands(robot, sleep=sleep, clock=clock).execute('nod')
        self.assertTrue(result['accepted'], result)
        self.assertEqual(robot.refusals, 0)
        heads = [params for method, params in robot.mutations() if method == 'robot.head']
        self.assertTrue(heads and heads[-1] == voice.HEAD_ZERO)

    def test_persistent_home_guard_refusal_is_reported_verbatim(self):
        class StuckGuard(FakeRobot):
            def call(self, method, params=None):
                if method == 'robot.enable':
                    self.calls.append((method, params or {}))
                    return {'accepted': False,
                            'reason': 'Cannot enter hold: confirming actual HOME and upright pose; return to HOME'}
                return super().call(method, params)

        robot = StuckGuard(enabled=False)
        _, sleep, clock = fake_clock()
        result = voice.PostureCommands(robot, sleep=sleep, clock=clock).execute('nod')
        self.assertFalse(result['accepted'])
        self.assertIn('Cannot enter hold', result['reason'])
        self.assertEqual([m for m, _ in robot.calls if m == 'robot.head'], [])

    def test_accepted_ack_without_actual_start_reports_bus_refusal(self):
        class AckOnly(FakeRobot):
            def call(self, method, params=None):
                if method == 'robot.enable':
                    self.calls.append((method, params or {}))
                    return {'accepted': True}
                if method == 'robot.busStatus':
                    self.calls.append((method, params or {}))
                    return {'phase': 'control', 'mode': 'motion',
                            'policy_enabled': False,
                            'native': {'torque_state_confirmed': True},
                            'last_enable_refusal': 'Cannot enter hold: servo feedback incomplete or stale'}
                return super().call(method, params)

        robot = AckOnly(enabled=False)
        _, sleep, clock = fake_clock()
        result = voice.PostureCommands(robot, sleep=sleep, clock=clock).execute('nod')
        self.assertFalse(result['accepted'])
        self.assertIn('servo feedback incomplete', result['reason'])
        self.assertEqual([m for m, _ in robot.calls if m == 'robot.head'], [])


class _FakeSock:
    """Fake unix socket recording sent payloads."""

    def __init__(self, fail=False):
        self.fail, self.written, self.closed = fail, b'', False

    def settimeout(self, _):
        pass

    def connect(self, path):
        if self.fail:
            raise OSError('boom')

    def sendall(self, data):
        if self.fail:
            raise OSError('boom')
        self.written += data

    def close(self):
        self.closed = True


class NotifyTests(unittest.TestCase):
    """robot.head uses one-way notifications without JSON-RPC id."""

    def test_notify_writes_idless_lines_over_one_kept_connection(self):
        made = []
        client = voice.RobotClient('/run/robotd.sock',
                                   opener=lambda: made.append(_FakeSock()) or made[-1])
        client.notify('robot.head', {'head_pitch': 0.25})
        client.notify('robot.head', voice.HEAD_ZERO)
        self.assertEqual(len(made), 1)
        sent = [json.loads(line) for line in made[0].written.decode().splitlines()]
        self.assertEqual(len(sent), 2)
        self.assertNotIn('id', sent[0])
        self.assertEqual(sent[0]['method'], 'robot.head')
        self.assertEqual(sent[0]['params'], {'head_pitch': 0.25})

    def test_notify_reconnects_once_when_the_socket_is_dead(self):
        made = [_FakeSock(True), _FakeSock(False)]
        pending = iter(made)
        client = voice.RobotClient('/run/robotd.sock', opener=lambda: next(pending))
        client.notify('robot.head', voice.HEAD_ZERO)
        self.assertTrue(made[0].closed)
        self.assertTrue(made[1].written.endswith(b'\n'))

    def test_head_command_reports_failure_instead_of_crashing_when_robotd_is_gone(self):
        class Dead(FakeRobot):
            def notify(self, method, params=None):
                raise OSError('no such socket')

        now = [0.0]
        result = voice.PostureCommands(Dead(), sleep=lambda s: now.__setitem__(0, now[0] + s),
                                       clock=lambda: now[0]).execute('nod')
        self.assertFalse(result['accepted'])
        self.assertIn('no such socket', result['reason'])


class HeadTests(unittest.TestCase):
    def test_head_command_plays_frames_and_ends_at_zero(self):
        for command, axis in (('nod', 'head_pitch'), ('shake', 'head_yaw'), ('tilt', 'head_roll')):
            robot = FakeRobot()
            _, sleep, clock = fake_clock()
            result = voice.PostureCommands(robot, sleep=sleep, clock=clock).execute(command)
            self.assertTrue(result['accepted'], command)
            self.assertEqual(set(robot.notified), {'robot.head'}, command)
            heads = [params for method, params in robot.mutations() if method == 'robot.head']
            self.assertTrue(len(heads) > 4, command)
            self.assertTrue(any(abs(params[axis]) > 0.01 for params in heads), command)
            self.assertEqual(heads[-1], voice.HEAD_ZERO, command)

    def test_head_command_recentres_when_cancelled_midway(self):
        robot = FakeRobot()
        _, sleep, clock = fake_clock()
        left = [8]
        motion = voice.PostureCommands(robot, sleep=sleep, clock=clock)
        motion.execute('nod', allowed=lambda: left.__setitem__(0, left[0] - 1) or left[0] > 0)
        heads = [params for method, params in robot.mutations() if method == 'robot.head']
        self.assertTrue(len(heads) >= 2, heads)
        self.assertEqual(heads[-1], voice.HEAD_ZERO)

    def test_head_command_keeps_the_other_axes_at_zero(self):
        robot = FakeRobot()
        _, sleep, clock = fake_clock()
        voice.PostureCommands(robot, sleep=sleep, clock=clock).execute('nod')
        for _, params in robot.mutations():
            self.assertEqual(params['neck_pitch'], 0.0)
            self.assertEqual(params['head_yaw'], 0.0)
            self.assertEqual(params['head_roll'], 0.0)


if __name__ == '__main__':
    unittest.main()
