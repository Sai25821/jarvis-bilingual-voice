"""Real Windows desktop automation actions with zero third-party GUI dependencies."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Any

import psutil

# Windows virtual-key codes for media & volume control
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_PLAY_PAUSE = 0xB3
KEYEVENTF_KEYUP = 0x0002

APP_COMMANDS: dict[str, list[str]] = {
    "chrome": ["cmd", "/c", "start", "", "chrome"],
    "edge": ["cmd", "/c", "start", "", "msedge"],
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "explorer": ["explorer.exe"],
    "files": ["explorer.exe"],
    "settings": ["cmd", "/c", "start", "", "ms-settings:"],
    "terminal": ["cmd", "/c", "start", "", "wt"],
    "cmd": ["cmd", "/c", "start", "", "cmd"],
    "vscode": ["cmd", "/c", "start", "", "code"],
    "code": ["cmd", "/c", "start", "", "code"],
    "task manager": ["taskmgr.exe"],
    "spotify": ["cmd", "/c", "start", "", "spotify:"],
    "word": ["cmd", "/c", "start", "", "winword"],
    "excel": ["cmd", "/c", "start", "", "excel"],
}

SITE_URLS: dict[str, str] = {
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "github": "https://github.com/Sai25821",
    "linkedin": "https://www.linkedin.com",
    "gmail": "https://mail.google.com",
    "drive": "https://drive.google.com",
    "portfolio": "https://sai25821.github.io/portfolio/",
    "chatgpt": "https://chatgpt.com",
    "maps": "https://maps.google.com",
    "whatsapp": "https://web.whatsapp.com",
}


class WindowsController:
    """Executes safe desktop actions on Windows (supports dry_run=True for automated tests)."""

    def __init__(self, *, dry_run: bool = False, captures_dir: str | Path = "captures") -> None:
        self.dry_run = dry_run
        self.captures_dir = Path(captures_dir)

    def get_system_vitals(self) -> dict[str, Any]:
        cpu = psutil.cpu_percent(interval=0.1)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("C:\\" if sys.platform == "win32" else "/")
        batt = psutil.sensors_battery()
        return {
            "cpu_pct": round(float(cpu), 1),
            "ram_pct": round(float(mem.percent), 1),
            "ram_used_gb": round(mem.used / (1024**3), 1),
            "ram_total_gb": round(mem.total / (1024**3), 1),
            "disk_pct": round(float(disk.percent), 1),
            "battery_pct": round(float(batt.percent), 0) if batt else None,
            "charging": bool(batt.power_plugged) if batt else None,
        }

    def open_app(self, app_key: str) -> tuple[bool, str]:
        key = app_key.strip().lower()
        cmd = APP_COMMANDS.get(key)
        if not cmd:
            return False, f"Unknown app: {app_key}"
        if self.dry_run or sys.platform != "win32":
            return True, f"[dry-run] Would launch {key}"
        try:
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True, f"Opened {key}"
        except Exception as exc:
            return False, f"Failed to open {key}: {exc}"

    def open_url(self, url: str) -> tuple[bool, str]:
        if self.dry_run:
            return True, f"[dry-run] Would open {url}"
        try:
            webbrowser.open(url)
            return True, f"Opened {url}"
        except Exception as exc:
            return False, f"Failed to open URL: {exc}"

    def open_site(self, site_key: str) -> tuple[bool, str]:
        url = SITE_URLS.get(site_key.strip().lower())
        if not url:
            return False, f"Unknown site: {site_key}"
        return self.open_url(url)

    def search_youtube(self, query: str) -> tuple[bool, str]:
        q = urllib.parse.quote_plus(query.strip())
        return self.open_url(f"https://www.youtube.com/results?search_query={q}")

    def search_google(self, query: str) -> tuple[bool, str]:
        q = urllib.parse.quote_plus(query.strip())
        return self.open_url(f"https://www.google.com/search?q={q}")

    def _tap_key(self, vk_code: int, times: int = 1) -> bool:
        if self.dry_run or sys.platform != "win32":
            return True
        user32 = ctypes.windll.user32
        for _ in range(max(1, times)):
            user32.keybd_event(vk_code, 0, 0, 0)
            time.sleep(0.02)
            user32.keybd_event(vk_code, 0, KEYEVENTF_KEYUP, 0)
        return True

    def volume_up(self, steps: int = 5) -> bool:
        return self._tap_key(VK_VOLUME_UP, times=steps)

    def volume_down(self, steps: int = 5) -> bool:
        return self._tap_key(VK_VOLUME_DOWN, times=steps)

    def volume_mute(self) -> bool:
        return self._tap_key(VK_VOLUME_MUTE, times=1)

    def media_play_pause(self) -> bool:
        return self._tap_key(VK_MEDIA_PLAY_PAUSE, times=1)

    def media_next(self) -> bool:
        return self._tap_key(VK_MEDIA_NEXT_TRACK, times=1)

    def take_screenshot(self) -> tuple[bool, str]:
        self.captures_dir.mkdir(parents=True, exist_ok=True)
        out = self.captures_dir / f"jarvis_{int(time.time())}.png"
        if self.dry_run or sys.platform != "win32":
            return True, str(out)
        ps = (
            "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
            "$b = [System.Windows.Forms.SystemInformation]::VirtualScreen; "
            "$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height; "
            "$g = [System.Drawing.Graphics]::FromImage($bmp); "
            "$g.CopyFromScreen($b.Left, $b.Top, 0, 0, $bmp.Size); "
            f"$bmp.Save('{str(out).replace(chr(39), chr(39)*2)}', [System.Drawing.Imaging.ImageFormat]::Png); "
            "$g.Dispose(); $bmp.Dispose();"
        )
        proc = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=10, check=False)
        return (proc.returncode == 0), (str(out) if proc.returncode == 0 else proc.stderr.strip())

    def lock_screen(self) -> bool:
        if self.dry_run or sys.platform != "win32":
            return True
        return bool(ctypes.windll.user32.LockWorkStation())

    def system_sleep(self) -> bool:
        if self.dry_run or sys.platform != "win32":
            return True
        subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
        return True

    def system_shutdown(self) -> bool:
        if self.dry_run or sys.platform != "win32":
            return True
        subprocess.Popen(["shutdown", "/s", "/t", "10"])
        return True

    def system_restart(self) -> bool:
        if self.dry_run or sys.platform != "win32":
            return True
        subprocess.Popen(["shutdown", "/r", "/t", "10"])
        return True

    def speak_local_sapi(self, text: str) -> None:
        """Zero-install Windows SAPI spoken output fallback."""
        if self.dry_run or sys.platform != "win32":
            return
        safe_txt = text.replace("'", " ")
        ps = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$s.Speak('{safe_txt}');"
        )
        subprocess.Popen(["powershell", "-NoProfile", "-Command", ps], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
