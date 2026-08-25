"""Capture engine for Glance.

Manages global hotkeys, mouse drag-selection detection, non-destructive clipboard
copying, active window geometry resolution, and instant screenshots via MSS.
"""

from __future__ import annotations

import base64
import ctypes
import io
import threading
import time
from dataclasses import dataclass
from typing import Optional, Tuple, Callable, Dict, Any

import mss
import pyperclip
from PIL import Image
from pynput import keyboard, mouse

from glance.config import get_settings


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
    """Windows API helper for foreground window detection and positioning."""

    @staticmethod
    def get_foreground_window_info() -> Tuple[str, Tuple[int, int, int, int]]:
        """Returns (window_title, (left, top, right, bottom)) for active foreground window."""
        try:
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return "Desktop", (0, 0, 1920, 1080)

            # Get Window Title
            length = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value or "Desktop"

            # Get Window Rect
            rect = ctypes.wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            return title, (rect.left, rect.top, rect.right, rect.bottom)
        except Exception:
            return "Desktop", (0, 0, 1920, 1080)

    @staticmethod
    def get_cursor_position() -> Tuple[int, int]:
        """Returns current mouse cursor coordinates."""
        try:
            pt = ctypes.wintypes.POINT()
            ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
            return pt.x, pt.y
        except Exception:
            return 0, 0


class ScreenCapture:
    """High-performance screenshot grabber using MSS."""

    @staticmethod
    def capture_region(rect: Optional[Tuple[int, int, int, int]] = None) -> Tuple[Optional[Image.Image], str]:
        """Captures specified screen rectangle or entire primary monitor and returns PIL + Base64."""
        try:
            with mss.mss() as sct:
                if rect and rect[2] > rect[0] and rect[3] > rect[1]:
                    left, top, right, bottom = rect
                    width = max(100, right - left)
                    height = max(100, bottom - top)
                    monitor = {"top": max(0, top), "left": max(0, left), "width": width, "height": height}
                else:
                    monitor = sct.monitors[1]  # Primary monitor

                sct_img = sct.grab(monitor)
                img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")

                # Optimize and encode to JPEG Base64
                buffer = io.BytesIO()
                if img.width > 1920:
                    scale = 1920 / img.width
                    new_size = (1920, int(img.height * scale))
                    img_scaled = img.resize(new_size, Image.Resampling.LANCZOS)
                    img_scaled.save(buffer, format="JPEG", quality=85)
                else:
                    img.save(buffer, format="JPEG", quality=85)

                b64_str = base64.b64encode(buffer.getvalue()).decode("utf-8")
                return img, b64_str
        except Exception as e:
            print(f"[Glance] Screenshot capture failed: {e}")
            return None, ""


class SelectionCapture:
    """Simulates copy and reads selected text without clobbering user clipboard."""

    _keyboard_controller = keyboard.Controller()

    @classmethod
    def get_selected_text(cls, timeout_ms: int = 150) -> str:
        """Simulates Ctrl+C and retrieves highlighted text."""
        settings = get_settings()
        original_clip = ""
        try:
            original_clip = pyperclip.paste()
        except Exception:
            pass

        # Clear clipboard briefly with sentinel to detect actual new copy
        sentinel = f"__GLANCE_SENTINEL_{time.time()}__"
        try:
            pyperclip.copy(sentinel)
        except Exception:
            pass

        # Trigger simulated Ctrl+C
        try:
            with cls._keyboard_controller.pressed(keyboard.Key.ctrl):
                cls._keyboard_controller.press("c")
                cls._keyboard_controller.release("c")
        except Exception as e:
            print(f"[Glance] Error simulating copy keypress: {e}")

        # Poll clipboard briefly
        start_time = time.time()
        new_text = ""
        while (time.time() - start_time) < (timeout_ms / 1000.0):
            try:
                curr = pyperclip.paste()
                if curr != sentinel:
                    new_text = curr
                    break
            except Exception:
                pass
            time.sleep(0.02)

        # Restore original clipboard if enabled
        if settings.restore_clipboard:
            def _restore():
                time.sleep(0.3)
                try:
                    pyperclip.copy(original_clip)
                except Exception:
                    pass
            threading.Thread(target=_restore, daemon=True).start()

        return new_text.strip() if new_text != sentinel else ""


class GlobalCaptureListener:
    """Listens for global hotkey and mouse release events to orchestrate automatic capture."""

    def __init__(
        self,
        on_hotkey_triggered: Callable[[], None],
        on_selection_captured: Callable[[CapturePayload], None],
        on_preselected_hotkey: Optional[Callable[[CapturePayload], None]] = None,
    ):
        self.on_hotkey_triggered = on_hotkey_triggered
        self.on_selection_captured = on_selection_captured
        self.on_preselected_hotkey = on_preselected_hotkey
        self.is_buddy_active = False
        self._hotkey_listener: Optional[keyboard.GlobalHotKeys] = None
        self._mouse_listener: Optional[mouse.Listener] = None
        self._mouse_pressed = False
        self._press_pos = (0, 0)
        self._press_time = 0.0

    def start(self) -> None:
        """Starts global hotkey and mouse listeners."""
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

        self._mouse_listener = mouse.Listener(
            on_click=self._on_mouse_click
        )
        self._mouse_listener.start()

    def stop(self) -> None:
        """Stops background listeners."""
        if self._hotkey_listener:
            self._hotkey_listener.stop()
        if self._mouse_listener:
            self._mouse_listener.stop()

    def set_buddy_active(self, active: bool) -> None:
        """Sets whether the cursor buddy is currently listening for selections."""
        self.is_buddy_active = active

    def _on_hotkey(self) -> None:
        """Called when global hotkey is pressed."""
        def _check_hotkey():
            time.sleep(0.04)
            selected = SelectionCapture.get_selected_text(timeout_ms=100)
            cx, cy = WindowHelper.get_cursor_position()
            title, rect = WindowHelper.get_foreground_window_info()

            # If text was already highlighted when pressing hotkey
            if selected and self.on_preselected_hotkey:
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
                self.on_preselected_hotkey(payload)
            else:
                # Toggle buddy state
                if self.on_hotkey_triggered:
                    self.on_hotkey_triggered()

        threading.Thread(target=_check_hotkey, daemon=True).start()

    def _on_mouse_click(self, x: int, y: int, button: mouse.Button, pressed: bool) -> None:
        """Monitors mouse release when buddy is active to automatically capture highlighted text."""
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
                
                # If buddy is awakened, check if user highlighted text (dragged > 8px or double clicked)
                if self.is_buddy_active and (dist_sq > 64 or (time.time() - self._press_time) > 0.15):
                    self._check_and_trigger_auto_capture(x, y)

    def _check_and_trigger_auto_capture(self, cx: int, cy: int) -> None:
        """Checks if text was selected, and automatically triggers explanation popup."""
        def _worker():
            time.sleep(0.05)  # Wait for OS selection to settle
            selected = SelectionCapture.get_selected_text(timeout_ms=120)
            
            # Only trigger popup if user actually highlighted non-empty text!
            if not selected:
                return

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
            if self.on_selection_captured:
                self.on_selection_captured(payload)

        threading.Thread(target=_worker, daemon=True).start()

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
