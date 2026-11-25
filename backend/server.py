import os
import sys
import time
import ctypes
import threading
import socket
import json
from pathlib import Path

# Ensure backend directory is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import uvicorn
from api import app, set_bound_port

def monitor_parent_process(parent_pid: int):
    """Terminates the sidecar process if the parent Electron process collapses."""
    try:
        SYNCHRONIZE = 0x00100000
        kernel32 = ctypes.windll.kernel32
        process_handle = kernel32.OpenProcess(SYNCHRONIZE, False, parent_pid)
        
        if not process_handle:
            os._exit(1)

        kernel32.WaitForSingleObject(process_handle, 0xFFFFFFFF)
        # Parent handle signaled (process exited)
        kernel32.CloseHandle(process_handle)
    except Exception:
        pass
    finally:
        os._exit(0)

def find_ephemeral_port() -> int:
    env_port = os.environ.get("GLANCE_PORT")
    if env_port and env_port != "0":
        try:
            return int(env_port)
        except ValueError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]

if __name__ == '__main__':
    parent_pid_str = os.environ.get('GLANCE_PARENT_PID')
    if parent_pid_str:
        try:
            t = threading.Thread(target=monitor_parent_process, args=(int(parent_pid_str),), daemon=True)
            t.start()
        except Exception as e:
            print(f"[Glance Sidecar] Failed to start parent watchdog: {e}", file=sys.stderr)

    port = find_ephemeral_port()
    set_bound_port(port)

    uvicorn.run(app, host='127.0.0.1', port=port, log_level='warning')
