"""Capture engine for Glance.

Manages global hotkeys, mouse drag-selection detection, non-destructive clipboard
copying, active window geometry resolution, and instant screenshots via MSS.
"""

from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes
import io
import os
import threading
import time
from dataclasses import dataclass
from typing import Optional, Tuple, Callable, Dict, Any, List

import mss
import pyperclip
from PIL import Image, ImageDraw
from pynput import keyboard, mouse

from config import get_settings
from core.process_info import is_glance_foreground

# Configure 64-bit ctypes Win32 API signatures to prevent pointer truncation & silent access violations (0xC0000005)
try:
    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = ctypes.wintypes.HWND
    user32.GetWindowTextLengthW.argtypes = [ctypes.wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [ctypes.wintypes.HWND, ctypes.c_wchar_p, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetWindowRect.argtypes = [ctypes.wintypes.HWND, ctypes.POINTER(ctypes.wintypes.RECT)]
    user32.GetWindowRect.restype = ctypes.wintypes.BOOL
    user32.GetCursorPos.argtypes = [ctypes.POINTER(ctypes.wintypes.POINT)]
    user32.GetCursorPos.restype = ctypes.wintypes.BOOL
    user32.GetClipboardSequenceNumber.argtypes = []
    user32.GetClipboardSequenceNumber.restype = ctypes.c_ulong
except Exception as _ctypes_init_err:
    print(f"[Glance] Note: ctypes Win32 signature initialization: {_ctypes_init_err}")



@dataclass
class CapturePayload:
    selected_text: str
    window_title: str
    screenshot_image: Optional[Image.Image] = None
    screenshot_b64: str = ""
    cursor_x: int = 0
    cursor_y: int = 0
    window_rect: Tuple[int, int, int, int] = (0, 0, 0, 0)  # left, top, right, bottom


class WindowHelper:
    """Windows API helper for foreground window detection, DPI awareness, and positioning."""

    @staticmethod
    def init_dpi_awareness() -> None:
        """Initializes Windows Per-Monitor v2 DPI Awareness."""
        try:
            # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
            ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except Exception:
            try:
                # Fallback for Windows 8.1 / 10 older builds: PROCESS_PER_MONITOR_DPI_AWARE = 2
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:
                try:
                    ctypes.windll.user32.SetProcessDPIAware()
                except Exception:
                    pass

    @staticmethod
    def get_dpi_scale_for_window(hwnd: int) -> float:
        """Returns the DPI scale factor for a given window handle (e.g. 1.0, 1.25, 1.5, 2.0)."""
        try:
            user32 = ctypes.windll.user32
            if hasattr(user32, "GetDpiForWindow"):
                dpi = user32.GetDpiForWindow(hwnd)
                if dpi > 0:
                    return dpi / 96.0
        except Exception:
            pass
        return 1.0

    @staticmethod
    def get_foreground_window_info() -> Tuple[str, Tuple[int, int, int, int]]:
        """Returns (window_title, (left, top, right, bottom)) for active foreground window."""
        try:
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            if not hwnd or hwnd <= 0:
                return "Desktop", (0, 0, 1920, 1080)

            # Get Window Title safely
            length = user32.GetWindowTextLengthW(hwnd)
            title = "Desktop"
            if 0 < length < 2048:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value or "Desktop"

            # Get Window Rect in physical screen coordinates
            rect = ctypes.wintypes.RECT()
            success = user32.GetWindowRect(hwnd, ctypes.byref(rect))
            if success and rect.right > rect.left and rect.bottom > rect.top:
                return title, (rect.left, rect.top, rect.right, rect.bottom)
            return title, (0, 0, 1920, 1080)
        except Exception:
            return "Desktop", (0, 0, 1920, 1080)

    @staticmethod
    def get_cursor_position() -> Tuple[int, int]:
        """Returns current mouse cursor coordinates in screen space."""
        try:
            pt = ctypes.wintypes.POINT()
            ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
            return pt.x, pt.y
        except Exception:
            return 0, 0


class ScreenCapture:
    """High-performance multi-monitor and per-monitor screenshot grabber using MSS."""

    _lock = threading.Lock()

    @staticmethod
    def get_monitor_for_point(x: int, y: int) -> dict:
        """Finds the MSS monitor dictionary containing the given point."""
        try:
            with ScreenCapture._lock:
                with mss.mss() as sct:
                    for m in sct.monitors[1:]:
                        if (
                            m["left"] <= x < m["left"] + m["width"]
                            and m["top"] <= y < m["top"] + m["height"]
                        ):
                            return m
                    return sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
        except Exception:
            return {"top": 0, "left": 0, "width": 1920, "height": 1080}

    @staticmethod
    def capture_region(
        rect: Optional[Tuple[int, int, int, int]] = None,
        cursor_pos: Optional[Tuple[int, int]] = None,
        min_size: int = 100,
    ) -> Tuple[Optional[Image.Image], str]:
        """Captures specified screen rectangle or monitor containing the cursor and returns PIL + Base64."""
        try:
            with ScreenCapture._lock:
                with mss.mss() as sct:
                    if rect and rect[2] > rect[0] and rect[3] > rect[1]:
                        left, top, right, bottom = rect
                        width = max(min_size, right - left)
                        height = max(min_size, bottom - top)
                        # Note: Support negative left/top coordinates across multi-monitor displays
                        monitor = {"top": top, "left": left, "width": width, "height": height}
                    else:
                        if cursor_pos:
                            monitor = ScreenCapture.get_monitor_for_point(cursor_pos[0], cursor_pos[1])
                        else:
                            cx, cy = WindowHelper.get_cursor_position()
                            monitor = ScreenCapture.get_monitor_for_point(cx, cy)

                    sct_img = sct.grab(monitor)
                    img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")

                return img, ScreenCapture.encode_image(img)
        except Exception as e:
            print(f"[Glance] Screenshot capture failed: {e}")
            return None, ""

    @staticmethod
    def encode_image(img: Image.Image) -> str:
        """Encodes a PIL image to high-clarity JPEG Base64 for vision inspection."""
        buffer = io.BytesIO()
        if img.width > 1920:
            scale = 1920 / img.width
            new_size = (1920, int(img.height * scale))
            img_scaled = img.resize(new_size, Image.Resampling.LANCZOS)
            img_scaled.save(buffer, format="JPEG", quality=92)
        else:
            img.save(buffer, format="JPEG", quality=92)
        return base64.b64encode(buffer.getvalue()).decode("utf-8")

    @staticmethod
    def annotate_freehand_region(img: Image.Image, points: List[Tuple[int, int]]) -> Image.Image:
        """Draws a subtle highlight outline along user's freehand stroke without obscuring figure labels."""
        if not points or len(points) < 2:
            return img
        annotated = img.copy().convert("RGBA")
        overlay = Image.new("RGBA", annotated.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        draw.line(points, fill=(99, 102, 241, 150), width=3, joint="curve")
        combined = Image.alpha_composite(annotated, overlay).convert("RGB")
        return combined


class SelectionCapture:
    """Simulates copy and reads selected text without clobbering user clipboard."""

    _keyboard_controller = keyboard.Controller()

    @classmethod
    def get_selected_text(cls, timeout_ms: int = 250) -> str:
        """Simulates Ctrl+C and retrieves highlighted text using clipboard sequence tracking."""
        settings = get_settings()
        original_clip = ""
        try:
            original_clip = pyperclip.paste()
        except Exception:
            pass

        # If clipboard previously had a sentinel string, clean it
        if original_clip and original_clip.startswith("__GLANCE_SENTINEL_"):
            original_clip = ""

        # Track clipboard sequence number
        seq_before = 0
        has_seq = hasattr(ctypes.windll.user32, "GetClipboardSequenceNumber")
        if has_seq:
            try:
                seq_before = ctypes.windll.user32.GetClipboardSequenceNumber()
            except Exception:
                has_seq = False

        # Release modifier keys and send simulated Ctrl+C
        try:
            user32 = ctypes.windll.user32
            VK_CONTROL = 0x11
            VK_C = 0x43
            KEYEVENTF_KEYUP = 0x0002
            
            # Native Win32 copy simulation
            user32.keybd_event(VK_CONTROL, 0, 0, 0)
            time.sleep(0.01)
            user32.keybd_event(VK_C, 0, 0, 0)
            time.sleep(0.01)
            user32.keybd_event(VK_C, 0, KEYEVENTF_KEYUP, 0)
            time.sleep(0.01)
            user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
        except Exception:
            try:
                cls._keyboard_controller.release(keyboard.Key.alt)
                cls._keyboard_controller.release(keyboard.Key.alt_l)
                cls._keyboard_controller.release(keyboard.Key.alt_r)
                cls._keyboard_controller.release(keyboard.Key.shift)
                cls._keyboard_controller.release(keyboard.Key.shift_l)
                cls._keyboard_controller.release(keyboard.Key.shift_r)
                time.sleep(0.02)
                with cls._keyboard_controller.pressed(keyboard.Key.ctrl):
                    cls._keyboard_controller.press("c")
                    cls._keyboard_controller.release("c")
            except Exception as e:
                print(f"[Glance] Error simulating copy keypress: {e}")

        # Poll for clipboard update
        start_time = time.time()
        new_text = ""
        while (time.time() - start_time) < (timeout_ms / 1000.0):
            if has_seq:
                try:
                    seq_now = ctypes.windll.user32.GetClipboardSequenceNumber()
                    if seq_now != seq_before:
                        time.sleep(0.02)
                        curr = pyperclip.paste()
                        if curr and not curr.startswith("__GLANCE_SENTINEL_"):
                            new_text = curr
                            break
                except Exception:
                    pass
            else:
                try:
                    curr = pyperclip.paste()
                    if curr and curr != original_clip and not curr.startswith("__GLANCE_SENTINEL_"):
                        new_text = curr
                        break
                except Exception:
                    pass
            time.sleep(0.015)

        # Restore original clipboard only if a new text selection was actually copied
        if new_text and settings.restore_clipboard and original_clip != new_text:
            def _restore():
                time.sleep(0.4)
                try:
                    if original_clip and not original_clip.startswith("__GLANCE_SENTINEL_"):
                        pyperclip.copy(original_clip)
                except Exception:
                    pass
            threading.Thread(target=_restore, daemon=True).start()

        if new_text.startswith("__GLANCE_SENTINEL_"):
            return ""

        return new_text.strip()


class GlobalCaptureListener:
    """Listens for global hotkey and mouse release events to orchestrate automatic capture."""

    def __init__(
        self,
        on_hotkey_triggered: Callable[[CapturePayload], None],
        on_selection_captured: Callable[[CapturePayload], None],
        on_preselected_hotkey: Optional[Callable[[CapturePayload], None]] = None,
        get_overlay_bounds_fn: Optional[Callable[[], Tuple[int, int, int, int, bool, int]]] = None,
        is_overlay_focused_fn: Optional[Callable[[], bool]] = None,
    ):
        self.on_hotkey_triggered = on_hotkey_triggered
        self.on_selection_captured = on_selection_captured
        self.on_preselected_hotkey = on_preselected_hotkey
        self.get_overlay_bounds_fn = get_overlay_bounds_fn
        self.is_overlay_focused_fn = is_overlay_focused_fn
        self.is_buddy_active = False
        self._hotkey_listener: Optional[keyboard.GlobalHotKeys] = None
        self._mouse_listener: Optional[mouse.Listener] = None
        self._mouse_pressed = False
        self._press_pos = (0, 0)
        self._press_time = 0.0
        
        # Debounce and spam-prevention state
        self._debounce_lock = threading.Lock()
        self._last_captured_text = ""
        self._last_capture_time = 0.0

    def start(self) -> None:
        """Starts global hotkey (when standalone) and mouse listeners."""
        # When running as an Electron sidecar, Electron owns global shortcuts via shortcuts.ts
        if not os.environ.get("GLANCE_PARENT_PID"):
            settings = get_settings()
            hotkey_str = settings.hotkey or "<alt>+g"

            try:
                self._hotkey_listener = keyboard.GlobalHotKeys({
                    hotkey_str: self._on_hotkey
                })
                self._hotkey_listener.start()
            except Exception as e:
                print(f"[Glance] Failed to bind hotkey '{hotkey_str}': {e}. Trying fallback '<alt>+g'")
                try:
                    self._hotkey_listener = keyboard.GlobalHotKeys({"<alt>+g": self._on_hotkey})
                    self._hotkey_listener.start()
                except Exception as e2:
                    print(f"[Glance] Fallback hotkey failed: {e2}")

        try:
            self._mouse_listener = mouse.Listener(
                on_click=self._on_mouse_click
            )
            self._mouse_listener.start()
        except Exception as me:
            print(f"[Glance] Failed to start mouse listener: {me}")

    def stop(self) -> None:
        """Stops background listeners."""
        if self._hotkey_listener:
            try:
                self._hotkey_listener.stop()
            except Exception:
                pass
        if self._mouse_listener:
            try:
                self._mouse_listener.stop()
            except Exception:
                pass

    def set_buddy_active(self, active: bool) -> None:
        """Sets whether the cursor companion is actively listening for mouse text selections."""
        self.is_buddy_active = active

    def _on_hotkey(self) -> None:
        """Low-level keyboard hook callback: returns immediately to avoid hook timeout."""
        threading.Thread(target=self._hotkey_worker, daemon=True).start()

    def _hotkey_worker(self) -> None:
        """Executes in background thread when Alt+G is pressed."""
        try:
            # Check if overlay is already open using thread-safe cached bounds
            if self.get_overlay_bounds_fn:
                try:
                    _, _, _, _, is_visible, _ = self.get_overlay_bounds_fn()
                    if is_visible:
                        return
                except Exception:
                    pass

            time.sleep(0.06)
            selected = SelectionCapture.get_selected_text(timeout_ms=200)
            cx, cy = WindowHelper.get_cursor_position()
            title, rect = WindowHelper.get_foreground_window_info()
            pil_img, b64_img = ScreenCapture.capture_region(rect)

            payload = CapturePayload(
                selected_text=selected,
                window_title=title,
                screenshot_image=pil_img,
                screenshot_b64=b64_img,
                cursor_x=cx,
                cursor_y=cy,
                window_rect=rect,
            )

            # Keep listener active so user can subsequently highlight text on screen
            self.set_buddy_active(True)

            if selected:
                if self.on_preselected_hotkey:
                    self.on_preselected_hotkey(payload)
                elif self.on_hotkey_triggered:
                    self.on_hotkey_triggered(payload)
            else:
                if self.on_hotkey_triggered:
                    self.on_hotkey_triggered(payload)
        except Exception as e:
            print(f"[Glance] Hotkey worker error: {e}")

    def _on_mouse_click(self, x: int, y: int, button: mouse.Button, pressed: bool) -> None:
        """Low-level mouse hook procedure: MUST return immediately (<= 0.05ms) with zero blocking calls."""
        try:
            if button != mouse.Button.left:
                return

            if pressed:
                self._mouse_pressed = True
                self._press_pos = (x, y)
                self._press_time = time.time()
            else:
                if self._mouse_pressed:
                    self._mouse_pressed = False
                    dist_sq = (x - self._press_pos[0]) ** 2 + (y - self._press_pos[1]) ** 2
                    press_pos = self._press_pos
                    press_time = self._press_time

                    # Only check if active and dragged > 8px or held > 0.15s
                    if self.is_buddy_active and (dist_sq > 64 or (time.time() - press_time) > 0.15):
                        # Offload all checks to background thread immediately so Windows hook never blocks!
                        threading.Thread(
                            target=self._check_and_trigger_auto_capture,
                            args=(x, y, press_pos),
                            daemon=True
                        ).start()
        except Exception:
            pass

    def _check_and_trigger_auto_capture(self, cx: int, cy: int, press_pos: Tuple[int, int]) -> None:
        """Checks if text was selected, debounces rapid selections, and triggers explanation in background."""
        try:
            if not self.is_buddy_active:
                return

            # 1. Never auto-capture when Glance itself is the active/focused window
            if (self.is_overlay_focused_fn and self.is_overlay_focused_fn()) or is_glance_foreground():
                return

            # 2. Require visible overlay and ignore click/drag inside Glance physical bounds
            if self.get_overlay_bounds_fn:
                try:
                    ox, oy, ow, oh, is_visible, _hwnd = self.get_overlay_bounds_fn()
                    if not is_visible:
                        return
                    pad = 12
                    if (ox - pad <= cx <= ox + ow + pad and oy - pad <= cy <= oy + oh + pad) or \
                       (ox - pad <= press_pos[0] <= ox + ow + pad and oy - pad <= press_pos[1] <= oy + oh + pad):
                        return
                except Exception:
                    pass

            time.sleep(0.08)  # Wait for OS selection to settle
            if (self.is_overlay_focused_fn and self.is_overlay_focused_fn()) or is_glance_foreground():
                return

            selected = SelectionCapture.get_selected_text(timeout_ms=350)
            
            # Only trigger if user actually highlighted non-empty text (at least 2 chars)
            if not selected or len(selected.strip()) < 2:
                return

            clean_text = selected.strip()
            now = time.time()
            with self._debounce_lock:
                # Prevent accidental rapid spam:
                # 1. Ignore if identical to last captured text within 1.5 seconds
                if clean_text == self._last_captured_text and (now - self._last_capture_time) < 1.5:
                    return
                # 2. Debounce window: at least 0.45s between successive API captures
                if (now - self._last_capture_time) < 0.45:
                    return
                self._last_captured_text = clean_text
                self._last_capture_time = now

            title, rect = WindowHelper.get_foreground_window_info()
            pil_img, b64_img = ScreenCapture.capture_region(rect)

            payload = CapturePayload(
                selected_text=clean_text,
                window_title=title,
                screenshot_image=pil_img,
                screenshot_b64=b64_img,
                cursor_x=cx,
                cursor_y=cy,
                window_rect=rect,
            )
            if self.on_selection_captured:
                self.on_selection_captured(payload)
        except Exception as e:
            print(f"[Glance] Auto-capture worker error: {e}")

    def manual_capture(self, preselected_text: str = "") -> CapturePayload:
        """Synchronously captures active window state and text."""
        cx, cy = WindowHelper.get_cursor_position()
        selected = preselected_text or SelectionCapture.get_selected_text()
        title, rect = WindowHelper.get_foreground_window_info()
        pil_img, b64_img = ScreenCapture.capture_region(rect)
        return CapturePayload(
            selected_text=selected,
            window_title=title,
            screenshot_image=pil_img,
            screenshot_b64=b64_img,
            cursor_x=cx,
            cursor_y=cy,
            window_rect=rect,
        )
