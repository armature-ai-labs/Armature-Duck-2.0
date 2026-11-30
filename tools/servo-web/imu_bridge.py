"""STM32 IMU observation through the locally installed J-Link DLL.

The application makes no flash/program, Reset, Halt, memory-write, or probe
update API calls. It requests that the SDK disable work-RAM initialization on
connect and implicit Go on close. This is not a guarantee of zero target side effects:
device-specific SDK connection/debug initialization may still alter state.
Validate behavior against the actual DLL/target logs. The config's resume flag opts
in to Go() only after firmware verification if the CPU is halted. All DLL calls
belong to one worker thread.

SwdReader is the same observation through pyOCD, for ST-Link or CMSIS-DAP
(DAPLink) probes: check target voltage, attach without reset/halt, verify the
board Flash against the HEX, then read the same RAM snapshot. J-Link probes are
refused there (use JLinkReader), see the SwdReader docstring.
"""
from __future__ import annotations

import ctypes as ct
from dataclasses import dataclass
import hashlib
import logging
import math
import os
from pathlib import Path
import re
import struct
import threading
import time
from typing import Any

LOGGER = logging.getLogger("imu_bridge")
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FIRMWARE = PROJECT_ROOT / "hardware/imu_to_dxl/firmware/Build/imu_to_dxl.hex"
DEFAULT_MAP = None  # Optional locally generated map, never required by the checkout.
VALIDATED_SHA256 = "66bc7c532f5a1ad87e3dfff71a4b51f8c4f20840a8f62436874fa5b7c665938e"
# These symbols were reviewed against the map for the exact image above:
# firmware 0.2.0 (Feetech protocol), Keil MDK 5.41 / Arm Compiler 6.22, 10724 bytes.
# (0.1.0, Dynamixel 2.0: 69bdaea7..., sample 0x20000064, tick 0x20000BE0.)
# A different build must be reviewed before adding a new digest/layout pair.
SAMPLE_ADDRESS = 0x2000006C
TICK_ADDRESS = 0x20000A34
SNAPSHOT_SIZE = 60
SENSOR_STALE_MS = 100
HOST_STALE_MS = 350
SWD_FREQUENCY_HZ = 100_000  # with J-Link Same path: first board 4 MHz Download transfer failed


class BridgeError(RuntimeError):
    pass


def validate_probe_settings(dll_path: Path | None, serial: int | None) -> tuple[Path, int]:
    """Require an explicit probe identity and installed DLL before hardware access."""
    if isinstance(serial, bool) or not isinstance(serial, int) or not 1 <= serial <= 0xFFFFFFFF:
        raise BridgeError("The real board mode must be filled in with valid --probe-serial / probe_serial(J-Link Positive integer serial number, cannot be 0).")
    if dll_path is None:
        raise BridgeError("Real board mode must be filled in --dll / dll, Points to the local installation JLink_x64.dll.")
    path = Path(dll_path).expanduser().resolve()
    if not path.is_file():
        raise BridgeError(f"J-Link DLL File does not exist: {path}; Please fill in the actual installation path.")
    return path, serial


@dataclass(frozen=True)
class FirmwareLayout:
    image: bytes
    sha256: str
    sample_address: int
    tick_address: int


def read_firmware_image(firmware: Path) -> bytes:
    """Decode the committed Intel HEX without a BIN/MAP or extra dependency.

    Accept only contiguous STM32G031 main-flash data with checked record
    checksums, lengths, addresses and EOF. Never silently fill holes or accept
    overlapping records. The SHA check below still pins every decoded byte.
    """
    firmware = Path(firmware)
    if firmware.suffix.lower() != ".hex":
        return firmware.read_bytes()  # Optional local BIN, still digest-checked.
    cells = {}
    upper = 0
    eof = False
    try:
        lines = firmware.read_text(encoding="ascii").splitlines()
        for number, line in enumerate(lines, 1):
            if not line.strip():
                continue
            if eof or not line.startswith(":"):
                raise ValueError(f"unexpected record at line {number}")
            record = bytes.fromhex(line[1:])
            if len(record) < 5 or len(record) != record[0] + 5 or sum(record) & 0xFF:
                raise ValueError(f"record length/checksum at line {number}")
            size, address, kind = record[0], int.from_bytes(record[1:3], "big"), record[3]
            payload = record[4:-1]
            if kind == 0:
                start = upper + address
                if not size or address + size > 0x10000 or not 0x08000000 <= start < start + size <= 0x08010000:
                    raise ValueError(f"data outside main flash at line {number}")
                for offset, value in enumerate(payload):
                    if start + offset in cells:
                        raise ValueError(f"overlapping data at line {number}")
                    cells[start + offset] = value
            elif kind == 1 and size == 0 and address == 0:
                eof = True
            elif kind == 4 and size == 2 and address == 0:
                upper = int.from_bytes(payload, "big") << 16
            elif kind == 5 and size == 4 and address == 0:
                if not 0x08000000 <= int.from_bytes(payload, "big") < 0x08010000:
                    raise ValueError("entry point outside main flash")
            else:
                raise ValueError(f"unsupported HEX record at line {number}")
        if not eof or not cells or min(cells) != 0x08000000 or len(cells) != max(cells) - 0x08000000 + 1:
            raise ValueError("missing EOF or non-contiguous flash image")
        return bytes(cells[address] for address in range(0x08000000, max(cells) + 1))
    except (ValueError, UnicodeError) as exc:
        raise BridgeError(f"firmware HEX Invalid: {exc}") from exc


def validate_firmware_layout(binary: Path, map_file: Path | None = None) -> FirmwareLayout:
    """Tie the RAM schema to the exact validated executable, never just a name."""
    image = read_firmware_image(binary)
    digest = hashlib.sha256(image).hexdigest()
    if digest != VALIDATED_SHA256:
        raise BridgeError("The firmware file is different from the verified version: need to check first RAM Structure and address, guessing reading is prohibited.")
    if map_file is None:
        return FirmwareLayout(image, digest, SAMPLE_ADDRESS, TICK_ADDRESS)
    text = map_file.read_text(encoding="utf-8", errors="replace")

    def symbol(name: str, size: int, address: int, object_name: str) -> int:
        matches = re.findall(
            rf"^\s*{re.escape(name)}\s+0x([0-9a-fA-F]+)\s+Data\s+(\d+)\s+([^\r\n]+)",
            text, re.MULTILINE,
        )
        if len(matches) != 1:
            raise BridgeError(f"in link map {name} Missing or not unique.")
        found, found_size, owner = matches[0]
        value = int(found, 16)
        if int(found_size) != size or value != address or not owner.startswith(object_name + "("):
            raise BridgeError(f"{name} The address, size or module does not match the verified firmware.")
        if not 0x20000000 <= value < value + size <= 0x20002000:
            raise BridgeError(f"{name} Exceeded STM32G031 of SRAM Range.")
        return value

    sample = symbol("sample", SNAPSHOT_SIZE, SAMPLE_ADDRESS, "imu.o")
    tick = symbol("tick_ms", 4, TICK_ADDRESS, "board.o")
    return FirmwareLayout(image, digest, sample, tick)


def decode_quaternion(packed: tuple[int, int, int]) -> list[float]:
    """ST SFLP stores binary16 xyz; w is reconstructed nonnegative.

    0000/0000/0000 is the firmware's unavailable marker. 8000/0000/0000
    (IEEE negative zero) is a valid identity rotation, not the marker.
    """
    if not any(packed):
        raise BridgeError("Quaternion is not ready mark.")
    xyz = struct.unpack("<3e", struct.pack("<3H", *packed))
    if not all(math.isfinite(value) for value in xyz):
        raise BridgeError("Quaternion contains NaN or infinite value.")
    squared = sum(value * value for value in xyz)
    if squared > 1.02:
        raise BridgeError("Quaternion exceeded SFLP Valid range.")
    values = [*xyz, math.sqrt(max(0.0, 1.0 - squared))]
    norm = math.sqrt(sum(value * value for value in values))
    return [value / norm for value in values]


def empty_frame(mode: str, status: str, message: str) -> dict[str, Any]:
    return {
        "type": "imu", "service": "microduck-imu-viewer", "mode": mode, "status": status,
        "connected": False, "live": False, "quaternion_xyzw": None,
        "accel_g": None, "gyro_dps": None, "sample_count": None,
        "gyro_count": None, "accel_count": None, "ready": 0,
        "configured": 0, "who_am_i": None, "error": None,
        "errors": {key: None for key in ("imu", "spi", "fifo", "quaternion", "recovery")},
        "voltage_mv": None, "age_ms": None, "hz": 0.0,
        "coherence": "best_effort", "message": message,
        "timestamp_ms": int(time.time() * 1000),
    }


def decode_snapshot(raw: bytes, tick_ms: int, *, voltage_mv: int | None = None,
                    coherence: str = "best_effort") -> dict[str, Any]:
    if len(raw) != SNAPSHOT_SIZE:
        raise BridgeError(f"Wrong snapshot length: {len(raw)}, Expected {SNAPSHOT_SIZE}.")
    ready, who_am_i, configured, error = raw[:4]
    gyro = struct.unpack_from("<3h", raw, 4)
    accel = struct.unpack_from("<3h", raw, 10)
    packed = struct.unpack_from("<3H", raw, 16)
    sample_count, gyro_count, accel_count, last_gyro, last_quat, spi, fifo, invalid, recovery = struct.unpack_from("<9I", raw, 24)
    gyro_age = (tick_ms - last_gyro) & 0xFFFFFFFF
    quat_age = (tick_ms - last_quat) & 0xFFFFFFFF
    # A modular difference in the upper half of uint32 means the captured
    # sensor timestamp is ahead of tick, not that this sample is 49 days old.
    # Normal timer wrap (e.g. last=0xfffffff8, tick=3) still yields +11 ms.
    inconsistent_time = gyro_age >= 0x80000000 or quat_age >= 0x80000000
    age = None if inconsistent_time else max(gyro_age, quat_age)
    frame = empty_frame("live", "stale", "Waiting IMU Valid sampling.")
    frame.update({
        "connected": True, "ready": ready, "who_am_i": who_am_i,
        "configured": configured, "error": error,
        "sample_count": sample_count, "gyro_count": gyro_count, "accel_count": accel_count,
        "errors": {"imu": error, "spi": spi, "fifo": fifo, "quaternion": invalid, "recovery": recovery},
        "age_ms": age, "voltage_mv": voltage_mv, "coherence": coherence,
        "tick_ms": tick_ms, "last_gyro_ms": last_gyro, "last_quat_ms": last_quat,
        "raw_accel": list(accel), "raw_gyro": list(gyro), "quat_fp16": list(packed),
    })
    if inconsistent_time:
        frame.update(coherence="inconsistent", message="Snapshot timestamps are inconsistent, pause attitude and wait for re-reading.")
    elif who_am_i != 0x70 or ready not in (0, 1) or configured not in (0, 1):
        frame.update(status="error", message="IMU The logo or status is abnormal, stop displaying the gesture..")
    elif error:
        frame.update(status="error", message=f"IMU Report error code {error}.")
    elif not ready or not configured or not sample_count:
        frame["message"] = "IMU Not ready yet, waiting for initialization and effective sampling."
    elif age >= SENSOR_STALE_MS:
        frame["message"] = f"Sensor sampling expired({age} ms), Posture paused."
    else:
        try:
            quaternion = decode_quaternion(packed)
        except BridgeError as exc:
            frame.update(status="error", message=str(exc))
        else:
            frame.update(
                status="live", live=True, quaternion_xyzw=quaternion,
                accel_g=[value * 0.000122 for value in accel],
                gyro_dps=[value * 0.0175 for value in gyro],
                message="Reading the real board; the posture can follow the movement of the board.",
            )
    return frame


class FreshnessTracker:
    """Detect a frozen CPU even if both RAM timestamps freeze together."""
    def __init__(self) -> None:
        self.count: int | None = None
        self.changed_at: float | None = None

    def apply(self, frame: dict[str, Any], now: float) -> dict[str, Any]:
        if frame["sample_count"] != self.count:
            self.count = frame["sample_count"]
            self.changed_at = now
        elif self.changed_at is not None and (now - self.changed_at) * 1000 >= HOST_STALE_MS:
            frame.update(status="stale", live=False, quaternion_xyzw=None, accel_g=None,
                         gyro_dps=None, message="The sample count has stopped increasing and the attitude has been paused.")
        return frame


class HardwareStatus(ct.Structure):
    _fields_ = [("VTarget", ct.c_uint16)] + [(name, ct.c_uint8) for name in ("tck", "tdi", "tdo", "tms", "tres", "trst")]


class JLinkReader:
    def __init__(self, layout: FirmwareLayout, dll_path: Path,
                 serial: int, resume: bool = False) -> None:
        self.layout, self.dll_path, self.serial, self.resume = layout, dll_path, serial, resume
        self.lib: Any = None
        self.opened = False
        self.dll_directory: Any = None
        self.voltage_mv: int | None = None
        self.callback: Any = None

    def command(self, command: str) -> None:
        error = ct.create_string_buffer(1024)
        rc = self.lib.JLINKARM_ExecCommand(command.encode("ascii"), error, len(error))
        if rc < 0 or error.value:
            raise BridgeError(f"J-Link Setup failed {command}: {rc} {error.value.decode(errors='replace')}")

    def connect(self) -> None:
        self.dll_path, self.serial = validate_probe_settings(self.dll_path, self.serial)
        if os.name != "nt" or ct.sizeof(ct.c_void_p) != 8:
            raise BridgeError("Required for real-time mode Windows 64 Bit Python and this machine J-Link driver.")
        self.dll_directory = os.add_dll_directory(str(self.dll_path.parent))
        self.lib = ct.CDLL(str(self.dll_path))
        callback_type = ct.CFUNCTYPE(None, ct.c_char_p)
        self.callback = callback_type(lambda msg: LOGGER.info("J-Link: %s", msg.decode(errors="replace")) if msg else None)
        declarations = {
            "ExecCommand": ([ct.c_char_p, ct.POINTER(ct.c_char), ct.c_int], ct.c_int),
            "EMU_SelectByUSBSN": ([ct.c_uint32], ct.c_int),
            "OpenEx": ([callback_type, callback_type], ct.c_char_p),
            "GetHWStatus": ([ct.POINTER(HardwareStatus)], ct.c_int),
            "TIF_Select": ([ct.c_int], ct.c_int), "SetSpeed": ([ct.c_uint32], None),
            "Connect": ([], ct.c_int), "IsConnected": ([], ct.c_int),
            "IsHalted": ([], ct.c_int), "Go": ([], None), "Close": ([], None),
            "ReadMemEx": ([ct.c_uint32, ct.c_uint32, ct.c_void_p, ct.c_uint32], ct.c_int),
        }
        for name, (args, result) in declarations.items():
            method = getattr(self.lib, "JLINKARM_" + name)
            method.argtypes, method.restype = args, result
        for command in ("DisableAutoUpdateFW", "SuppressInfoUpdateFW", "SuppressGUI = 1",
                        "SetRestartOnClose = 0"):
            self.command(command)
        if self.lib.JLINKARM_EMU_SelectByUSBSN(self.serial) < 0:
            raise BridgeError("Specified not found J-Link; Check USB, and let Keil Exit debugging.")
        error = self.lib.JLINKARM_OpenEx(self.callback, self.callback)
        if error:
            raise BridgeError("J-Link Open failed; please let Keil Exit debugging and close other probe tools." + error.decode(errors="replace"))
        self.opened = True
        # SDK Close defaults to a Go-equivalent resume. Configure before Open
        # (so unsupported options fail before acquiring a probe) and repeat
        # after Open in case it restored session defaults. This also protects
        # cleanup when subsequent connection/firmware verification fails.
        # https://kb.segger.com/J-Link_Command_Strings#SetRestartOnClose
        self.command("SetRestartOnClose = 0")
        self.read_voltage()
        for command in ("DisableFlashDL", "DisableFlashBPs", "InhibitConnectRetries = 1"):
            self.command(command)
        if self.lib.JLINKARM_TIF_Select(1) != 0:
            raise BridgeError("Unable to select SWD Interface.")
        self.lib.JLINKARM_SetSpeed(100)
        self.command("Device = STM32G031F8")
        # Apply after device selection, before target connect. Firmware
        # verification happens later and cannot undo SDK RAM initialization.
        # Both settings are mandatory: command() aborts on rejection.
        # https://kb.segger.com/J-Link_Command_Strings#SetInitWorkRAMOnConnect
        self.command("SetInitWorkRAMOnConnect = 0")
        self.command("SetRestartOnClose = 0")
        connected = self.lib.JLINKARM_IsConnected()
        if connected < 0:
            raise BridgeError("Unable to read target connection status.")
        if connected == 0 and self.lib.JLINKARM_Connect() < 0:
            raise BridgeError("SWD Connection failed, check SWDIO, SWCLK, GND, VTref Wiring.")
        if self.lib.JLINKARM_IsConnected() != 1:
            raise BridgeError("J-Link Not connected to target chip.")
        # Read from the actual target; this never programs the supplied image.
        self.command("InvalidateCache")
        actual = self.read(0x08000000, len(self.layout.image))
        if actual != self.layout.image:
            raise BridgeError("The on-board firmware is inconsistent with the verified file and refuses to continue reading. RAM Or resume execution.")
        halted = self.lib.JLINKARM_IsHalted()
        if halted not in (0, 1):
            raise BridgeError("Unable to read CPU Running state, no attempt to resume execution.")
        if halted == 1:
            if not self.resume:
                raise BridgeError("Target CPU Paused. Firmware verified; to resume operation, in IMU Set in configuration resume: true Restart the service after.")
            self.lib.JLINKARM_Go()
            if self.lib.JLINKARM_IsHalted() != 0:
                raise BridgeError("Failed to resume operation; check Keil residual breakpoint.")

    def read_voltage(self) -> int:
        status = HardwareStatus()
        if self.lib.JLINKARM_GetHWStatus(ct.byref(status)) != 0:
            raise BridgeError("Unable to read probe reference voltage, connection may be broken.")
        self.voltage_mv = int(status.VTarget)
        if not 3000 <= self.voltage_mv <= 3500:
            raise BridgeError(f"The target reference voltage is {self.voltage_mv} mV, Not in verified 3.3 V Within range.")
        return self.voltage_mv

    def read(self, address: int, size: int) -> bytes:
        if address < 0 or size <= 0 or address + size > 0x100000000:
            raise BridgeError("The read address or length exceeds the valid range.")
        # SEGGER UM08002, JLINKARM_ReadMemEx: AccessWidth=4 forces U32
        # accesses, 1 forces U8; NumBytes remains a byte count. Use aligned
        # words so an updating 32-bit tick/counter is not assembled from four
        # separate byte reads. This does NOT make the entire snapshot atomic.
        width = 4 if address % 4 == 0 and size % 4 == 0 else 1
        buf = (ct.c_uint32 * (size // 4))() if width == 4 else (ct.c_uint8 * size)()
        count = self.lib.JLINKARM_ReadMemEx(address, size, buf, width)
        if count != size:
            raise BridgeError(f"Failed to read 0x{address:08X}: {count}/{size} Bytes. Please check the wiring and restart the connection.")
        return bytes(buf)

    def snapshot(self) -> dict[str, Any]:
        if self.lib.JLINKARM_IsHalted() != 0:
            raise BridgeError("Target CPU Paused; not automatically resumed, attitude display stopped.")
        # No explicit halt per frame. Equal bracketing counters improve detection
        # of torn reads, but are not a seqlock: telemetry explicitly says so.
        return bracketed_snapshot(self.read, self.layout, self.voltage_mv)

    def close(self) -> None:
        if self.opened:
            self.lib.JLINKARM_Close()
            self.opened = False
        if self.dll_directory is not None:
            self.dll_directory.close()
            self.dll_directory = None


def bracketed_snapshot(read, layout: FirmwareLayout, voltage_mv: int | None) -> dict[str, Any]:
    """with JLinkReader.snapshot The same set of reading methods: read the sampling count once before and after the snapshot. If they are equal, there is no tearing.."""
    address = layout.sample_address
    for attempt in range(2):
        before = struct.unpack("<I", read(address + 24, 4))[0]
        raw = read(address, SNAPSHOT_SIZE)
        tick = struct.unpack("<I", read(layout.tick_address, 4))[0]
        after = struct.unpack("<I", read(address + 24, 4))[0]
        inner = struct.unpack_from("<I", raw, 24)[0]
        coherence = "counter_stable" if before == inner == after else "best_effort"
        frame = decode_snapshot(raw, tick, voltage_mv=voltage_mv, coherence=coherence)
        frame["read_attempts"] = attempt + 1
        if frame["coherence"] != "inconsistent":
            break
    return frame


class SwdReader:
    """pyOCD Observation: ST-Link / CMSIS-DAP(DAPLink).J-Link Don’t go here, use --imu-jlink.

    No programming, no writing RAM, No reset, no pause: connect_mode=attach, resume_on_disconnect=False
    (Not implicit when disconnecting Go), no_config=True(Do not load the current directory pyocd.yaml / User script).
    target_override=cortex_m: Press General Cortex-M Connected, read-only memory, no need for chip package and Flash Algorithm.
    Follow JLinkReader Same as comparing the board byte by byte first Flash with HEX, If inconsistent, do not read. RAM.

    This does not mean zero impact on the target: attach Still writing debug registers(DHCSR.C_DEBUGEN, DEMCR.TRCENA,
    FPB/DWT enabled), after disconnection C_DEBUGEN Keep set —— During this period, the firmware BKPT Will stop CPU instead of entering HardFault.
    Actual measurement(ST-LINK/V2, 100 kHz)Continuous connections will not restart the board.

    J-Link Sutra pyOCD Will default to 19 Foot Offering 5 V(jlink.power), Possibility to silently upgrade probe firmware,
    No guarantee when closing Go, bypassed JLinkReader protection, so it is directly rejected here..
    """

    def __init__(self, layout: FirmwareLayout, probe_id: str | None = None, resume: bool = False) -> None:
        self.layout, self.probe_id, self.resume = layout, probe_id, resume
        self.session: Any = None
        self.target: Any = None
        self.halted_state: Any = None
        self.voltage_mv: int | None = None
        self.probe_name: str | None = None
        self.probe_uid: str | None = None

    @staticmethod
    def options() -> dict[str, Any]:
        return {"target_override": "cortex_m", "connect_mode": "attach", "frequency": SWD_FREQUENCY_HZ,
                "resume_on_disconnect": False, "auto_unlock": False, "no_config": True}

    def choose_probe(self, probes: list[Any]) -> Any:
        def is_jlink(p: Any) -> bool:
            return type(p).__name__ == "JLinkProbe"
        found = "; ".join(f"{p.description} {p.unique_id}" for p in probes)
        jlink_hint = "J-Link Please use instead --imu-jlink(Go SEGGER Official DLL, With protection of no power supply, no firmware upgrade, no implicit resumption of operation)."
        if not probes:
            raise BridgeError("Debugger not found(ST-Link / DAPLink); Check USB and driver, "
                              "and turn off Keil Debug, CubeProgrammer Waiting for a program occupying the debugger.")
        if self.probe_id is None or self.probe_id == "auto":
            usable = [p for p in probes if not is_jlink(p)]
            if not usable:
                raise BridgeError("only found J-Link." + jlink_hint)
            if len(usable) > 1:
                raise BridgeError(f"inserted {len(usable)} A debugger, use --imu-swd <UID> Specify one: {found}")
            return usable[0]
        matches = [p for p in probes if p.unique_id == self.probe_id]
        if not matches:
            raise BridgeError(f"Not found UID for {self.probe_id} The debugger; currently plugged in: {found}")
        if is_jlink(matches[0]):
            raise BridgeError("The specified J-Link." + jlink_hint)
        return matches[0]

    def connect(self) -> None:
        try:
            from pyocd.core.helpers import ConnectHelper
            from pyocd.core.session import Session
            from pyocd.core.target import Target
        except ImportError as exc:
            raise BridgeError("SWD Mode required pyOCD: pip install pyocd") from exc
        self.halted_state = Target.State.HALTED
        chosen = self.choose_probe(list(ConnectHelper.get_all_connected_probes(blocking=False)))
        self.probe_name, self.probe_uid = chosen.description, chosen.unique_id
        LOGGER.info("SWD Probe: %s %s(%s)", self.probe_name, self.probe_uid, type(chosen).__name__)

        # No. 1 Step: Only open the debugger, do not touch the chip, first look at the target voltage(JLinkReader Also check the voltage before connecting the chip).
        probe_only = Session(chosen, options=self.options())
        try:
            probe_only.open(init_board=False)
        except Exception as exc:
            self.close_session(probe_only)
            raise BridgeError(f"Failed to open debugger({type(exc).__name__}: {exc}): May be Keil Debug, "
                              "CubeProgrammer occupied, or ST-Link Firmware is too old (use CubeProgrammer Upgrade).") from exc
        try:
            self.check_voltage(probe_only.probe)
        finally:
            self.close_session(probe_only)

        # No. 2 step: attach to chip.
        self.session = Session(chosen, options=self.options())
        try:
            self.session.open()
        except Exception as exc:
            raise BridgeError(f"SWD Failed to connect to chip({type(exc).__name__}: {exc}): "
                              "Check SWDIO, SWCLK, GND, VTref Wiring and powering the board.") from exc
        self.target = self.session.target
        # No. 3 Step: Read only on board Flash Do comparison, never flash.
        actual = self.read(0x08000000, len(self.layout.image))
        if actual != self.layout.image:
            raise BridgeError("The on-board firmware is inconsistent with the verified file and refuses to continue reading. RAM Or resume execution.")
        if self.is_halted():
            if not self.resume:
                raise BridgeError("Target CPU Paused. Firmware has been verified; if you need to resume operation, exit Keil Power on again after debugging.")
            try:
                self.target.resume()
            except Exception as exc:
                raise BridgeError(f"Failed to resume operation({type(exc).__name__}: {exc}).") from exc
            if self.is_halted():
                raise BridgeError("Failed to resume operation; check Keil residual breakpoint.")

    def check_voltage(self, probe: Any) -> int | None:
        # pyOCD There are only ST-Link Can measure target voltage (private interface _link).No such interface(DAPLink)Don’t show or block;
        # There is an interface but the read fails or cannot be read. It will be handled as a connection exception and will not be let go quietly..
        link = getattr(probe, "_link", None)
        getter = getattr(link, "get_target_voltage", None)
        if getter is None:
            self.voltage_mv = None
            return None
        try:
            getter()
            volts = link.target_voltage
        except Exception as exc:
            raise BridgeError(f"Failed to read target voltage({type(exc).__name__}: {exc}), Debugger may be disconnected.") from exc
        if not isinstance(volts, (int, float)) or not math.isfinite(volts):
            raise BridgeError("Target voltage not read: check J3.6 Whether to receive the debugger VTref/TVCC.")
        self.voltage_mv = int(round(volts * 1000))
        if self.voltage_mv < 500:
            raise BridgeError(f"The target voltage is only {self.voltage_mv} mV: J3.6 Not received VTref/TVCC, Or the board is not powered on.")
        if not 3000 <= self.voltage_mv <= 3500:
            raise BridgeError(f"The target reference voltage is {self.voltage_mv} mV, Not in verified 3.3 V Within range.")
        return self.voltage_mv

    def read_voltage(self) -> int | None:
        return self.check_voltage(getattr(self.session, "probe", None))

    def is_halted(self) -> bool:
        try:
            return self.target.get_state() == self.halted_state
        except Exception as exc:
            raise BridgeError(f"Read CPU Running status failed({type(exc).__name__}: {exc}): "
                              "The board may have lost power, or SWD The thread is loose.") from exc

    def read(self, address: int, size: int) -> bytes:
        if address < 0 or size <= 0 or address + size > 0x100000000:
            raise BridgeError("The read address or length exceeds the valid range.")
        try:
            # Press when aligning 32 bit word read to avoid the count being updated being split into 4 read and spell out the sub-byte.
            if address % 4 == 0 and size % 4 == 0:
                words = self.target.read_memory_block32(address, size // 4)
                data = struct.pack(f"<{len(words)}I", *words)
            else:
                data = bytes(self.target.read_memory_block8(address, size))
        except Exception as exc:
            raise BridgeError(f"Failed to read 0x{address:08X}({type(exc).__name__}: {exc})."
                              "Please check the wiring and restart the connection.") from exc
        if len(data) != size:
            raise BridgeError(f"Failed to read 0x{address:08X}: {len(data)}/{size} Byte.")
        return data

    def snapshot(self) -> dict[str, Any]:
        if self.is_halted():
            raise BridgeError("Target CPU Paused; not automatically resumed, attitude display stopped.")
        return bracketed_snapshot(self.read, self.layout, self.voltage_mv)

    @staticmethod
    def close_session(session: Any) -> None:
        try:
            session.close()
        except Exception as exc:
            LOGGER.warning("Error closing debugger connection: %s: %s", type(exc).__name__, exc)
        # When the opening fails halfway session.close() It may be thought that the probe is not on, USB But it has been occupied. This place will be closed again..
        probe = getattr(session, "probe", None)
        if probe is not None and getattr(probe, "is_open", False):
            try:
                probe.close()
            except Exception as exc:
                LOGGER.warning("Close debugger USB Error: %s: %s", type(exc).__name__, exc)

    def close(self) -> None:
        session, self.session, self.target = self.session, None, None
        if session is not None:
            self.close_session(session)


class BridgeService:
    def __init__(self, *, demo: bool = False, resume: bool = False,
                 firmware: Path = DEFAULT_FIRMWARE, map_file: Path | None = DEFAULT_MAP,
                 dll_path: Path | None = None, serial: int | None = None,
                 hz: float = 20.0, connect_attempts: int = 3,
                 backend: str = "jlink", probe_id: str | None = None) -> None:
        if backend not in ("jlink", "swd"):
            raise BridgeError(f"Unknown probe backend: {backend}")
        if not demo and backend == "jlink":
            dll_path, serial = validate_probe_settings(dll_path, serial)
        self.demo, self.resume, self.backend, self.probe_id = demo, resume, backend, probe_id
        self.firmware, self.map_file, self.dll_path = firmware, map_file, dll_path
        self.serial, self.hz, self.connect_attempts = serial, max(1.0, min(hz, 20.0)), connect_attempts
        self.lock = threading.Lock()
        self.lifecycle_lock = threading.Lock()
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None
        self.last_publish = time.monotonic()
        connecting = "Connecting J-Link And verify the firmware." if backend == "jlink" else "Connecting debugger(pyOCD)And verify the firmware."
        self.frame = empty_frame("demo" if demo else "live", "disconnected", "Starting demo." if demo else connecting)

    def publish(self, frame: dict[str, Any]) -> None:
        frame["timestamp_ms"] = int(time.time() * 1000)
        frame.setdefault("backend", self.backend)  # The frames in the connection are also included, and the web page label will not be displayed first. J-Link
        with self.lock:
            self.frame = frame
            self.last_publish = time.monotonic()

    def get_status(self) -> dict[str, Any]:
        with self.lock:
            result = dict(self.frame)
            elapsed_ms = (time.monotonic() - self.last_publish) * 1000
        if result["live"] and elapsed_ms >= HOST_STALE_MS:
            result.update(status="stale", live=False, quaternion_xyzw=None, accel_g=None,
                          gyro_dps=None, hz=0.0, message="The data stream has timed out and the attitude display is paused..")
        return result

    def start(self) -> None:
        with self.lifecycle_lock:
            if self.thread is not None and self.thread.is_alive():
                raise BridgeError("A service only allows one probe reading thread.")
            self.stop_event.clear()
            self.thread = threading.Thread(target=self._run, name="imu-probe-owner", daemon=True)
            self.thread.start()

    def stop(self) -> None:
        with self.lifecycle_lock:
            self._stop_locked()

    def _stop_locked(self) -> None:
        self.stop_event.set()
        if self.thread is not None:
            self.thread.join(timeout=10)
            if self.thread.is_alive():
                raise BridgeError("The probe call is still exiting and starting a second connection is prohibited; please try again later..")

    def disconnect(self) -> None:
        self.stop()
        self.publish(empty_frame("demo" if self.demo else "live", "disconnected", "The connection has been released; you can return Keil Debugging, or restarting the service connection."))

    def reconnect(self) -> None:
        with self.lifecycle_lock:
            self._stop_locked()
            self.stop_event.clear()
            self.publish(empty_frame("demo" if self.demo else "live", "disconnected", "Reconnecting."))
            self.thread = threading.Thread(target=self._run, name="imu-probe-owner", daemon=True)
            self.thread.start()

    def _run_demo(self) -> None:
        started = time.monotonic()
        while not self.stop_event.is_set():
            elapsed = time.monotonic() - started
            x, y, z = (math.sin(elapsed * factor) * amplitude for factor, amplitude in ((0.7, 0.23), (0.9, 0.3), (0.4, 0.25)))
            frame = empty_frame("demo", "live", "Demo data: Not connecting or reading real board.")
            frame.update(connected=False, live=True, ready=1, configured=1, error=0,
                         quaternion_xyzw=[x, y, z, math.sqrt(1 - x*x - y*y - z*z)],
                         accel_g=[0.0, 0.0, 1.0], gyro_dps=[0.0, 0.0, 0.0],
                         sample_count=int(elapsed * 120), gyro_count=int(elapsed * 120),
                         accel_count=int(elapsed * 120), age_ms=0, hz=self.hz, coherence="demo",
                         errors={key: 0 for key in ("imu", "spi", "fifo", "quaternion", "recovery")})
            self.publish(frame)
            self.stop_event.wait(1 / self.hz)

    def _run(self) -> None:
        if self.demo:
            self._run_demo()
            return
        reader: JLinkReader | SwdReader | None = None
        try:
            layout = validate_firmware_layout(self.firmware, self.map_file)
            for attempt in range(self.connect_attempts):
                reader = (SwdReader(layout, self.probe_id, self.resume) if self.backend == "swd"
                          else JLinkReader(layout, self.dll_path, self.serial, self.resume))
                try:
                    reader.connect()
                    break
                except Exception as exc:
                    reader.close()
                    if attempt + 1 >= self.connect_attempts:
                        raise
                    frame = empty_frame("live", "disconnected", f"Connection attempt {attempt + 1}/{self.connect_attempts}: {exc}")
                    self.publish(frame)
                    if self.stop_event.wait(3):
                        return
            tracker = FreshnessTracker()
            previous: float | None = None
            smooth_hz = 0.0
            next_voltage_read = time.monotonic() + 2
            while not self.stop_event.is_set():
                started = time.monotonic()
                if started >= next_voltage_read:
                    reader.read_voltage()
                    next_voltage_read = started + 2
                frame = tracker.apply(reader.snapshot(), time.monotonic())
                now = time.monotonic()
                if previous is not None:
                    instant = 1.0 / max(0.0001, now - previous)
                    smooth_hz = instant if smooth_hz == 0 else smooth_hz * 0.8 + instant * 0.2
                previous = now
                frame.update(hz=round(smooth_hz, 1), firmware_sha256=layout.sha256,
                             sample_address=f"0x{layout.sample_address:08X}", backend=self.backend)
                if isinstance(reader, SwdReader):
                    frame.update(probe_name=reader.probe_name, probe_uid=reader.probe_uid)
                else:
                    frame.update(probe_serial=self.serial)
                self.publish(frame)
                self.stop_event.wait(max(0.0, 1 / self.hz - (time.monotonic() - started)))
        except Exception as exc:
            LOGGER.exception("IMU connection stopped")
            frame = empty_frame("live", "error", str(exc) + " Confirm wiring and Keil After exiting debugging, restart the tool.")
            self.publish(frame)
        finally:
            if reader is not None:
                reader.close()
