import os
import ctypes
from ctypes import wintypes
from typing import Dict, Any

try:
    import win32process
    import win32api
    import win32con
    _HAS_WIN32 = True
except ImportError:
    _HAS_WIN32 = False

PROTECTED_EXECUTABLES = {
    "1password.exe", "bitwarden.exe", "keepass.exe", 
    "keepassxc.exe", "lastpass.exe", "credentialuibroker.exe"
}

TERMINAL_EXECUTABLES = {
    "wt.exe", "powershell.exe", "pwsh.exe", 
    "cmd.exe", "conhost.exe", "windows-terminal.exe"
}

def get_foreground_process_info() -> Dict[str, Any]:
    """Retrieves process name, window title, and HWND for the active foreground window."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return {"exe": "", "title": "", "hwnd": 0, "pid": 0}

        length = user32.GetWindowTextLengthW(hwnd)
        buff = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buff, length + 1)
        title = buff.value or ""

        pid_val = 0
        exe_name = ""
        if _HAS_WIN32:
            try:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                pid_val = int(pid)
                handle = win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
                exe_path = win32process.GetModuleFileNameEx(handle, 0)
                win32api.CloseHandle(handle)
                exe_name = os.path.basename(exe_path).lower()
            except Exception:
                pass
        if not pid_val:
            try:
                c_pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(c_pid))
                pid_val = int(c_pid.value)
            except Exception:
                pass

        return {"exe": exe_name, "title": title, "hwnd": int(hwnd), "pid": pid_val}
    except Exception:
        return {"exe": "", "title": "", "hwnd": 0, "pid": 0}


def is_glance_foreground() -> bool:
    """Returns True if the currently focused OS window belongs to Glance itself."""
    info = get_foreground_process_info()
    fg_pid = info.get("pid") or 0
    parent_pid_str = os.environ.get("GLANCE_PARENT_PID", "")
    if parent_pid_str:
        try:
            if fg_pid and fg_pid == int(parent_pid_str):
                return True
        except ValueError:
            pass
    if fg_pid and fg_pid == os.getpid():
        return True
    title = (info.get("title") or "").strip()
    exe = (info.get("exe") or "").lower()
    if title == "Glance" and exe in ("glance.exe", "electron.exe", ""):
        return True
    return False

def is_capture_permitted(exe_name: str) -> bool:
    """Checks whether text/screen capture is permitted for the given executable name."""
    if not exe_name:
        return True
    return exe_name.lower() not in PROTECTED_EXECUTABLES
