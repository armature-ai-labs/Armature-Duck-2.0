"""IMU acceptance test ("Ready for policy") and the background drift watch.

Both read the same live frames robotd already streams (body-frame gravity, gyro, joint angles) and compare the
measured trunk attitude with what the joint angles predict for a duck standing flat at HOME (imu_home).
Neither ever changes the calibration: they measure, log and tell the user.
"""
import json
import math
import os
import time

from . import imu_calib as M
from . import imu_home

ACCEPT_SECONDS = 30.0
ACCEPT_MIN_FRAMES = 150
RESIDUAL_MAX_DEG = 1.0          # Leftover mounting error the policy should see at HOME
GYRO_MEAN_MAX = 0.02            # rad/s: gyro norm averaged while still (bias + noise)
GYRO_P95_MAX = 0.06             # rad/s
JUMP_DEG = 2.0                  # Gravity direction change between consecutive frames that cannot be real while standing still
DRIFT_ALERT_DEG = 1.5
DRIFT_WINDOW_S = 3.0
DRIFT_GAP_S = 60.0
DRIFT_KEEP = 300


def frame_of(state, posture):
    """Pick what we need from robotd's robot.state and the Studio posture; None if unusable."""
    if not isinstance(state, dict):
        return None
    g = (state.get("safety") or {}).get("gravity")
    imu = state.get("imu") if isinstance(state.get("imu"), dict) else {}
    gyro = imu.get("gyro_rad_s", imu.get("gyro"))
    joints = state.get("joints")
    if not (isinstance(g, list) and len(g) == 3 and isinstance(joints, list) and len(joints) == 15):
        return None
    try:
        g = M.unit(tuple(float(x) for x in g))
        w = math.sqrt(sum(float(x) ** 2 for x in gyro)) if isinstance(gyro, list) and len(gyro) == 3 else None
    except (TypeError, ValueError):
        return None
    if g is None:
        return None
    return {"t_ns": state.get("t_ns"), "g": g, "w": w, "joints": joints, "posture": posture}


def _mean_joints(frames):
    n = len(frames)
    return [sum(float(f["joints"][i]) for f in frames) / n for i in range(15)]


def summarize(frames):
    """Residual / gyro / jump statistics over a list of still HOME frames."""
    if not frames:
        return None
    g = M.mean_dir([f["g"] for f in frames])
    exp = imu_home.expected(_mean_joints(frames))
    res = imu_home.residual(list(g), exp) if g else None
    ws = sorted(f["w"] for f in frames if f["w"] is not None)
    jumps = sum(1 for a, b in zip(frames, frames[1:]) if (M.angle_deg(a["g"], b["g"]) or 0.0) > JUMP_DEG)
    return {"frames": len(frames), "expected": exp, "residual": res,
            "gyro_mean": round(sum(ws) / len(ws), 4) if ws else None,
            "gyro_p95": round(ws[int(0.95 * (len(ws) - 1))], 4) if ws else None, "jumps": jumps}


def verdict(stats):
    """List of plain-language failures (empty = pass)."""
    fails = []
    if not stats or stats["frames"] < ACCEPT_MIN_FRAMES:
        return ["Not enough steady frames: keep the duck standing still at HOME for the whole test"]
    exp, res = stats["expected"], stats["residual"]
    if exp is None or res is None:
        fails.append("Joint angles or gravity were not available")
    else:
        if not exp["ok"]:
            fails.append(exp["why"])
        if res["deg"] > RESIDUAL_MAX_DEG:
            fails.append(f"IMU still reads {res['deg']:.1f} deg off the trunk at HOME (pitch {res['pitch_deg']:+.1f}, "
                         f"roll {res['roll_deg']:+.1f}; must be under {RESIDUAL_MAX_DEG:g} deg): redo the standing calibration")
    if stats["gyro_mean"] is None:
        fails.append("Gyro readings were missing")
    elif stats["gyro_mean"] > GYRO_MEAN_MAX or (stats["gyro_p95"] or 0) > GYRO_P95_MAX:
        fails.append(f"Gyro is not quiet while still (mean {stats['gyro_mean']:.3f} rad/s, p95 {stats['gyro_p95']:.3f}): "
                     "check nothing touches the duck and the board is fixed firmly")
    if stats["jumps"]:
        fails.append(f"Gravity reading jumped {stats['jumps']} time(s) while standing still: check the IMU cable and mounting")
    return fails


class Quality:
    """Holds the acceptance test state and drift watch; fed at ~10 Hz by Studio."""

    def __init__(self, state_dir, log=None):
        self.state_dir, self.log = state_dir, log
        self.test = None            # Running test: {"started", "frames", "aborted"}
        self.last = self._load("imu-acceptance.json")
        self._win, self._last_drift_at, self._episode_logged = [], 0.0, False
        self.drift_alert = None

    def _load(self, name):
        try:
            with open(os.path.join(self.state_dir, name), encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else None
        except (OSError, ValueError):
            return None

    def _save(self, name, data):
        os.makedirs(self.state_dir, exist_ok=True)
        tmp = os.path.join(self.state_dir, name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, os.path.join(self.state_dir, name))

    # ---- acceptance test ----

    def start(self, mount, by=None):
        self.test = {"started": time.monotonic(), "frames": [], "mount": mount, "by": by, "msg": None, "last_t": None}

    def cancel(self):
        self.test = None

    def _feed_test(self, fr):
        t = self.test
        if fr is None or fr["posture"] != "holding":
            t["msg"] = "Waiting: stand the duck at HOME (Enable Stance) and keep hands off"
            t["frames"] = []
            t["started"] = time.monotonic()
            return
        if fr["t_ns"] is not None and fr["t_ns"] == t["last_t"]:
            return
        t["last_t"] = fr["t_ns"]
        if fr["w"] is not None and fr["w"] > 0.35:
            t["msg"] = "Movement detected: the timer restarted (hands off, nothing touching the duck)"
            t["frames"] = []
            t["started"] = time.monotonic()
            return
        t["msg"] = None
        t["frames"].append(fr)
        if time.monotonic() - t["started"] >= ACCEPT_SECONDS:
            stats = summarize(t["frames"])
            fails = verdict(stats)
            self.last = {"ok": not fails, "fails": fails, "at": time.time(), "mount": t["mount"], "by": t["by"],
                         "stats": stats}
            self.test = None
            try:
                self._save("imu-acceptance.json", self.last)
            except OSError:
                pass
            if self.log:
                (self.log.info if not fails else self.log.warn)(
                    "IMU acceptance test " + ("passed" if not fails else "failed: " + "; ".join(fails)), cat="IMU",
                    raw=json.dumps(stats, ensure_ascii=False)[:1500])

    def test_view(self):
        t = self.test
        if not t:
            return None
        return {"running": True, "elapsed": round(time.monotonic() - t["started"], 1), "total": ACCEPT_SECONDS,
                "frames": len(t["frames"]), "msg": t["msg"]}

    # ---- drift watch ----

    def _feed_drift(self, fr, mount):
        if fr is None or fr["posture"] != "holding" or (fr["w"] is not None and fr["w"] > 0.08):
            if self._win and fr is not None and fr["posture"] != "holding":
                self._episode_logged = False        # New stand episode next time
            self._win = []
            return
        self._win.append((time.monotonic(), fr))
        while self._win and self._win[-1][0] - self._win[0][0] > DRIFT_WINDOW_S:
            self._win.pop(0)
        if (len(self._win) < 20 or self._win[-1][0] - self._win[0][0] < DRIFT_WINDOW_S * 0.9
                or self._episode_logged or time.monotonic() - self._last_drift_at < DRIFT_GAP_S):
            return
        stats = summarize([f for _, f in self._win])
        exp, res = stats["expected"], stats["residual"]
        if not exp or not res or not exp["ok"] or stats["jumps"]:
            return
        self._episode_logged, self._last_drift_at = True, time.monotonic()
        row = {"at": time.time(), "deg": res["deg"], "pitch_deg": res["pitch_deg"], "roll_deg": res["roll_deg"],
               "lean_deg": exp["lean_deg"], "mount": mount}
        path = os.path.join(self.state_dir, "imu-drift.jsonl")
        try:
            os.makedirs(self.state_dir, exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            self._trim(path)
        except OSError:
            pass
        if res["deg"] > DRIFT_ALERT_DEG:
            first = self.drift_alert is None
            self.drift_alert = row
            if first and self.log:
                self.log.warn(f"IMU reads {res['deg']:.1f} deg off the trunk at HOME (was calibrated under 1 deg): "
                              "recheck the IMU before walking", cat="IMU", raw=json.dumps(row),
                              hint="IMU page: run the acceptance test; recalibrate if it fails. Studio never changes it on its own")
        else:
            self.drift_alert = None

    def _trim(self, path):
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
        if len(lines) > DRIFT_KEEP:
            with open(path, "w", encoding="utf-8") as f:
                f.writelines(lines[-DRIFT_KEEP:])

    def drift_view(self, n=12):
        rows = []
        try:
            with open(os.path.join(self.state_dir, "imu-drift.jsonl"), encoding="utf-8") as f:
                for line in f.readlines()[-n:]:
                    try:
                        rows.append(json.loads(line))
                    except ValueError:
                        pass
        except OSError:
            pass
        return {"alert": self.drift_alert, "history": rows, "alert_deg": DRIFT_ALERT_DEG}

    def dismiss(self):
        self.drift_alert = None

    # ---- tick ----

    def tick(self, state, posture, mount):
        fr = frame_of(state, posture)
        if self.test is not None:
            self._feed_test(fr)
        self._feed_drift(fr, mount)

    def ready(self, mount, verified):
        """'Ready for policy' = robotd-verified mount + passed acceptance on this exact mount + no drift alert since."""
        why = []
        if not verified:
            why.append("robotd has not verified the IMU mount yet")
        last = self.last
        if not last:
            why.append("Run the 30 s acceptance test")
        elif not last.get("ok"):
            why.append("Last acceptance test failed")
        elif not mount or not last.get("mount") or any(abs(a - b) > 1e-6 for a, b in zip(last["mount"], mount)):
            why.append("The mount changed since the last acceptance test: run it again")
        if self.drift_alert:
            why.append(f"Drift watch: IMU read {self.drift_alert['deg']:.1f} deg off at HOME since then")
        return {"ok": not why, "why": why}
