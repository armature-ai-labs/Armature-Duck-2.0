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
SWD_FREQUENCY_HZ = 100_000  # Same as J-Link path: 4 MHz caused transfer errors on initial board


class BridgeError(RuntimeError):
    pass


def validate_probe_settings(dll_path: Path | None, serial: int | None) -> tuple[Path, int]:
    """Require an explicit probe identity and installed DLL before hardware access."""
    if isinstance(serial, bool) or not isinstance(serial, int) or not 1 <= serial <= 0xFFFFFFFF:
        raise BridgeError("Live mode requires a valid --probe-serial / probe_serial (positive non-zero J-Link integer serial).")
    if dll_path is None:
        raise BridgeError("Live mode requires --dll / dll pointing to the local JLink_x64.dll.")
    path = Path(dll_path).expanduser().resolve()
    if not path.is_file():
        raise BridgeError(f"J-Link DLL file does not exist: {path}; specify the actual installation path.")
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
        raise BridgeError(f"Invalid firmware HEX: {exc}") from exc


def validate_firmware_layout(binary: Path, map_file: Path | None = None) -> FirmwareLayout:
    """Tie the RAM schema to the exact validated executable, never just a name."""
    image = read_firmware_image(binary)
    digest = hashlib.sha256(image).hexdigest()
    if digest != VALIDATED_SHA256:
        raise BridgeError("Firmware image does not match the validated build; verify RAM layout and addresses before reading.")
    if map_file is None:
        return FirmwareLayout(image, digest, SAMPLE_ADDRESS, TICK_ADDRESS)
    text = map_file.read_text(encoding="utf-8", errors="replace")

    def symbol(name: str, size: int, address: int, object_name: str) -> int:
        matches = re.findall(
            rf"^\s*{re.escape(name)}\s+0x([0-9a-fA-F]+)\s+Data\s+(\d+)\s+([^\r\n]+)",
            text, re.MULTILINE,
        )
        if len(matches) != 1:
            raise BridgeError(f"Symbol {name} missing or not unique in linker map.")
        found, found_size, owner = matches[0]
        value = int(found, 16)
        if int(found_size) != size or value != address or not owner.startswith(object_name + "("):
            raise BridgeError(f"Address, size, or owner of {name} does not match validated firmware.")
        if not 0x20000000 <= value < value + size <= 0x20002000:
            raise BridgeError(f"{name} is outside STM32G031 SRAM range.")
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
        raise BridgeError("Quaternion is the unready marker.")
    xyz = struct.unpack("<3e", struct.pack("<3H", *packed))
    if not all(math.isfinite(value) for value in xyz):
        raise BridgeError("Quaternion contains NaN or infinity.")
    squared = sum(value * value for value in xyz)
    if squared > 1.02:
        raise BridgeError("Quaternion exceeds valid SFLP norm range.")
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
        raise BridgeError(f"Invalid snapshot length: {len(raw)}, expected {SNAPSHOT_SIZE}.")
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
    frame = empty_frame("live", "stale", "Waiting for valid IMU samples.")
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
        frame.update(coherence="inconsistent", message="Inconsistent snapshot timestamps; attitude paused pending re-read.")
    elif who_am_i != 0x70 or ready not in (0, 1) or configured not in (0, 1):
        frame.update(status="error", message="Invalid IMU ID or status flags; attitude display stopped.")
    elif error:
        frame.update(status="error", message=f"IMU reported error code {error}.")
    elif not ready or not configured or not sample_count:
        frame["message"] = "IMU not ready yet; waiting for initialization and valid samples."
    elif age >= SENSOR_STALE_MS:
        frame["message"] = f"Sensor sample stale ({age} ms); attitude paused."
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
                message="Reading live board; attitude tracks board motion.",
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
                         gyro_dps=None, message="Sample counter stopped advancing; attitude paused.")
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
            raise BridgeError(f"J-Link command failed {command}: {rc} {error.value.decode(errors='replace')}")

    def connect(self) -> None:
        self.dll_path, self.serial = validate_probe_settings(self.dll_path, self.serial)
        if os.name != "nt" or ct.sizeof(ct.c_void_p) != 8:
            raise BridgeError("Live mode requires 64-bit Windows Python and the local J-Link driver.")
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
            raise BridgeError("Specified J-Link probe not found; check USB and exit Keil debugger.")
        error = self.lib.JLINKARM_OpenEx(self.callback, self.callback)
        if error:
            raise BridgeError("Failed to open J-Link; exit Keil debugger and close other probe tools. " + error.decode(errors="replace"))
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
            raise BridgeError("Unable to select SWD interface.")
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
            raise BridgeError("SWD connection failed; check SWDIO, SWCLK, GND, and VTref wiring.")
        if self.lib.JLINKARM_IsConnected() != 1:
            raise BridgeError("J-Link is not connected to the target MCU.")
        # Read from the actual target; this never programs the supplied image.
        self.command("InvalidateCache")
        actual = self.read(0x08000000, len(self.layout.image))
        if actual != self.layout.image:
            raise BridgeError("Board flash does not match validated firmware; refusing to read RAM or resume CPU.")
        halted = self.lib.JLINKARM_IsHalted()
        if halted not in (0, 1):
            raise BridgeError("Unable to read CPU run state; execution was not resumed.")
        if halted == 1:
            if not self.resume:
                raise BridgeError("Target CPU is halted. Firmware verified; to resume execution, set resume: true in IMU config and restart service.")
            self.lib.JLINKARM_Go()
            if self.lib.JLINKARM_IsHalted() != 0:
                raise BridgeError("Failed to resume execution; check for leftover breakpoints in Keil.")

    def read_voltage(self) -> int:
        status = HardwareStatus()
        if self.lib.JLINKARM_GetHWStatus(ct.byref(status)) != 0:
            raise BridgeError("Unable to read probe reference voltage; connection may be lost.")
        self.voltage_mv = int(status.VTarget)
        if not 3000 <= self.voltage_mv <= 3500:
            raise BridgeError(f"Target reference voltage is {self.voltage_mv} mV, outside validated 3.3 V range.")
        return self.voltage_mv

    def read(self, address: int, size: int) -> bytes:
        if address < 0 or size <= 0 or address + size > 0x100000000:
            raise BridgeError("Read address or length out of valid range.")
        # SEGGER UM08002, JLINKARM_ReadMemEx: AccessWidth=4 forces U32
        # accesses, 1 forces U8; NumBytes remains a byte count. Use aligned
        # words so an updating 32-bit tick/counter is not assembled from four
        # separate byte reads. This does NOT make the entire snapshot atomic.
        width = 4 if address % 4 == 0 and size % 4 == 0 else 1
        buf = (ct.c_uint32 * (size // 4))() if width == 4 else (ct.c_uint8 * size)()
        count = self.lib.JLINKARM_ReadMemEx(address, size, buf, width)
        if count != size:
            raise BridgeError(f"Read failed at 0x{address:08X}: {count}/{size} bytes. Check wiring and reconnect.")
        return bytes(buf)

    def snapshot(self) -> dict[str, Any]:
        if self.lib.JLINKARM_IsHalted() != 0:
            raise BridgeError("Target CPU is halted; not auto-resumed, attitude display stopped.")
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
    """Same read pattern as JLinkReader.snapshot: read sample counter before and after snapshot; equal means untorn."""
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
    """pyOCD observer for ST-Link / CMSIS-DAP (DAPLink). For J-Link use --imu-jlink instead.

    Never flashes, writes RAM, resets, or halts: uses connect_mode=attach,
    resume_on_disconnect=False (no implicit Go on disconnect), and no_config=True
    (ignores pyocd.yaml / user scripts in cwd). target_override=cortex_m connects as
    a generic Cortex-M for memory reads without requiring CMSIS packs or flash algorithms.
    Like JLinkReader, compares board Flash byte-for-byte against HEX before reading RAM.

    Note this is not zero-side-effect: attach still writes debug registers (DHCSR.C_DEBUGEN,
    DEMCR.TRCENA, FPB/DWT enables) and C_DEBUGEN stays set after disconnect, so firmware
    BKPT instructions will halt the CPU instead of entering HardFault. Tested on ST-LINK/V2
    at 100 kHz: repeated connects do not reset the board.

    J-Link via pyOCD supplies 5 V on pin 19 by default (jlink.power), may silently update
    probe firmware, and does not guarantee suppressing Go on close, bypassing JLinkReader
    safeguards; therefore J-Link probes are explicitly refused here.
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
        jlink_hint = "For J-Link use --imu-jlink (uses official SEGGER DLL with power, firmware-update, and resume guards)."
        if not probes:
            raise BridgeError("No debug probe found (ST-Link / DAPLink); check USB and drivers, "
                              "and close Keil debug, CubeProgrammer, or other tools holding the probe.")
        if self.probe_id is None or self.probe_id == "auto":
            usable = [p for p in probes if not is_jlink(p)]
            if not usable:
                raise BridgeError("Only J-Link probe found. " + jlink_hint)
            if len(usable) > 1:
                raise BridgeError(f"Found {len(usable)} debug probes; select one with --imu-swd <UID>: {found}")
            return usable[0]
        matches = [p for p in probes if p.unique_id == self.probe_id]
        if not matches:
            raise BridgeError(f"No debug probe found with UID {self.probe_id}; connected: {found}")
        if is_jlink(matches[0]):
            raise BridgeError("Selected probe is J-Link. " + jlink_hint)
        return matches[0]

    def connect(self) -> None:
        try:
            from pyocd.core.helpers import ConnectHelper
            from pyocd.core.session import Session
            from pyocd.core.target import Target
        except ImportError as exc:
            raise BridgeError("SWD mode requires pyOCD: pip install pyocd") from exc
        self.halted_state = Target.State.HALTED
        chosen = self.choose_probe(list(ConnectHelper.get_all_connected_probes(blocking=False)))
        self.probe_name, self.probe_uid = chosen.description, chosen.unique_id
        LOGGER.info("SWD probe: %s %s (%s)", self.probe_name, self.probe_uid, type(chosen).__name__)

        # Step 1: open only the probe without touching the target, and check target voltage.
        probe_only = Session(chosen, options=self.options())
        try:
            probe_only.open(init_board=False)
        except Exception as exc:
            self.close_session(probe_only)
            raise BridgeError(f"Failed to open debug probe ({type(exc).__name__}: {exc}): may be held by Keil debug "
                              "or CubeProgrammer, or ST-Link firmware is outdated (update via CubeProgrammer).") from exc
        try:
            self.check_voltage(probe_only.probe)
        finally:
            self.close_session(probe_only)

        # Step 2: attach to the target MCU.
        self.session = Session(chosen, options=self.options())
        try:
            self.session.open()
        except Exception as exc:
            raise BridgeError(f"Failed to attach SWD to target ({type(exc).__name__}: {exc}): "
                              "check SWDIO, SWCLK, GND, VTref wiring and board power.") from exc
        self.target = self.session.target
        # Step 3: read board Flash for byte-for-byte verification (never flashes).
        actual = self.read(0x08000000, len(self.layout.image))
        if actual != self.layout.image:
            raise BridgeError("Board flash does not match validated firmware; refusing to read RAM or resume CPU.")
        if self.is_halted():
            if not self.resume:
                raise BridgeError("Target CPU is halted. Firmware verified; to resume, exit Keil debug and power-cycle the board.")
            try:
                self.target.resume()
            except Exception as exc:
                raise BridgeError(f"Failed to resume CPU ({type(exc).__name__}: {exc}).") from exc
            if self.is_halted():
                raise BridgeError("Failed to resume CPU; check for leftover breakpoints in Keil.")

    def check_voltage(self, probe: Any) -> int | None:
        # In pyOCD only ST-Link exposes target voltage (private _link). Probes without it (DAPLink)
        # omit voltage and proceed; if present and reading fails, treat as connection error.
        link = getattr(probe, "_link", None)
        getter = getattr(link, "get_target_voltage", None)
        if getter is None:
            self.voltage_mv = None
            return None
        try:
            getter()
            volts = link.target_voltage
        except Exception as exc:
            raise BridgeError(f"Failed to read target voltage ({type(exc).__name__}: {exc}); probe may be disconnected.") from exc
        if not isinstance(volts, (int, float)) or not math.isfinite(volts):
            raise BridgeError("Target voltage unavailable: check that J3.6 is connected to probe VTref/TVCC.")
        self.voltage_mv = int(round(volts * 1000))
        if self.voltage_mv < 500:
            raise BridgeError(f"Target voltage is only {self.voltage_mv} mV: J3.6 is not connected to VTref/TVCC or board has no power.")
        if not 3000 <= self.voltage_mv <= 3500:
            raise BridgeError(f"Target reference voltage is {self.voltage_mv} mV, outside validated 3.3 V range.")
        return self.voltage_mv

    def read_voltage(self) -> int | None:
        return self.check_voltage(getattr(self.session, "probe", None))

    def is_halted(self) -> bool:
        try:
            return self.target.get_state() == self.halted_state
        except Exception as exc:
            raise BridgeError(f"Failed to read CPU state ({type(exc).__name__}: {exc}): "
                              "board may have lost power or SWD wires are loose.") from exc

    def read(self, address: int, size: int) -> bytes:
        if address < 0 or size <= 0 or address + size > 0x100000000:
            raise BridgeError("Read address or length out of valid range.")
        try:
            # Use 32-bit word reads when aligned so updating counters are not torn across 4 byte reads.
            if address % 4 == 0 and size % 4 == 0:
                words = self.target.read_memory_block32(address, size // 4)
                data = struct.pack(f"<{len(words)}I", *words)
            else:
                data = bytes(self.target.read_memory_block8(address, size))
        except Exception as exc:
            raise BridgeError(f"Read failed at 0x{address:08X} ({type(exc).__name__}: {exc}). "
                              "Check wiring and reconnect.") from exc
        if len(data) != size:
            raise BridgeError(f"Read failed at 0x{address:08X}: {len(data)}/{size} bytes.")
        return data

    def snapshot(self) -> dict[str, Any]:
        if self.is_halted():
            raise BridgeError("Target CPU is halted; not auto-resumed, attitude display stopped.")
        return bracketed_snapshot(self.read, self.layout, self.voltage_mv)

    @staticmethod
    def close_session(session: Any) -> None:
        try:
            session.close()
        except Exception as exc:
            LOGGER.warning("Error closing debug session: %s: %s", type(exc).__name__, exc)
        # If open failed halfway, session.close() may skip closing the USB handle; close probe directly as fallback.
        probe = getattr(session, "probe", None)
        if probe is not None and getattr(probe, "is_open", False):
            try:
                probe.close()
            except Exception as exc:
                LOGGER.warning("Error closing probe USB handle: %s: %s", type(exc).__name__, exc)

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
        connecting = "Connecting to J-Link and verifying firmware." if backend == "jlink" else "Connecting to probe (pyOCD) and verifying firmware."
        self.frame = empty_frame("demo" if demo else "live", "disconnected", "Starting demo." if demo else connecting)

    def publish(self, frame: dict[str, Any]) -> None:
        frame["timestamp_ms"] = int(time.time() * 1000)
        frame.setdefault("backend", self.backend)  # Tag connecting frames so UI does not briefly show J-Link
        with self.lock:
            self.frame = frame
            self.last_publish = time.monotonic()

    def get_status(self) -> dict[str, Any]:
        with self.lock:
            result = dict(self.frame)
            elapsed_ms = (time.monotonic() - self.last_publish) * 1000
        if result["live"] and elapsed_ms >= HOST_STALE_MS:
            result.update(status="stale", live=False, quaternion_xyzw=None, accel_g=None,
                          gyro_dps=None, hz=0.0, message="Stream timed out; attitude paused.")
        return result

    def start(self) -> None:
        with self.lifecycle_lock:
            if self.thread is not None and self.thread.is_alive():
                raise BridgeError("Only one probe reader thread is allowed per service.")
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
                raise BridgeError("Probe call is still exiting; refusing to start a second connection, retry shortly.")

    def disconnect(self) -> None:
        self.stop()
        self.publish(empty_frame("demo" if self.demo else "live", "disconnected", "Connection released; you may return to Keil debug or restart the service."))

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
            frame = empty_frame("demo", "live", "Demo data: not connected to or reading a real board.")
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
            frame = empty_frame("live", "error", str(exc) + " Verify wiring and ensure Keil has exited debug, then restart this tool.")
            self.publish(frame)
        finally:
            if reader is not None:
                reader.close()
