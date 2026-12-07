#!/usr/bin/env python3
"""
Hardware & Battery Power Manager (cross-platform).
Reads battery / AC state on Windows (GetSystemPowerStatus), macOS (pmset)
and Linux (/sys/class/power_supply), then applies power-aware throttling so
heavy browser automation does not drain the battery.
"""
import os
import re
import subprocess
import sys
from typing import Any, Dict

_CACHED_POWER_STATUS: Dict[str, Any] = {}
_LAST_POWER_CHECK: float = 0.0

# Smart throttling thresholds (same on every platform)
_THROTTLE_AT_OR_BELOW = 45
_LOW_BATTERY_AT_OR_BELOW = 25


def _apply_thresholds(status: Dict[str, Any]) -> None:
    if status["is_on_battery"] and status["battery_percent"] <= _THROTTLE_AT_OR_BELOW:
        status["should_throttle"] = True
    if status["is_on_battery"] and status["battery_percent"] <= _LOW_BATTERY_AT_OR_BELOW:
        status["is_low_battery"] = True


def _read_windows(status: Dict[str, Any]) -> None:
    """Reads power state through the Win32 GetSystemPowerStatus API."""
    import ctypes

    class SYSTEM_POWER_STATUS(ctypes.Structure):
        _fields_ = [
            ("ACLineStatus", ctypes.c_ubyte),
            ("BatteryFlag", ctypes.c_ubyte),
            ("BatteryLifePercent", ctypes.c_ubyte),
            ("SystemStatusFlag", ctypes.c_ubyte),
            ("BatteryLifeTime", ctypes.c_ulong),
            ("BatteryFullLifeTime", ctypes.c_ulong),
        ]

    sps = SYSTEM_POWER_STATUS()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(sps)):
        raise OSError("GetSystemPowerStatus failed")

    no_battery = bool(sps.BatteryFlag & 128) or sps.BatteryLifePercent == 255
    on_ac = sps.ACLineStatus == 1

    status["power_source"] = "AC Power" if (on_ac or no_battery) else "Battery Power"
    status["is_on_battery"] = not on_ac and not no_battery
    if not no_battery:
        status["battery_percent"] = int(sps.BatteryLifePercent)
    status["is_charging"] = bool(sps.BatteryFlag & 8)  # 8 = charging
    if sps.BatteryLifeTime not in (0, 0xFFFFFFFF) and not on_ac:
        hours, rem = divmod(int(sps.BatteryLifeTime), 3600)
        status["time_remaining"] = f"{hours}:{rem // 60:02d}"


def _read_macos(status: Dict[str, Any]) -> None:
    """Reads power state from macOS pmset."""
    out = subprocess.check_output(["pmset", "-g", "batt"], text=True, timeout=2.0)
    if "Battery Power" in out:
        status["power_source"] = "Battery Power"
        status["is_on_battery"] = True
    else:
        status["power_source"] = "AC Power"
        status["is_on_battery"] = False

    pct_match = re.search(r"(\d+)%", out)
    if pct_match:
        status["battery_percent"] = int(pct_match.group(1))

    status["is_charging"] = "charging" in out.lower() and "discharging" not in out.lower()

    time_match = re.search(r"(\d+:\d+)\s+remaining", out)
    if time_match:
        status["time_remaining"] = time_match.group(1)


def _read_linux(status: Dict[str, Any]) -> None:
    """Reads power state from /sys/class/power_supply."""
    base = "/sys/class/power_supply"
    if not os.path.isdir(base):
        raise OSError("No /sys/class/power_supply on this system")

    for entry in os.listdir(base):
        path = os.path.join(base, entry)
        try:
            with open(os.path.join(path, "type"), "r") as f:
                kind = f.read().strip()
        except OSError:
            continue

        if kind == "Mains":
            with open(os.path.join(path, "online"), "r") as f:
                on_ac = f.read().strip() == "1"
            status["is_on_battery"] = not on_ac
            status["power_source"] = "AC Power" if on_ac else "Battery Power"
        elif kind == "Battery":
            try:
                with open(os.path.join(path, "capacity"), "r") as f:
                    status["battery_percent"] = int(f.read().strip())
            except (OSError, ValueError):
                pass
            try:
                with open(os.path.join(path, "status"), "r") as f:
                    status["is_charging"] = f.read().strip().lower() == "charging"
            except OSError:
                pass


def get_power_status(cache_ttl_seconds: float = 10.0) -> Dict[str, Any]:
    """
    Returns battery and power status:
    - power_source: 'Battery Power' or 'AC Power'
    - battery_percent: int (0-100)
    - is_charging: bool
    - is_on_battery: bool
    - is_low_battery: bool (<25% on battery)
    - should_throttle: bool (True if on battery and <=45%)
    """
    import time
    global _CACHED_POWER_STATUS, _LAST_POWER_CHECK
    now = time.time()
    if _CACHED_POWER_STATUS and (now - _LAST_POWER_CHECK < cache_ttl_seconds):
        return _CACHED_POWER_STATUS

    status: Dict[str, Any] = {
        "power_source": "AC Power",
        "battery_percent": 100,
        "is_charging": False,
        "is_on_battery": False,
        "is_low_battery": False,
        "should_throttle": False,
        "time_remaining": "N/A",
    }

    try:
        if sys.platform == "win32":
            _read_windows(status)
        elif sys.platform == "darwin":
            _read_macos(status)
        else:
            _read_linux(status)
    except Exception as e:
        # Fall back to "unknown but safe" rather than blocking automation
        status["error"] = str(e)

    _apply_thresholds(status)

    _CACHED_POWER_STATUS = status
    _LAST_POWER_CHECK = now
    return status


def check_throttle_override(task_name: str = "batch_apply") -> tuple[bool, str]:
    """
    Returns (should_proceed, reason_message) based on current battery status.
    Light tasks (inbox, diagnostics) are always permitted. Heavy tasks (batch browser apply)
    are throttled if on low battery.
    """
    p = get_power_status()
    if not p["is_on_battery"]:
        return True, "Running on AC Power (Full Performance)"

    if p["is_low_battery"]:
        return False, f"🛑 PAUSED: Device is at {p['battery_percent']}% on Battery Power. Plug in charger to continue heavy automation."

    if p["should_throttle"]:
        return True, f"⚠️ ECO-MODE: Battery at {p['battery_percent']}%. Throttling concurrency and browser intensity to preserve battery."

    return True, f"Battery at {p['battery_percent']}% (Adequate charge)."


if __name__ == "__main__":
    import json
    print(json.dumps(get_power_status(), indent=2))
