"""IMU Setup wizard backend: board placements, photos, Claude photo verdicts, HOME kinematics, acceptance and drift."""
import base64
import json
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from studio import imu_calib as M  # noqa: E402
from studio import imu_home, imu_setup as S  # noqa: E402
from studio.ai_client import to_anthropic  # noqa: E402
from studio.imu_quality import Quality, summarize, verdict  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
A = math.sqrt(0.5)
UPSTREAM = (A, 0.0, A, 0.0)
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
HOME = [0.0, -0.0873, -0.4579, -0.0049, 0.453, 0.3491, 0.3491, 0.0, 0.0, 0.0, 0.0, 0.0873, 0.4579, 0.0049, -0.453]


class PlacementTests(unittest.TestCase):
    def test_upstream_mount_is_chip_side_forward_on_first_board(self):
        self.assertEqual(S.placement_from_mount("imu_to_dxl_v1", UPSTREAM),
                         {"face": "forward", "connector": "left", "off_deg": 0.0})

    def test_v1a_in_upstream_position_reads_upside_down_with_default_mount(self):
        true_mount = S.predicted_mount("imu_to_dxl_1v0a", "forward", "left")
        sensor = M.q_rotate(M.q_conj(true_mount), (0.0, 0.0, -1.0))        # what the chip measures standing upright
        seen = M.q_rotate(UPSTREAM, sensor)                                 # what robotd computes with the old default
        self.assertAlmostEqual(seen[2], 1.0, places=6)                     # gravity "up": duck looks upside down

    def test_all_24_placements_round_trip_for_known_boards(self):
        n = 0
        for face in S.DIRS:
            for conn in S.DIRS:
                if abs(M.dot(S.DIRS[face], S.DIRS[conn])) > 1e-9:
                    continue
                for board in ("imu_to_dxl_1v0a", "imu_to_dxl_v1"):
                    near = S.placement_from_mount(board, S.predicted_mount(board, face, conn))
                    self.assertEqual((near["face"], near["connector"]), (face, conn))
                    n += 1
        self.assertEqual(n, 48)

    def test_impossible_placement_and_unknown_board_are_refused(self):
        with self.assertRaises(S.SetupError):
            S.placement_matrix("forward", "back")
        with self.assertRaises(S.SetupError):
            S.predicted_mount("nope", "forward", "left")
        self.assertIsNone(S.predicted_mount("other", "forward", "left"))

    def test_tip_solve_finds_placement_from_still_and_nose_down(self):
        true_mount = S.predicted_mount("imu_to_dxl_1v0a", "down", "back")
        cur = UPSTREAM                                    # robotd still on the old default

        def seen(g_true):
            return M.q_rotate(cur, M.q_rotate(M.q_conj(true_mount), g_true))
        still = [{"step": "still", "t": i * 0.1, "g": list(seen((0.0, 0.0, -1.0)))} for i in range(20)]
        p = math.radians(20)
        fwd = ([{"step": "fwd", "t": 2 + i * 0.1, "g": list(seen((0.0, 0.0, -1.0)))} for i in range(6)]
               + [{"step": "fwd", "t": 3 + i * 0.1, "g": list(seen((math.sin(p), 0.0, -math.cos(p))))} for i in range(10)])
        tip = S.tip_solve(still + fwd, cur, "imu_to_dxl_1v0a")
        self.assertEqual((tip["placement"]["face"], tip["placement"]["connector"]), ("down", "back"))
        self.assertLess(tip["placement"]["off_deg"], 1.0)


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def test_placement_photos_and_check_round_trip(self):
        S.set_placement(self.dir, "imu_to_dxl_1v0a", "down", "back", by="t")
        v = S.view(self.dir)
        self.assertTrue(v["picked"])
        self.assertEqual(v["predicted_mount"], S.predicted_mount("imu_to_dxl_1v0a", "down", "back"))
        row = S.add_photo(self.dir, "data:image/jpeg;base64," + base64.b64encode(JPEG).decode())
        self.assertEqual(len(S.list_photos(self.dir)), 1)
        msgs, ids = S.photo_messages(self.dir, S.load(self.dir))
        self.assertEqual(ids, [row["id"]])
        self.assertEqual(msgs[1]["content"][1]["type"], "image_url")
        verdict_ = S.parse_photo_answer('```json\n{"face":"down","connector":"back","on_trunk":"yes","rigid":"yes",'
                                        '"matches_selection":"yes","confidence":0.8,"notes":"Looks fixed."}\n```')
        rec = S.record_photo_check(self.dir, verdict_, ids, S.load(self.dir))
        self.assertTrue(rec["agrees"])
        S.set_placement(self.dir, "imu_to_dxl_1v0a", "forward", "left")
        self.assertFalse(S.load(self.dir)["photo_check"]["agrees"])     # Same photos, different pick: no longer agrees
        S.add_photo(self.dir, base64.b64encode(JPEG).decode())
        self.assertTrue(S.load(self.dir)["photo_check"]["stale"])       # New photo: verdict must be redone
        S.delete_photo(self.dir, row["id"])
        self.assertEqual(len(S.list_photos(self.dir)), 1)

    def test_photo_validation(self):
        with self.assertRaises(S.SetupError):
            S.add_photo(self.dir, base64.b64encode(b"GIF89a....").decode())
        with self.assertRaises(S.SetupError):
            S.add_photo(self.dir, "not base64!!")
        for _ in range(S.MAX_PHOTOS):
            S.add_photo(self.dir, base64.b64encode(JPEG).decode())
        with self.assertRaises(S.SetupError):
            S.add_photo(self.dir, base64.b64encode(JPEG).decode())
        self.assertIsNone(S.photo_file(self.dir, "../etc/passwd"))

    def test_photo_answer_parsing_is_defensive(self):
        v = S.parse_photo_answer('Sure! {"face":"sideways","connector":"forward","confidence":7,"notes":"x"}')
        self.assertEqual(v["face"], "unsure")
        self.assertEqual(v["confidence"], 1.0)
        v = S.parse_photo_answer('{"face":"up","connector":"down"}')      # Not a possible placement
        self.assertEqual(v["connector"], "unsure")
        with self.assertRaises(S.SetupError):
            S.parse_photo_answer("I cannot see the board")

    def test_mount_check_against_pick(self):
        S.set_placement(self.dir, "imu_to_dxl_1v0a", "down", "back")
        good = S.mount_check(self.dir, S.predicted_mount("imu_to_dxl_1v0a", "down", "back"))
        self.assertTrue(good["matches"])
        bad = S.mount_check(self.dir, S.predicted_mount("imu_to_dxl_1v0a", "up", "back"))
        self.assertFalse(bad["matches"])


class HomeKinematicsTests(unittest.TestCase):
    def test_matches_mujoco_reference(self):
        with open(os.path.join(HERE, "fixtures", "imu-home-kinematics-tests.json"), encoding="utf-8") as f:
            cases = json.load(f)
        for case in cases:
            exp = imu_home.expected(case["joints"])
            for side, key in (("left", "left_foot"), ("right", "right_foot")):
                self.assertLess(M.angle_deg(tuple(exp[side]), tuple(case["gravity"][key])), 1e-3)

    def test_home_is_level_and_sag_leans_forward(self):
        self.assertLess(imu_home.expected(HOME)["lean_deg"], 0.05)
        bent = list(HOME)
        bent[3] -= 0.10        # Left knee bends further (mirrored sign)
        bent[13] += 0.10       # Right knee
        exp = imu_home.expected(bent)
        self.assertTrue(exp["ok"])
        self.assertGreater(abs(exp["pitch_deg"]), 1.0)

    def test_unusable_joints(self):
        self.assertIsNone(imu_home.expected([0.0] * 3))
        self.assertIsNone(imu_home.expected(None))
        skew = list(HOME)
        skew[1] += 0.2         # One hip roll only: feet cannot both be flat
        self.assertFalse(imu_home.expected(skew)["ok"])

    def test_solver_absorbs_only_the_unexplained_tilt(self):
        bent = list(HOME)
        bent[3] -= 0.10
        bent[13] += 0.10
        exp = imu_home.expected(bent)
        hg = tuple(exp["gravity"])
        still = [{"step": "still", "t": i * 0.1, "g": list(hg)} for i in range(20)]
        tilts = []
        for k, ax in (("fwd", (1, 0, 0)), ("back", (-1, 0, 0)), ("left", (0, 1, 0)), ("right", (0, -1, 0))):
            g = M.unit(M.add(hg, M.scale(ax, math.sin(math.radians(20)))))
            tilts += [{"step": k, "t": 3 + i * 0.1, "g": list(hg)} for i in range(6)]
            tilts += [{"step": k, "t": 4 + i * 0.1, "g": list(g)} for i in range(10)]
        res = M.solve(still + tilts, old_mount=UPSTREAM, home_gravity=hg)
        self.assertTrue(res["ok"], res.get("reason"))
        self.assertLess(res["parts"]["total_deg"], 0.5)          # Real lean is not baked into the mount
        level = M.solve(still + tilts, old_mount=UPSTREAM)
        self.assertGreater(level["parts"]["total_deg"], 1.0)     # The old level assumption would have


def frames(g, n=200, w=0.005, joints=HOME, posture="holding"):
    return [{"t_ns": i, "g": M.unit(tuple(g)), "w": w, "joints": joints, "posture": posture} for i in range(n)]


class QualityTests(unittest.TestCase):
    def test_pass_and_fail(self):
        self.assertEqual(verdict(summarize(frames((0, 0, -1)))), [])
        off = (math.sin(math.radians(2)), 0, -math.cos(math.radians(2)))
        self.assertTrue(any("deg off" in f for f in verdict(summarize(frames(off)))))
        self.assertTrue(any("Gyro" in f for f in verdict(summarize(frames((0, 0, -1), w=0.05)))))
        jumpy = frames((0, 0, -1))
        jumpy[50] = dict(jumpy[50], g=M.unit((0.2, 0, -1)))
        self.assertTrue(any("jumped" in f for f in verdict(summarize(jumpy))))

    def test_ready_requires_verified_mount_and_same_mount(self):
        q = Quality(tempfile.mkdtemp())
        self.assertFalse(q.ready([1, 0, 0, 0], True)["ok"])
        q.last = {"ok": True, "mount": [1, 0, 0, 0]}
        self.assertTrue(q.ready([1, 0, 0, 0], True)["ok"])
        self.assertFalse(q.ready([1, 0, 0, 0], False)["ok"])
        self.assertFalse(q.ready([0, 1, 0, 0], True)["ok"])

    def test_drift_alert_from_live_frames(self):
        q = Quality(tempfile.mkdtemp())
        off = M.unit((math.sin(math.radians(3)), 0, -math.cos(math.radians(3))))
        state = {"joints": HOME, "safety": {"gravity": list(off)}, "imu": {"gyro": [0.0, 0.0, 0.001]}}
        import time as _t
        t0 = _t.monotonic()
        orig = _t.monotonic
        try:
            for i in range(40):
                _t.monotonic = lambda i=i: t0 + i * 0.1
                q.tick(dict(state, t_ns=i), "holding", [1, 0, 0, 0])
        finally:
            _t.monotonic = orig
        self.assertIsNotNone(q.drift_alert)
        self.assertGreater(q.drift_alert["deg"], 2.5)
        self.assertFalse(q.ready([1, 0, 0, 0], True)["ok"])


class AiImageTests(unittest.TestCase):
    def test_image_parts_become_anthropic_image_blocks(self):
        payload = to_anthropic([{"role": "user", "content": [
            {"type": "text", "text": "look"},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,QUJD"}},
            {"type": "image_url", "image_url": {"url": "https://example.com/x.png"}}]}], model="m")
        blocks = payload["messages"][0]["content"]
        self.assertEqual(blocks[1], {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "QUJD"}})
        self.assertEqual(len(blocks), 2)      # Remote URLs are dropped, never fetched


if __name__ == "__main__":
    unittest.main()
