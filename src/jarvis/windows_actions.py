"""Real Windows desktop automation actions with full Office/browser path discovery."""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Any

import psutil

# Windows virtual-key codes
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_PLAY_PAUSE = 0xB3
VK_CONTROL = 0x11
VK_MENU = 0x12  # Alt
VK_SHIFT = 0x10
VK_LWIN = 0x5B
VK_TAB = 0x09
VK_RETURN = 0x0D
VK_T = 0x54
VK_W = 0x57
VK_D = 0x44
VK_F4 = 0x73
VK_PRIOR = 0x21  # Page Up
VK_NEXT = 0x22   # Page Down
KEYEVENTF_KEYUP = 0x0002

FOLDER_PATHS: dict[str, Path] = {
    "downloads": Path.home() / "Downloads",
    "documents": Path.home() / "Documents",
    "desktop": Path.home() / "Desktop",
    "pictures": Path.home() / "Pictures",
    "photos": Path.home() / "Pictures",
    "videos": Path.home() / "Videos",
    "music": Path.home() / "Music",
    "home": Path.home(),
    "c drive": Path("C:\\"),
    "portfolio": Path.home() / ".gemini" / "antigravity" / "scratch" / "ai-portfolio-2027",
    "jarvis": Path.home() / ".gemini" / "antigravity" / "scratch" / "jarvis-bilingual-voice",
}

APP_EXECUTABLES: dict[str, list[str]] = {
    "antigravity": [
        r"C:\Users\saika\AppData\Local\Programs\antigravity\Antigravity.exe",
        str(Path.home() / r"AppData\Local\Programs\antigravity\Antigravity.exe"),
    ],
    "chrome": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ],
    "edge": [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ],
    "word": [
        r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
        r"C:\Program Files (x86)\Microsoft Office\root\Office16\WINWORD.EXE",
    ],
    "excel": [
        r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE",
        r"C:\Program Files (x86)\Microsoft Office\root\Office16\EXCEL.EXE",
    ],
    "powerpoint": [
        r"C:\Program Files\Microsoft Office\root\Office16\POWERPNT.EXE",
        r"C:\Program Files (x86)\Microsoft Office\root\Office16\POWERPNT.EXE",
    ],
    "outlook": [
        r"C:\Program Files\Microsoft Office\root\Office16\OUTLOOK.EXE",
        r"C:\Program Files (x86)\Microsoft Office\root\Office16\OUTLOOK.EXE",
    ],
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "explorer": ["explorer.exe"],
    "files": ["explorer.exe"],
    "task manager": ["taskmgr.exe"],
}

APP_FALLBACK_CMDS: dict[str, list[str]] = {
    "antigravity": ["cmd", "/c", "start", "", "antigravity"],
    "chrome": ["cmd", "/c", "start", "", "chrome"],
    "edge": ["cmd", "/c", "start", "", "msedge"],
    "word": ["cmd", "/c", "start", "", "winword"],
    "excel": ["cmd", "/c", "start", "", "excel"],
    "powerpoint": ["cmd", "/c", "start", "", "powerpnt"],
    "outlook": ["cmd", "/c", "start", "", "outlook"],
    "settings": ["cmd", "/c", "start", "", "ms-settings:"],
    "terminal": ["cmd", "/c", "start", "", "wt"],
    "cmd": ["cmd", "/c", "start", "", "cmd"],
    "vscode": ["cmd", "/c", "start", "", "code"],
    "code": ["cmd", "/c", "start", "", "code"],
    "spotify": ["cmd", "/c", "start", "", "spotify:"],
    "teams": ["cmd", "/c", "start", "", "msteams:"],
    "whatsapp": ["cmd", "/c", "start", "", "whatsapp:"],
}

PROCESS_NAMES: dict[str, list[str]] = {
    "chrome": ["chrome.exe"],
    "edge": ["msedge.exe"],
    "word": ["WINWORD.EXE"],
    "excel": ["EXCEL.EXE"],
    "powerpoint": ["POWERPNT.EXE"],
    "outlook": ["OUTLOOK.EXE"],
    "notepad": ["notepad.exe"],
    "calculator": ["CalculatorApp.exe", "calc.exe"],
    "vscode": ["Code.exe"],
    "spotify": ["Spotify.exe"],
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
    "netflix": "https://www.netflix.com",
    "instagram": "https://www.instagram.com",
}


class WindowsController:
    """Executes real desktop actions on Windows (supports dry_run=True for automated tests)."""

    def __init__(self, *, dry_run: bool = False, captures_dir: str | Path = "captures") -> None:
        self.dry_run = dry_run
        self.captures_dir = Path(captures_dir)

    def _find_exe(self, app_key: str) -> str | None:
        for candidate in APP_EXECUTABLES.get(app_key, []):
            if Path(candidate).exists():
                return candidate
            found = shutil.which(candidate)
            if found:
                return found
        return None

    def get_system_vitals(self) -> dict[str, Any]:
        cpu = psutil.cpu_percent(interval=None)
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

    def open_folder(self, folder_key: str) -> tuple[bool, str]:
        key = folder_key.strip().lower()
        target = FOLDER_PATHS.get(key)
        if not target or not target.exists():
            return False, f"Folder not found: {folder_key}"
        if self.dry_run or sys.platform != "win32":
            return True, f"[dry-run] Would open folder {target}"
        try:
            os.startfile(str(target))
            return True, f"Opened {key} folder"
        except Exception as exc:
            return False, f"Failed to open {key}: {exc}"

    def open_app(self, app_key: str) -> tuple[bool, str]:
        key = app_key.strip().lower()
        if self.dry_run or sys.platform != "win32":
            return True, f"[dry-run] Would launch {key}"

        exe = self._find_exe(key)
        if exe:
            try:
                os.startfile(exe)
                return True, f"Opened {key}"
            except Exception:
                try:
                    subprocess.Popen([exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return True, f"Opened {key}"
                except Exception as exc:
                    return False, f"Failed to launch {key}: {exc}"

        fallback = APP_FALLBACK_CMDS.get(key)
        if fallback:
            try:
                subprocess.Popen(fallback, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True, f"Opened {key}"
            except Exception as exc:
                return False, f"Failed to open {key}: {exc}"

        return False, f"Unknown app: {app_key}"

    def close_app(self, app_key: str) -> tuple[bool, str]:
        key = app_key.strip().lower()
        if self.dry_run or sys.platform != "win32":
            return True, f"[dry-run] Would close {key}"
        procs = PROCESS_NAMES.get(key)
        if not procs:
            return False, f"Cannot close unknown app: {app_key}"
        closed_any = False
        for pname in procs:
            r = subprocess.run(["taskkill", "/IM", pname, "/F"], capture_output=True, text=True, check=False)
            if r.returncode == 0:
                closed_any = True
        return (closed_any, f"Closed {key}" if closed_any else f"{key} is not running")

    def open_url(self, url: str, preferred_browser: str | None = None) -> tuple[bool, str]:
        if self.dry_run:
            return True, f"[dry-run] Would open {url}"
        if sys.platform == "win32":
            for bkey in ([preferred_browser] if preferred_browser else ["chrome", "edge"]):
                exe = self._find_exe(bkey) if bkey else None
                if exe:
                    try:
                        subprocess.Popen([exe, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        return True, f"Opened {url} in {bkey}"
                    except Exception:
                        pass
        try:
            webbrowser.open(url)
            return True, f"Opened {url}"
        except Exception as exc:
            return False, f"Failed to open URL: {exc}"

    def open_site(self, site_key: str, preferred_browser: str | None = None) -> tuple[bool, str]:
        url = SITE_URLS.get(site_key.strip().lower())
        if not url:
            return False, f"Unknown site: {site_key}"
        return self.open_url(url, preferred_browser=preferred_browser)

    def search_youtube(self, query: str, preferred_browser: str | None = None) -> tuple[bool, str]:
        q = urllib.parse.quote_plus(query.strip())
        return self.open_url(f"https://www.youtube.com/results?search_query={q}", preferred_browser=preferred_browser)

    def search_google(self, query: str, preferred_browser: str | None = None) -> tuple[bool, str]:
        q = urllib.parse.quote_plus(query.strip())
        return self.open_url(f"https://www.google.com/search?q={q}", preferred_browser=preferred_browser)

    def _tap_key(self, vk_code: int, times: int = 1) -> bool:
        if self.dry_run or sys.platform != "win32":
            return True
        user32 = ctypes.windll.user32
        for _ in range(max(1, times)):
            user32.keybd_event(vk_code, 0, 0, 0)
            time.sleep(0.02)
            user32.keybd_event(vk_code, 0, KEYEVENTF_KEYUP, 0)
        return True

    def _hotkey(self, *vk_codes: int) -> bool:
        if self.dry_run or sys.platform != "win32":
            return True
        user32 = ctypes.windll.user32
        for vk in vk_codes:
            user32.keybd_event(vk, 0, 0, 0)
            time.sleep(0.02)
        for vk in reversed(vk_codes):
            user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
            time.sleep(0.02)
        return True

    def type_text(self, text: str) -> bool:
        if self.dry_run or sys.platform != "win32":
            return True
        escaped = text.replace("'", "''").replace("{", "{{}").replace("}", "{}}")
        ps = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            f"[System.Windows.Forms.SendKeys]::SendWait('{escaped}');"
        )
        subprocess.Popen(["powershell", "-NoProfile", "-Command", ps], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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

    def new_tab(self) -> bool:
        return self._hotkey(VK_CONTROL, VK_T)

    def close_tab(self) -> bool:
        return self._hotkey(VK_CONTROL, VK_W)

    def switch_window(self) -> bool:
        return self._hotkey(VK_MENU, VK_TAB)

    def show_desktop(self) -> bool:
        return self._hotkey(VK_LWIN, VK_D)

    def press_start(self) -> bool:
        return self._tap_key(VK_LWIN, times=1)

    def scroll_down(self) -> bool:
        return self._tap_key(VK_NEXT, times=1)

    def scroll_up(self) -> bool:
        return self._tap_key(VK_PRIOR, times=1)

    def press_enter(self) -> bool:
        return self._tap_key(VK_RETURN, times=1)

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
        """Reliable synchronous Windows SAPI Male voice fallback (100% offline)."""
        if self.dry_run or sys.platform != "win32":
            return
        safe_txt = text.replace("'", " ").replace("\n", " ")
        ps = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "try { $s.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::Male); } catch {} "
            f"$s.Speak('{safe_txt}');"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)

    def copy(self) -> bool:
        return self._hotkey(VK_CONTROL, 0x43)

    def paste(self) -> bool:
        return self._hotkey(VK_CONTROL, 0x56)

    def save(self) -> bool:
        return self._hotkey(VK_CONTROL, 0x53)

    def open_and_type(self, app_key: str, text: str, delay_s: float = 2.0) -> tuple[bool, str]:
        ok, msg = self.open_app(app_key)
        if not ok:
            return False, msg
        if not self.dry_run and sys.platform == "win32":
            time.sleep(delay_s)
        self.type_text(text)
        return True, f"Opened {app_key} and typed text"
