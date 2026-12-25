"""
Google Chrome / Ether Minigame & Auto Ore Farm 2-in-1 Automation
----------------------------------------------------------------
Combines:
  1. Ether Minigame Macro (Velocity-compensated space timing with live ROI preview)
  2. Auto Ore Farm Bot (E mine selector, wait x40, H open trunk, drag to trunk at Max)
     with Specific Ore Selection: All (Cycle), Copper Only, Gold Only, or Iron Only.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import logging
import math
import os
import queue
import re
import sys
import threading
import time
import tkinter as tk
import urllib.error
import urllib.parse
import urllib.request
import winsound
from collections import Counter
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from tkinter import ttk
from typing import Dict, List, Optional, Tuple

import cv2
import mss
import mss.exception
try:
    # CAPTUREBLT makes the mouse cursor flicker/vanish on every grab. Turn it off.
    import mss.windows.gdi as _mss_gdi
    _mss_gdi.CAPTUREBLT = 0
except Exception:
    pass
import numpy as np
from PIL import Image, ImageTk

try:
    import pystray  # optional: system tray icon (pip install pystray)
    PYSTRAY_OK = True
except Exception:
    pystray = None  # type: ignore
    PYSTRAY_OK = False

# ---------------------------------------------------------------------------
# DPI Awareness
# ---------------------------------------------------------------------------
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# ---------------------------------------------------------------------------
# Win32 SendInput Structures (Keyboard scancodes + Mouse)
# ---------------------------------------------------------------------------
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008

SCANCODE_SPACE = 0x39
SCANCODE_E = 0x12
SCANCODE_H = 0x23
SCANCODE_ESC = 0x01

VK_6 = 0x36
VK_7 = 0x37
VK_F4 = 0x73
VK_F6 = 0x75
VK_F7 = 0x76
VK_F8 = 0x77
VK_F9 = 0x78
VK_F10 = 0x79
VK_F12 = 0x7B
VK_INSERT = 0x2D
VK_ESCAPE = 0x1B
VK_E = 0x45
VK_H = 0x48
VK_T = 0x54

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MAPVK_VK_TO_VSC = 0

ULONG_PTR = ctypes.POINTER(ctypes.c_ulong)


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _anonymous_ = ("_input",)
    _fields_ = [
        ("type", wintypes.DWORD),
        ("_input", _INPUT_UNION),
    ]


user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.SendInput.restype = wintypes.UINT
user32.GetAsyncKeyState.argtypes = (ctypes.c_int,)
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.MapVirtualKeyW.argtypes = (wintypes.UINT, wintypes.UINT)
user32.MapVirtualKeyW.restype = wintypes.UINT
user32.GetKeyNameTextW.argtypes = (wintypes.LONG, wintypes.LPWSTR, ctypes.c_int)
user32.GetKeyNameTextW.restype = ctypes.c_int
user32.SetCursorPos.argtypes = (ctypes.c_int, ctypes.c_int)

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.GetCurrentThreadId.restype = wintypes.DWORD

user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.BringWindowToTop.restype = wintypes.BOOL
user32.SetFocus.argtypes = [wintypes.HWND]
user32.SetFocus.restype = wintypes.HWND
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindow.restype = wintypes.BOOL
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.AttachThreadInput.restype = wintypes.BOOL
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND
user32.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
user32.OpenInputDesktop.restype = wintypes.HANDLE
user32.CloseDesktop.argtypes = [wintypes.HANDLE]
user32.CloseDesktop.restype = wintypes.BOOL
user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
user32.SetThreadDesktop.restype = wintypes.BOOL
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.EnumDesktopWindows.argtypes = [wintypes.HANDLE, WNDENUMPROC, wintypes.LPARAM]
user32.EnumDesktopWindows.restype = wintypes.BOOL


def get_fivem_hwnd() -> Optional[int]:
    """Finds FiveM / GTA V window handle with multi-tier lookup (Direct -> EnumWindows -> OpenInputDesktop)."""
    # 1. Fast direct class lookup
    try:
        h = user32.FindWindowW("grcWindow", None)
        if h and user32.IsWindow(h):
            return h
    except Exception:
        pass

    target = None

    def check_hwnd(hwnd: int) -> bool:
        nonlocal target
        if user32.IsWindow(hwnd) and user32.IsWindowVisible(hwnd):
            class_buff = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, class_buff, 256)
            cname = class_buff.value.lower()
            if cname == "grcwindow":
                target = hwnd
                return False
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buff = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buff, length + 1)
                t_low = buff.value.lower()
                if "fivem" in t_low or "grand theft auto" in t_low:
                    target = hwnd
                    return False
        return True

    cb = WNDENUMPROC(lambda h, l: check_hwnd(h))

    # 2. Enum desktop windows
    try:
        user32.EnumWindows(cb, 0)
        if target:
            return target
    except Exception:
        pass

    # 3. Enum input desktop (handles background / elevated sessions)
    try:
        hdesk = user32.OpenInputDesktop(0, False, 0x0100)
        if hdesk:
            try:
                user32.EnumDesktopWindows(hdesk, cb, 0)
            finally:
                user32.CloseDesktop(hdesk)
    except Exception:
        pass

    return target


def focus_window(hwnd: int) -> bool:
    """Restores and brings target window to foreground reliably bypassing Windows foreground lock."""
    if not hwnd or not user32.IsWindow(hwnd):
        return False
    try:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        else:
            user32.ShowWindow(hwnd, 5)  # SW_SHOW

        cur_fore = user32.GetForegroundWindow()
        if cur_fore == hwnd:
            return True

        fore_tid = user32.GetWindowThreadProcessId(cur_fore, None)
        cur_tid = kernel32.GetCurrentThreadId()
        target_tid = user32.GetWindowThreadProcessId(hwnd, None)

        if fore_tid and fore_tid != cur_tid:
            user32.AttachThreadInput(cur_tid, fore_tid, True)
        if target_tid and target_tid != cur_tid:
            user32.AttachThreadInput(cur_tid, target_tid, True)

        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.SetFocus(hwnd)

        if fore_tid and fore_tid != cur_tid:
            user32.AttachThreadInput(cur_tid, fore_tid, False)
        if target_tid and target_tid != cur_tid:
            user32.AttachThreadInput(cur_tid, target_tid, False)

        time.sleep(0.08)
        if user32.GetForegroundWindow() != hwnd:
            # Simulate Alt key trick to unlock foreground switch
            user32.keybd_event(0x12, 0, 0, 0)
            user32.SetForegroundWindow(hwnd)
            user32.keybd_event(0x12, 0, 0x0002, 0)

        time.sleep(0.10)
        return user32.GetForegroundWindow() == hwnd
    except Exception:
        return False


class FiveMBackgroundCapturer:
    """Captures FiveM frame directly via Windows Graphics Capture even if covered by other windows."""
    def __init__(self):
        self.lock = threading.Lock()
        self.latest_frame: Optional[np.ndarray] = None
        self.control = None
        self.target_hwnd: Optional[int] = None
        self.running = False

    def update_target(self, hwnd: Optional[int]) -> None:
        if hwnd == self.target_hwnd and self.running:
            return
        self.stop()
        if hwnd and user32.IsWindow(hwnd):
            self.target_hwnd = hwnd
            self.start()

    def start(self) -> None:
        if not self.target_hwnd:
            return
        try:
            hdesk = user32.OpenInputDesktop(0, False, 0x01FF)
            if hdesk:
                user32.SetThreadDesktop(hdesk)
        except Exception:
            pass

        try:
            import windows_capture
            cap = windows_capture.WindowsCapture(
                cursor_capture=False,
                draw_border=None,
                window_hwnd=self.target_hwnd,
            )
            @cap.event
            def on_frame_arrived(frame, control):
                try:
                    bgr = frame.convert_to_bgr()
                    buf = bgr.frame_buffer
                    with self.lock:
                        self.latest_frame = buf.copy()
                except Exception:
                    pass

            @cap.event
            def on_closed():
                with self.lock:
                    self.latest_frame = None

            self.control = cap.start_free_threaded()
            self.running = True
        except Exception:
            self.running = False
            self.control = None

    def stop(self) -> None:
        self.running = False
        if self.control:
            try:
                self.control.stop()
            except Exception:
                pass
            self.control = None
        with self.lock:
            self.latest_frame = None
        self.target_hwnd = None

    def get_frame(self) -> Optional[np.ndarray]:
        with self.lock:
            f = self.latest_frame
            if f is None:
                return None
            # Fullscreen-exclusive / minimized FiveM gives all-black frames: treat as "no picture".
            if float(f[::16, ::16].mean()) < 2.0:
                return None
            return f.copy()


class DXGICapturer:
    """
    DXGI Desktop Duplication (dxcam): works on Fullscreen Exclusive and Borderless.
    Runs the 100 FPS stream only while something asks for fast frames
    (Ether / farm); otherwise takes single shots so the CPU stays idle.
    """

    FAST_HOLD_S = 3.0
    IDLE_RELEASE_S = 5.0

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.cam = None
        self.output_idx: int = -1
        self.running: bool = False
        self.last_restart_t: float = 0.0
        self.last_fast_t: float = 0.0
        self.last_shot: Optional[np.ndarray] = None
        self.last_use_t: float = 0.0
        self.stream_fps: int = 0

    def _ensure_cam(self, output_idx: int) -> bool:
        if self.cam is not None and self.output_idx == output_idx:
            return True
        now = time.perf_counter()
        if now - self.last_restart_t < 1.0:
            return False
        self.last_restart_t = now
        self._stop_unlocked()
        try:
            import dxcam

            self.cam = dxcam.create(output_idx=output_idx, output_color="BGR")
            self.output_idx = output_idx
            self.last_shot = None
            return self.cam is not None
        except Exception as e:
            logging.warning(f"[DXGI] Failed to create dxcam: {e}")
            self._stop_unlocked()
            return False

    def _stop_stream(self) -> None:
        if self.running and self.cam is not None:
            try:
                self.cam.stop()
            except Exception:
                pass
            logging.info("[DXGI] Fast capture paused (idle)")
        self.running = False
        self.stream_fps = 0

    def _stop_unlocked(self) -> None:
        self._stop_stream()
        if self.cam is not None:
            try:
                # Fully close Desktop Duplication (an open one can hide the game cursor).
                self.cam.release()
                logging.info("[DXGI] Released")
            except Exception:
                pass
        self.cam = None
        self.output_idx = -1

    def stop(self) -> None:
        with self.lock:
            self._stop_unlocked()

    def idle_check(self) -> None:
        with self.lock:
            now = time.perf_counter()
            if self.running and now - self.last_fast_t > self.FAST_HOLD_S:
                self._stop_stream()
            if not self.running and self.cam is not None and now - self.last_use_t > self.IDLE_RELEASE_S:
                self._stop_unlocked()

    def _start_stream(self, fps: int, output_idx: int) -> None:
        if self.running and self.stream_fps >= fps:
            return
        if self.running:
            try:
                self.cam.stop()  # restart at higher fps; duplication itself stays open
            except Exception:
                pass
            self.running = False
        self.cam.start(target_fps=fps, video_mode=True)
        self.running = True
        self.stream_fps = fps
        logging.info(f"[DXGI] Stream on (output {output_idx}, {fps} FPS)")

    def hold(self, output_idx: int = 0) -> None:
        """Keep one DXGI stream open without gaps.
        In exclusive fullscreen every capture start/stop makes the screen blink,
        so while an automation is on we keep it open the whole time."""
        with self.lock:
            if not self._ensure_cam(output_idx):
                return
            self.last_use_t = time.perf_counter()
            try:
                self._start_stream(30, output_idx)
            except Exception as e:
                logging.warning(f"[DXGI] hold error, restarting: {e}")
                self._stop_unlocked()

    def _peek_stream(self) -> Optional[np.ndarray]:
        # get_latest_frame() blocks forever if DXGI stops delivering (access loss); grab() only peeks.
        deadline = time.perf_counter() + 0.3
        while True:
            frame = self.cam.grab()
            if frame is not None or time.perf_counter() > deadline:
                return frame if frame is not None else self.last_shot
            time.sleep(0.01)

    def get_frame(self, output_idx: int = 0, fast: bool = False, fast_fps: int = 100) -> Optional[np.ndarray]:
        with self.lock:
            if not self._ensure_cam(output_idx):
                return None
            now = time.perf_counter()
            self.last_use_t = now
            try:
                if fast:
                    self.last_fast_t = now
                    self._start_stream(fast_fps, output_idx)
                    frame = self._peek_stream()
                elif self.running:
                    frame = self._peek_stream()
                else:
                    self._stop_stream()
                    frame = self.cam.grab()
                    if frame is None:
                        frame = self.last_shot
                if frame is not None and isinstance(frame, np.ndarray) and frame.size > 0:
                    self.last_shot = frame
                    return frame
            except Exception as e:
                logging.warning(f"[DXGI] capture error, restarting: {e}")
                self._stop_unlocked()
        return None


shell32 = ctypes.WinDLL("shell32", use_last_error=True)


def set_app_identity() -> None:
    try:
        shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p("Google.Chrome.Application.131"))
    except Exception:
        pass


def is_admin() -> bool:
    try:
        return bool(shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin() -> bool:
    try:
        if getattr(sys, "frozen", False):
            target = sys.executable
            app_dir = os.path.dirname(os.path.abspath(sys.executable))
            params = ""
        else:
            py_dir = os.path.dirname(os.path.abspath(sys.executable))
            pyw = os.path.join(py_dir, "pythonw.exe")
            target = pyw if os.path.exists(pyw) else sys.executable
            app_dir = os.path.dirname(os.path.abspath(__file__))
            params = f'"{os.path.abspath(__file__)}" --no-elevate'
        ret = shell32.ShellExecuteW(None, "runas", target, params, app_dir, 1)
        return int(ret) > 32
    except Exception:
        return False


def press_space_scancode(hold_ms: float = 25.0) -> None:
    down = INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=0, wScan=SCANCODE_SPACE, dwFlags=KEYEVENTF_SCANCODE, time=0, dwExtraInfo=None))
    up = INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=0, wScan=SCANCODE_SPACE, dwFlags=KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP, time=0, dwExtraInfo=None))
    user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(INPUT))
    time.sleep(hold_ms / 1000.0)
    user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(INPUT))


def press_key_scancode(vk: int, hold_ms: float = 80.0) -> None:
    scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC)
    down = INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=0, wScan=scan, dwFlags=KEYEVENTF_SCANCODE, time=0, dwExtraInfo=None))
    up = INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=0, wScan=scan, dwFlags=KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP, time=0, dwExtraInfo=None))
    user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(INPUT))
    time.sleep(hold_ms / 1000.0)
    user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(INPUT))


def mouse_click(x: int, y: int, hold_ms: float = 50.0, right: bool = False) -> None:
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.06)
    fd, fu = (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP) if right else (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP)
    down = INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dx=0, dy=0, mouseData=0, dwFlags=fd, time=0, dwExtraInfo=None))
    up = INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dx=0, dy=0, mouseData=0, dwFlags=fu, time=0, dwExtraInfo=None))
    user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(INPUT))
    time.sleep(hold_ms / 1000.0)
    user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(INPUT))


def mouse_drag(x1: int, y1: int, x2: int, y2: int, steps: int = 16, duration: float = 0.32,
               settle: float = 0.10, release_wait: float = 0.08) -> None:
    user32.SetCursorPos(int(x1), int(y1))
    time.sleep(settle)
    down = INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dx=0, dy=0, mouseData=0, dwFlags=MOUSEEVENTF_LEFTDOWN, time=0, dwExtraInfo=None))
    user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(INPUT))
    time.sleep(settle)

    step_delay = max(0.008, duration / max(1, steps))
    for i in range(1, steps + 1):
        t = i / steps
        cx = int(round(x1 + (x2 - x1) * t))
        cy = int(round(y1 + (y2 - y1) * t))
        user32.SetCursorPos(cx, cy)
        time.sleep(step_delay)

    time.sleep(release_wait)
    up = INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dx=0, dy=0, mouseData=0, dwFlags=MOUSEEVENTF_LEFTUP, time=0, dwExtraInfo=None))
    user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(INPUT))


# ---------------------------------------------------------------------------
# Virtual Key Naming & Scanning
# ---------------------------------------------------------------------------
SPECIAL_VK_NAMES: Dict[int, str] = {
    0x04: "Middle Mouse",
    0x05: "Mouse 4 (Back)",
    0x06: "Mouse 5 (Forward)",
    0x08: "Backspace",
    0x09: "Tab",
    0x0D: "Enter",
    0x10: "Shift",
    0x11: "Ctrl",
    0x12: "Alt",
    0x13: "Pause",
    0x14: "Caps Lock",
    0x1B: "Esc",
    0x20: "Space",
    0x21: "Page Up",
    0x22: "Page Down",
    0x23: "End",
    0x24: "Home",
    0x25: "Left",
    0x26: "Up",
    0x27: "Right",
    0x28: "Down",
    0x2D: "Insert",
    0x2E: "Delete",
    0x90: "Num Lock",
    0x91: "Scroll Lock",
    0xA0: "Left Shift",
    0xA1: "Right Shift",
    0xA2: "Left Ctrl",
    0xA3: "Right Ctrl",
    0xA4: "Left Alt",
    0xA5: "Right Alt",
    0xC0: "~ (Tilde)",
}
for _i in range(1, 25):
    SPECIAL_VK_NAMES[0x6F + _i] = f"F{_i}"
for _i in range(10):
    SPECIAL_VK_NAMES[0x60 + _i] = f"Numpad {_i}"


def vk_to_name(vk: int) -> str:
    if not vk:
        return "None"
    if vk in SPECIAL_VK_NAMES:
        return SPECIAL_VK_NAMES[vk]
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        return chr(vk)
    scan = user32.MapVirtualKeyW(vk, 0)
    if scan:
        buf = ctypes.create_unicode_buffer(64)
        if user32.GetKeyNameTextW(scan << 16, buf, 64) > 0:
            return buf.value
    return f"Key 0x{vk:02X}"


BINDABLE_VKS = [0x04, 0x05, 0x06] + [
    vk for vk in range(0x08, 0xDF) if vk not in (0x10, 0x11, 0x12, 0x5B, 0x5C)
]


# ---------------------------------------------------------------------------
# Module 1: Ether Minigame Detector & Predictor
# ---------------------------------------------------------------------------
REF_W = 1920
REF_H = 1080
REF_ROI = (780, 835, 1140, 888)


@dataclass
class Detection:
    active: bool
    dark_ratio: float
    cyan_x1: Optional[int]
    cyan_x2: Optional[int]
    white_x: Optional[float]


class MinigameBot:
    def __init__(
        self,
        roi_w: int,
        roi_h: int,
        lead_ms: float = 15.0,
        entry_pad_ratio: float = 0.10,
        dry_run: bool = False,
    ) -> None:
        self.roi_w = roi_w
        self.roi_h = roi_h
        self.scale_x = roi_w / (REF_ROI[2] - REF_ROI[0])
        self.scale_y = roi_h / (REF_ROI[3] - REF_ROI[1])

        self.panel_y1 = int(round((840 - REF_ROI[1]) * self.scale_y))
        self.panel_y2 = int(round((856 - REF_ROI[1]) * self.scale_y))
        self.panel_x1 = int(round((845 - REF_ROI[0]) * self.scale_x))
        self.panel_x2 = int(round((1060 - REF_ROI[0]) * self.scale_x))

        self.track_y1 = int(round((863 - REF_ROI[1]) * self.scale_y))
        self.track_y2 = int(round((878 - REF_ROI[1]) * self.scale_y))
        self.track_x1 = int(round((840 - REF_ROI[0]) * self.scale_x))
        self.track_x2 = int(round((1065 - REF_ROI[0]) * self.scale_x))

        self.min_cyan_w = max(6, int(round(10 * self.scale_x)))
        self.max_cyan_w = max(40, int(round(80 * self.scale_x)))
        self.max_white_w = max(8, int(round(15 * self.scale_x)))
        self.min_cyan_col_px = max(2, int(round(3 * self.scale_y)))
        self.min_white_col_px = max(3, int(round(6 * self.scale_y)))

        self.lead_s = lead_ms / 1000.0
        self.entry_pad_ratio = entry_pad_ratio
        self.dry_run = dry_run

        self.stage_cyan: Optional[Tuple[int, int]] = None
        self.prev_white_x: Optional[float] = None
        self.last_moved_x: Optional[float] = None
        self.last_moved_t: Optional[float] = None
        self.vx: float = 0.0

        self.locked_after_hit: bool = False
        self.lock_time: float = 0.0
        self.locked_cyan: Optional[Tuple[int, int]] = None
        self.locked_white_x: Optional[float] = None
        self.saw_outside_since_hit: bool = False
        self.press_count: int = 0

    def set_lead_ms(self, lead_ms: float) -> None:
        self.lead_s = max(0.0, lead_ms) / 1000.0

    def reset_state(self) -> None:
        self.stage_cyan = None
        self.prev_white_x = None
        self.last_moved_x = None
        self.last_moved_t = None
        self.vx = 0.0
        self.locked_after_hit = False
        self.locked_cyan = None
        self.locked_white_x = None
        self.saw_outside_since_hit = False

    def detect(self, roi_bgr: np.ndarray) -> Detection:
        panel = roi_bgr[self.panel_y1 : self.panel_y2, self.panel_x1 : self.panel_x2]
        dark_ratio = float(np.mean(panel.max(axis=2) < 85))

        if dark_ratio < 0.70:
            return Detection(False, dark_ratio, None, None, None)

        track = roi_bgr[self.track_y1 : self.track_y2, self.track_x1 : self.track_x2]
        b = track[:, :, 0].astype(np.int16)
        g = track[:, :, 1].astype(np.int16)
        r = track[:, :, 2].astype(np.int16)

        cyan_mask = ((b - r) > 25) & ((g - r) > 20) & (b > 70) & (g > 70)
        cyan_cols = np.where(cyan_mask.sum(axis=0) >= self.min_cyan_col_px)[0]

        cx1 = cx2 = None
        if len(cyan_cols) > 0:
            span = int(cyan_cols[-1] - cyan_cols[0])
            if self.min_cyan_w <= span <= self.max_cyan_w:
                cx1 = int(cyan_cols[0]) + self.track_x1
                cx2 = int(cyan_cols[-1]) + self.track_x1

        white_mask = (b > 180) & (g > 180) & (r > 180)
        white_cols = np.where(white_mask.sum(axis=0) >= self.min_white_col_px)[0]

        wx = None
        if len(white_cols) > 0:
            w_span = int(white_cols[-1] - white_cols[0])
            if w_span <= self.max_white_w:
                wx = float(np.mean(white_cols)) + self.track_x1

        active = (cx1 is not None) and (wx is not None)
        return Detection(active, dark_ratio, cx1, cx2, wx)

    def step(self, roi_bgr: np.ndarray, now: float) -> Tuple[Detection, bool]:
        det = self.detect(roi_bgr)
        triggered = False

        if not det.active or det.cyan_x1 is None or det.cyan_x2 is None or det.white_x is None:
            self.reset_state()
            return det, False

        cx1, cx2, wx = det.cyan_x1, det.cyan_x2, det.white_x

        instant_jump = False
        if self.prev_white_x is not None and abs(wx - self.prev_white_x) >= 20.0 * self.scale_x:
            instant_jump = True
            self.vx = 0.0
            self.last_moved_x = wx
            self.last_moved_t = now
        self.prev_white_x = wx

        if self.stage_cyan is None or instant_jump:
            self.stage_cyan = (cx1, cx2)
        else:
            sc1, sc2 = self.stage_cyan
            if abs(cx1 - sc1) >= 6 * self.scale_x and abs(cx2 - sc2) >= 6 * self.scale_x:
                self.stage_cyan = (cx1, cx2)

        sc1, sc2 = self.stage_cyan
        cyan_w = max(1, sc2 - sc1)

        if self.last_moved_x is None or self.last_moved_t is None:
            self.last_moved_x = wx
            self.last_moved_t = now
        elif not instant_jump:
            dx = wx - self.last_moved_x
            dt = now - self.last_moved_t
            if abs(dx) >= 0.5 and dt > 0.0005:
                inst_vx = dx / dt
                self.vx = inst_vx if self.vx == 0.0 else (0.60 * inst_vx + 0.40 * self.vx)
                self.last_moved_x = wx
                self.last_moved_t = now
            elif dt > 0.08:
                self.vx = 0.0

        if self.locked_after_hit:
            in_locked_cyan = (
                self.locked_cyan is not None
                and (self.locked_cyan[0] - 3 * self.scale_x) <= wx <= (self.locked_cyan[1] + 3 * self.scale_x)
            )
            if not in_locked_cyan:
                self.saw_outside_since_hit = True

            cyan_changed = (
                self.locked_cyan is not None
                and (
                    abs(sc1 - self.locked_cyan[0]) >= 5 * self.scale_x
                    or abs(sc2 - self.locked_cyan[1]) >= 5 * self.scale_x
                )
            )
            elapsed_lock = now - self.lock_time

            if elapsed_lock >= 0.15 and (
                instant_jump
                or (cyan_changed and self.saw_outside_since_hit)
                or (self.saw_outside_since_hit and abs(self.vx) > 25.0 * self.scale_x)
                or elapsed_lock >= 1.2
            ):
                self.locked_after_hit = False
            else:
                return det, False

        pred_x = wx + self.vx * self.lead_s
        pad = max(1.5 * self.scale_x, min(3.0 * self.scale_x, cyan_w * self.entry_pad_ratio))
        pad = min(pad, cyan_w * 0.45)

        moving_right = self.vx > 20.0 * self.scale_x
        moving_left = self.vx < -20.0 * self.scale_x

        should_press = False
        if moving_right:
            max_lead_px = max(6.0 * self.scale_x, abs(self.vx) * (self.lead_s + 0.015))
            if (sc1 - max_lead_px) <= wx <= sc2 and (sc1 + pad) <= pred_x <= (sc2 + 2.0):
                should_press = True
        elif moving_left:
            max_lead_px = max(6.0 * self.scale_x, abs(self.vx) * (self.lead_s + 0.015))
            if sc1 <= wx <= (sc2 + max_lead_px) and (sc1 - 2.0) <= pred_x <= (sc2 - pad):
                should_press = True
        else:
            if (sc1 + pad) <= wx <= (sc2 - pad):
                should_press = True

        if should_press:
            triggered = True
            self.press_count += 1
            self.locked_after_hit = True
            self.lock_time = now
            self.locked_cyan = (sc1, sc2)
            self.locked_white_x = wx
            self.saw_outside_since_hit = False

            if not self.dry_run:
                press_space_scancode(hold_ms=25.0)

        return det, triggered


def get_aspect_transform(screen_w: int, screen_h: int, aspect_mode: str = "16:9") -> Tuple[int, float, float]:
    """
    Returns (x_offset, sx, sy) relative to 1920x1080 reference.
    Note: FiveM stretches 16:10 viewports to full monitor width and renders NUI
    (menus, mining HUD, inventory, trunk, toasts) in native full-window coordinates.
    """
    return 0, screen_w / REF_W, screen_h / REF_H


def get_scaled_roi(mon_w: int, mon_h: int, aspect_mode: str = "16:9") -> Tuple[int, int, int, int]:
    x_off, sx, sy = get_aspect_transform(mon_w, mon_h, aspect_mode)
    x1 = x_off + int(round(REF_ROI[0] * sx))
    y1 = int(round(REF_ROI[1] * sy))
    x2 = x_off + int(round(REF_ROI[2] * sx))
    y2 = int(round(REF_ROI[3] * sy))
    return x1, y1, x2, y2


def render_preview_image(roi_bgr: np.ndarray, det: Detection, bot: MinigameBot, triggered: bool) -> Image.Image:
    vis = cv2.resize(roi_bgr, (440, 68), interpolation=cv2.INTER_NEAREST)
    sx = 440.0 / roi_bgr.shape[1]
    sy = 68.0 / roi_bgr.shape[0]

    if bot.stage_cyan is not None and det.active:
        c1, c2 = bot.stage_cyan
        cv2.rectangle(
            vis,
            (int(c1 * sx), int(bot.track_y1 * sy)),
            (int(c2 * sx), int(bot.track_y2 * sy)),
            (255, 255, 0),
            2,
        )
    if det.white_x is not None and det.active:
        wx = int(round(det.white_x * sx))
        color = (0, 255, 0) if triggered else (0, 80, 255)
        cv2.line(
            vis,
            (wx, max(0, int(bot.track_y1 * sy) - 5)),
            (wx, min(67, int(bot.track_y2 * sy) + 5)),
            color,
            2,
        )

    rgb = cv2.cvtColor(vis, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb)


# ---------------------------------------------------------------------------
# Module 2: Auto Ore Farm Bot
# ---------------------------------------------------------------------------
ORES = ("copper", "gold", "iron")
ORE_LABELS = {
    "copper": "Copper (ทองแดง)",
    "gold": "Gold (ทอง)",
    "iron": "Iron (เหล็ก)",
    "diamond": "Diamond (เพชร)",
}

ORE_MODES = {
    "cycle": "🔄 All Ores (Cycle: Copper → Gold → Iron)",
    "copper": "🟫 Copper Only (เฉพาะทองแดง)",
    "gold": "🟨 Gold Only (เฉพาะทอง)",
    "iron": "⬜ Iron Only (เฉพาะเหล็ก)",
}


@dataclass
class MatchResult:
    found: bool
    confidence: float
    center_x: int
    center_y: int


WIN_OCR_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "win_ocr.ps1")
WIN_OCR_SERVER_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "win_ocr_server.ps1")


class _OcrServer:
    """Keeps ONE PowerShell OCR process alive so each read skips the ~1-3 s startup.
    recognize() returns the output lines, or None if the server can't be used
    (the caller then falls back to the old one-process-per-read way)."""

    def __init__(self) -> None:
        self._proc = None
        self._q: "queue.Queue[Optional[str]]" = queue.Queue()
        self._lock = threading.Lock()
        self._fails = 0

    def _reader(self, proc, q) -> None:
        try:
            for raw in iter(proc.stdout.readline, b""):
                q.put(raw.decode("utf-8", "ignore").strip())
        except Exception:
            pass
        q.put(None)

    def _kill(self) -> None:
        p, self._proc = self._proc, None
        if p is not None:
            try:
                p.kill()
            except Exception:
                pass

    def _start(self) -> bool:
        import subprocess
        self._kill()
        self._q = queue.Queue()
        try:
            self._proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", WIN_OCR_SERVER_SCRIPT],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                creationflags=0x08000000,
            )
        except Exception as e:
            logging.warning(f"[OCR] server start failed: {e}")
            self._proc = None
            return False
        threading.Thread(target=self._reader, args=(self._proc, self._q), daemon=True).start()
        try:  # wait for the engine to load
            while True:
                line = self._q.get(timeout=15.0)
                if line is None:
                    self._kill()
                    return False
                if line == "READY":
                    return True
        except queue.Empty:
            self._kill()
            return False

    def recognize(self, path: str, timeout: float = 8.0) -> Optional[List[str]]:
        if self._fails >= 3 or not os.path.exists(WIN_OCR_SERVER_SCRIPT):
            return None
        with self._lock:
            try:
                if self._proc is None or self._proc.poll() is not None:
                    if not self._start():
                        self._fails += 1
                        return None
                while not self._q.empty():  # drop stale output
                    self._q.get_nowait()
                self._proc.stdin.write((path + "\n").encode("utf-8"))
                self._proc.stdin.flush()
                lines: List[str] = []
                deadline = time.perf_counter() + timeout
                while True:
                    left = deadline - time.perf_counter()
                    if left <= 0:
                        raise queue.Empty
                    line = self._q.get(timeout=left)
                    if line is None:
                        raise RuntimeError("OCR server exited")
                    if line == "END":
                        break
                    if line.startswith("ERR|"):
                        raise RuntimeError(line)
                    lines.append(line)
                self._fails = 0
                return lines
            except Exception as e:
                logging.warning(f"[OCR] server failed, using fallback: {e}")
                self._fails += 1
                self._kill()
                return None


_OCR_SERVER = _OcrServer()


def win_ocr(img_bgr: np.ndarray, scale: int = 4, thresh: int = 150) -> List[Tuple[str, int, int, int, int]]:
    """Windows built-in OCR (via PowerShell). White game text -> black on white, upscaled.
    Returns (text, x, y, w, h) per word in the ORIGINAL crop's pixels."""
    import subprocess
    import tempfile
    if img_bgr is None or img_bgr.size == 0 or not os.path.exists(WIN_OCR_SCRIPT):
        return []
    g = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    _, t = cv2.threshold(g, thresh, 255, cv2.THRESH_BINARY_INV)
    pad = 20
    t = cv2.copyMakeBorder(t, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)
    fd, path = tempfile.mkstemp(suffix=".png", prefix="farm_ocr_")
    os.close(fd)
    try:
        cv2.imwrite(path, t)
        lines = _OCR_SERVER.recognize(path)  # fast: engine already loaded in a background process
        if lines is None:  # server unavailable: old one-process-per-read way
            r = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", WIN_OCR_SCRIPT, path],
                capture_output=True, timeout=8, creationflags=0x08000000,
            )
            lines = r.stdout.decode("utf-8", "ignore").splitlines()
        out = []
        for line in lines:
            parts = line.strip().split("|")
            if len(parts) != 5:
                continue
            try:
                x, y, w, h = (int(v) for v in parts[1:])
            except ValueError:
                continue
            out.append((parts[0], (x - pad) // scale, (y - pad) // scale, w // scale, h // scale))
        return out
    except Exception as e:
        logging.warning(f"[OCR] failed: {e}")
        return []
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def parse_fraction(text: str) -> Optional[Tuple[int, int]]:
    import re
    m = re.search(r"(\d[\d,]*)\s*/\s*(\d[\d,]*)", text.replace("O", "0").replace("o", "0"))
    if not m:
        return None
    try:
        return int(m.group(1).replace(",", "")), int(m.group(2).replace(",", ""))
    except ValueError:
        return None


SHOP_NAMES = {"chubat": "ชูบัช", "harmony": "ฮาร์โมนี", "haowing": "ฮาววิงค์"}


class ShopPanelReader:
    """Reads the 'ร้านเจรจาธุรกิจ' list shown on the FiveM map (1920x1080 coords)."""
    HDR_ROI = (0, 80, 600, 520)  # x1, y1, x2, y2 search area

    def __init__(self, template_dir: Path):
        self.hdr = cv2.imread(str(template_dir / "shop_hdr.png"))
        self.names = {}
        for key in SHOP_NAMES:
            t = cv2.imread(str(template_dir / f"shop_{key}.png"))
            if t is not None:
                self.names[key] = t

    @staticmethod
    def _norm(frame: np.ndarray) -> np.ndarray:
        if frame.shape[1] != 1920 or frame.shape[0] != 1080:
            frame = cv2.resize(frame, (1920, 1080), interpolation=cv2.INTER_LINEAR)
        return frame

    def panel_visible(self, frame: Optional[np.ndarray]) -> Optional[Tuple[int, int]]:
        """Returns header (x, y) top-left if the shop panel is on screen."""
        if frame is None or self.hdr is None:
            return None
        frame = self._norm(frame)
        x1, y1, x2, y2 = self.HDR_ROI
        r = cv2.matchTemplate(frame[y1:y2, x1:x2], self.hdr, cv2.TM_CCOEFF_NORMED)
        _, mx, _, loc = cv2.minMaxLoc(r)
        if mx < 0.8:
            return None
        return loc[0] + x1, loc[1] + y1

    @staticmethod
    def _row_color(patch: np.ndarray) -> str:
        """pink = countdown, blue = open, gray = busy."""
        b, g, r = (patch[:, :, i].astype(int) for i in range(3))
        bright = (np.maximum(np.maximum(b, g), r) > 120)
        if bright.sum() < 15:
            return "?"
        pink = ((r > 170) & (g < 140) & (b > 100) & bright).sum()
        blue = ((b > 170) & (g > 140) & (r < 140) & bright).sum()
        gray = ((np.abs(r - g) < 25) & (np.abs(g - b) < 30) & bright).sum()
        best = max((pink, "wait"), (blue, "open"), (gray, "busy"))
        return best[1] if best[0] >= 10 else "?"

    def read(self, frame: Optional[np.ndarray]) -> Optional[Dict[str, Tuple[str, Optional[int]]]]:
        """Returns {key: (state, seconds_left)} for family shops found. None if panel not visible."""
        hdr = self.panel_visible(frame)
        if hdr is None:
            return None
        frame = self._norm(frame)
        hx, hy = hdr
        px1, py1, px2, py2 = max(0, hx - 40), hy + 20, min(1920, hx + 240), min(1080, hy + 300)
        panel = frame[py1:py2, px1:px2]
        rows: Dict[str, int] = {}
        for key, t in self.names.items():
            r = cv2.matchTemplate(panel, t, cv2.TM_CCOEFF_NORMED)
            _, mx, _, loc = cv2.minMaxLoc(r)
            if mx >= 0.85:
                rows[key] = py1 + loc[1] + t.shape[0] // 2
        out: Dict[str, Tuple[str, Optional[int]]] = {}
        need_ocr = []
        for key, cy in rows.items():
            patch = frame[cy - 9:cy + 9, hx + 128:hx + 216]
            st = self._row_color(patch)
            out[key] = (st, None)
            if st == "wait":
                need_ocr.append(key)
        if need_ocr:
            # one OCR call for the whole time column; colored text -> use max channel
            col = frame[py1:py2, hx + 160:hx + 222]
            mono = col.max(axis=2)
            words = win_ocr(cv2.cvtColor(mono, cv2.COLOR_GRAY2BGR), scale=4, thresh=120)
            import re
            for key in need_ocr:
                cy = rows[key] - py1
                for text, x, y, w, h in words:
                    if abs((y + h / 2) - cy) > 10:
                        continue
                    m = re.search(r"(\d{1,2})[:.;](\d{2})", text.replace("O", "0").replace("o", "0"))
                    if m:
                        out[key] = ("wait", int(m.group(1)) * 60 + int(m.group(2)))
                        break
        return out


class FarmVision:
    def __init__(self, template_dir: Path, screen_w: int, screen_h: int, aspect_mode: str = "16:9"):
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.aspect_mode = aspect_mode
        self.x_offset, self.sx, self.sy = get_aspect_transform(screen_w, screen_h, aspect_mode)
        self.templates: Dict[str, np.ndarray] = {}

        names = [
            "menu_select_header",
            "sel_copper",
            "sel_gold",
            "sel_iron",
            "mining_header",
            "mining_x40",
            "btn_open_trunk",
            "inv_header",
            "ore_copper",
            "ore_gold",
            "ore_iron",
            "modal_header",
            "modal_max_btn",
            "icon_burger",
            "icon_brain",
            "toast_diamond",
            "ore_diamond",
            "ctx_destroy",
            "destroy_header",
            "btn_proceed",
        ]
        for name in names:
            p = template_dir / f"{name}.png"
            if not p.exists():
                raise FileNotFoundError(f"Missing template: {p}")
            img = cv2.imread(str(p), cv2.IMREAD_COLOR)
            if abs(self.sx - 1.0) > 1e-3 or abs(self.sy - 1.0) > 1e-3:
                nw = max(4, int(round(img.shape[1] * self.sx)))
                nh = max(4, int(round(img.shape[0] * self.sy)))
                img = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
            self.templates[name] = img

        # Optional: food / stress item pictures and the game's digit shapes (for "4/10" counts).
        for name in ("item_food", "item_stress", "mk_f4_home", "mk_dd_market", "mk_header", "mk_next"):
            p = template_dir / f"{name}.png"
            img = cv2.imread(str(p), cv2.IMREAD_COLOR) if p.exists() else None
            if img is not None:
                if abs(self.sx - 1.0) > 1e-3 or abs(self.sy - 1.0) > 1e-3:
                    img = cv2.resize(img, (max(4, int(round(img.shape[1] * self.sx))),
                                           max(4, int(round(img.shape[0] * self.sy)))), interpolation=cv2.INTER_AREA)
                self.templates[name] = img
        self.digits = None
        try:
            d = np.load(str(template_dir / "digits.npz"))
            self.digits = (list(d["labels"]), d["canvas"], d["width"])
        except Exception:
            pass

    def scale_pt(self, x: int, y: int) -> Tuple[int, int]:
        return self.x_offset + int(round(x * self.sx)), int(round(y * self.sy))

    def scale_roi(self, x1: int, y1: int, x2: int, y2: int) -> Tuple[int, int, int, int]:
        return (
            max(0, self.x_offset + int(round(x1 * self.sx))),
            max(0, int(round(y1 * self.sy))),
            min(self.screen_w, self.x_offset + int(round(x2 * self.sx))),
            min(self.screen_h, int(round(y2 * self.sy))),
        )

    def match(
        self,
        frame: np.ndarray,
        template_name: str,
        roi_1080p: Tuple[int, int, int, int],
        threshold: float = 0.85,
    ) -> MatchResult:
        tpl = self.templates[template_name]
        x1, y1, x2, y2 = self.scale_roi(*roi_1080p)
        crop = frame[y1:y2, x1:x2]
        if crop.shape[0] < tpl.shape[0] or crop.shape[1] < tpl.shape[1]:
            return MatchResult(False, 0.0, 0, 0)
        res = cv2.matchTemplate(crop, tpl, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        cx = x1 + max_loc[0] + tpl.shape[1] // 2
        cy = y1 + max_loc[1] + tpl.shape[0] // 2
        return MatchResult(max_val >= threshold, float(max_val), int(cx), int(cy))

    def diamond_toast_visible(self, frame: np.ndarray) -> bool:
        """Bottom-left toast for a rare diamond-shard drop."""
        return self.match(frame, "toast_diamond", (0, 800, 520, 1010), threshold=0.85).found

    @staticmethod
    def _center_ab(img: np.ndarray) -> np.ndarray:
        h, w = img.shape[:2]
        c = img[h // 4: 3 * h // 4, w // 4: 3 * w // 4]
        lab = cv2.cvtColor(c, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
        return lab[:, 1:].mean(axis=0)

    ORE_AB_RESHADE = (("gold", (149.6, 143.9)), ("copper", (145.5, 123.6)),
                      ("iron", (133.1, 113.8)), ("diamond", (126.0, 109.6)))

    def ore_color_label(self, frame: np.ndarray, cx: int, cy: int) -> Tuple[Optional[str], float]:
        """Gold/copper rocks have near-identical shapes; tell them apart by color (Lab a/b)."""
        if not hasattr(self, "_ore_ab"):
            self._ore_ab = {k: self._center_ab(self.templates[f"ore_{k}"]) for k in ORES}
            self._ore_ab["diamond"] = np.array([128.0, 111.0], dtype=np.float32)
        th, tw = self.templates[f"ore_{ORES[0]}"].shape[:2]
        x1, y1 = max(0, cx - tw // 2), max(0, cy - th // 2)
        patch = frame[y1:y1 + th, x1:x1 + tw]
        if patch.shape[0] < th // 2 or patch.shape[1] < tw // 2:
            return None, 999.0
        h, w = patch.shape[:2]
        light = float(cv2.cvtColor(patch[h // 4: 3 * h // 4, w // 4: 3 * w // 4], cv2.COLOR_BGR2LAB)[:, :, 0].mean())
        if light < 55.0:
            return None, 999.0
        ab = self._center_ab(patch)
        dists = {k: float(np.linalg.norm(ab - ref)) for k, ref in self._ore_ab.items()}
        # Same ores seen through ReShade (colours shift: gold looks pinker, iron bluer)
        for k, ref in self.ORE_AB_RESHADE:
            dists[k] = min(dists[k], float(np.linalg.norm(ab - np.array(ref, dtype=np.float32))))
        best = min(dists, key=dists.get)
        self.last_ore_dists = dists
        return best, dists[best]

    # ---- Food / stress items in the trunk (left) and bag (right) panels ----
    BAG_ROI = (950, 190, 1770, 850)
    TRUNK_ROI = (170, 230, 950, 870)

    def find_vital_item(self, frame: np.ndarray, kind: str, side) -> Optional[MatchResult]:
        """kind 'food' / 'stress', side 'bag' / 'trunk' or an ROI tuple. Returns the item's slot or None."""
        name = f"item_{kind}"
        if name not in self.templates:
            return None
        roi = side if isinstance(side, tuple) else (self.BAG_ROI if side == "bag" else self.TRUNK_ROI)
        m = self.match(frame, name, roi, threshold=0.85)
        return m if m.found else None

    def read_slot_count(self, frame: np.ndarray, cx: int, cy: int) -> Optional[int]:
        """Reads the white number at the top-right of an item slot ('4/10' -> 4, '3' -> 3).
        Matches the game's own digit shapes; None if unreadable. A second, brighter cut-off
        splits digits that glow into each other (ReShade)."""
        for cut in (110, 140):
            n = self._read_slot_count_at(frame, cx, cy, cut)
            if n is not None:
                return n
        return None

    def _read_slot_count_at(self, frame: np.ndarray, cx: int, cy: int, cut: int) -> Optional[int]:
        if self.digits is None:
            return None
        labels, canv, widths = self.digits
        x1, y1, x2, y2 = cx - int(round(54 * self.sx)), cy - int(round(54 * self.sy)), cx + int(round(58 * self.sx)), cy - int(round(26 * self.sy))
        c = frame[max(0, y1):y2, max(0, x1):x2]
        if c.size == 0:
            return None
        if abs(self.sx - 1.0) > 1e-3 or abs(self.sy - 1.0) > 1e-3:  # digit shapes are 1080p pixels
            c = cv2.resize(c, (int(round(c.shape[1] / self.sx)), int(round(c.shape[0] / self.sy))), interpolation=cv2.INTER_AREA)
        g = c.min(axis=2).astype(np.float32)
        b = ((g > cut) & ((c.max(axis=2).astype(np.float32) - g) < 80)).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(b, 8)
        parts = []
        for i in range(1, n):
            x, y, w, h, a = st[i]
            if 8 <= h <= 13 and a >= 8:
                gl = np.clip((g[y:y + h, x:x + w] - 60) / 150, 0, 1) * (lab[y:y + h, x:x + w] == i)
                cv_ = np.zeros((14, 12), np.float32)
                cv_[:min(h, 14), :min(w, 12)] = gl[:14, :12]
                best, best_lab = 9.0, "?"
                for k in range(len(labels)):
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            d = float(np.abs(cv_ - np.roll(np.roll(canv[k], dy, 0), dx, 1)).mean()) + 0.02 * abs(w - int(widths[k]))
                            if d < best:
                                best, best_lab = d, labels[k]
                if best > 0.12:
                    return None  # something that is not a digit
                parts.append((x, best_lab))
        txt = "".join(t for _, t in sorted(parts))
        mm = re.fullmatch(r"(\d{1,4})(?:/\d{1,4})?", txt)
        return int(mm.group(1)) if mm else None

    def read_trunk_weight_text(self, frame: np.ndarray) -> Optional[Tuple[int, int]]:
        """OCR the 'น้ำหนัก X/Y kg' text under the trunk panel. Returns (X, Y) or None."""
        x1, y1, x2, y2 = self.scale_roi(400, 872, 646, 902)
        words = win_ocr(frame[y1:y2, x1:x2])
        frac = parse_fraction(" ".join(w[0] for w in words))
        if frac and 0 < frac[1] <= 100000 and 0 <= frac[0] <= frac[1] * 1.2:
            return frac
        return None

    def read_trunk_weight(self, frame: np.ndarray, max_kg: float = 400.0) -> Optional[float]:
        """
        Reads the trunk weight bar ('น้ำหนัก X/Y kg') under the trunk panel.
        Finds the real bar ends each time (track + blue fill), so a few px of
        UI drift does not skew the result. Returns None when the bar is not
        fully drawn (panel fading in/out), instead of a wrong number.
        Bar at 1080p: x=645..804 (160 px), y=887..890.
        """
        y1 = self.scale_pt(0, 886)[1]
        y2 = max(self.scale_pt(0, 891)[1], y1 + 1)
        x1 = max(0, self.scale_pt(600, 0)[0])
        x2 = min(frame.shape[1], self.scale_pt(860, 0)[0])
        strip = frame[y1:y2, x1:x2]
        if strip.size == 0:
            return None

        expected_len = 160.0 * self.sx
        best: Optional[Tuple[int, int, int]] = None  # (bar_start, bar_end, last_fill)
        for row in strip.astype(np.int32):
            b, g, r = row[:, 0], row[:, 1], row[:, 2]
            fill = (b > 150) & ((b - r) > 60)
            track = (b >= 64) & (b <= 96) & (g >= 42) & (g <= 70) & (r >= 28) & (r <= 50) & ((b - r) >= 25)
            bar = fill | track
            # Longest run of bar pixels, bridging gaps of <= 3 px (anti-aliasing)
            run_s, run_e, cur_s, gap = -1, -1, -1, 0
            for i, on in enumerate(bar):
                if on:
                    if cur_s < 0:
                        cur_s = i
                    gap = 0
                    if cur_s >= 0 and (i - cur_s) > (run_e - run_s):
                        run_s, run_e = cur_s, i
                else:
                    if cur_s >= 0:
                        gap += 1
                        if gap > 3:
                            cur_s, gap = -1, 0
            if run_s < 0:
                continue
            length = run_e - run_s + 1
            if not (expected_len * 0.88 <= length <= expected_len * 1.12):
                continue
            fill_idx = np.where(fill[run_s:run_e + 1])[0]
            if len(fill_idx) > 0 and fill_idx[0] > 3:
                continue  # fill must start at the left end of the bar
            if len(fill_idx) > 0:
                # Measure from where the blue starts (skips the rounded left cap)
                bar_s = run_s + int(fill_idx[0])
                last_fill = run_s + int(fill_idx[-1])
            else:
                bar_s, last_fill = run_s, run_s - 1
            if best is None or (last_fill - bar_s) > (best[2] - best[0]):
                best = (bar_s, run_e, last_fill)

        if best is None:
            return None
        bar_s, run_e, last_fill = best
        bar_len = float(run_e - bar_s + 1)
        filled = float(last_fill - bar_s + 1)
        kg = min(max_kg, max(0.0, (filled / bar_len) * max_kg))
        return round(kg, 1)

    def is_mining_box_visible(self, frame: np.ndarray) -> bool:
        """
        Multi-cue detection for the mining HUD 'ขุดแร่ (อัตโนมัติ)' box:
        1. Hot pink crate icon (R > 170, B > 155, G < 145) at top-left of box
        2. Cyan '[X]' button (B > 160, G > 130, R < 140) at bottom-left of box
        3. Template match of 'mining_header'
        """
        # 1. Pink crate icon (1080p: x=1555..1655, y=325..425)
        px1, py1, px2, py2 = self.scale_roi(1555, 325, 1655, 425)
        pink_roi = frame[py1:py2, px1:px2]
        if pink_roi.size > 0:
            pink_count = int(((pink_roi[:, :, 2] > 170) & (pink_roi[:, :, 0] > 155) & (pink_roi[:, :, 1] < 145)).sum())
            pink_ok = pink_count >= max(8, int(round(18 * self.sx * self.sy)))
        else:
            pink_ok = False

        # 2. Cyan cancel '[X]' button (1080p: x=1555..1655, y=515..585)
        cx1, cy1, cx2, cy2 = self.scale_roi(1555, 515, 1655, 585)
        cyan_roi = frame[cy1:cy2, cx1:cx2]
        if cyan_roi.size > 0:
            cyan_count = int(((cyan_roi[:, :, 0] > 160) & (cyan_roi[:, :, 1] > 130) & (cyan_roi[:, :, 2] < 140)).sum())
            cyan_ok = cyan_count >= max(5, int(round(10 * self.sx * self.sy)))
        else:
            cyan_ok = False

        # One colour alone can be a sign/light in the world behind a closed box:
        # need both colours together, or the box title itself.
        if pink_ok and cyan_ok:
            return True
        hdr = self.match(frame, "mining_header", (1530, 240, 1918, 530), threshold=0.70)
        return hdr.found

    def check_mining_reached_x40(self, frame: np.ndarray) -> bool:
        """
        Checks if the ore counter inside the mining HUD has reached 'x 40'.
        1. Template match against mining_x40 (>= 0.85, tolerant of semi-transparent HUD background)
        2. Confirms digit '4' horizontal crossbar in the middle-lower band of the matched box
           (rejects x10, x20, x30 cleanly without false negatives).
        """
        rx1, ry1, rx2, ry2 = self.scale_roi(1630, 430, 1760, 520)
        num_roi = frame[ry1:ry2, rx1:rx2]
        if num_roi.size == 0:
            return False

        tpl_x40 = self.templates.get("mining_x40")
        if tpl_x40 is None or num_roi.shape[0] < tpl_x40.shape[0] or num_roi.shape[1] < tpl_x40.shape[1]:
            return False

        res = cv2.matchTemplate(num_roi, tpl_x40, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        # 0.66 let 'x 17' through (scored ~0.70); real 'x 40' matches near 1.0.
        if float(max_val) < 0.85:
            return False

        # Inspect only the matched 'x 40' bounding box for digit '4' crossbar
        th, tw = tpl_x40.shape[:2]
        mx, my = max_loc
        matched = num_roi[my:my + th, mx:mx + tw]
        gray = cv2.cvtColor(matched, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 145, 255, cv2.THRESH_BINARY)

        # Digit '4' sits in x=[0.35*tw : 0.78*tw], crossbar at y=[0.48*th : 0.82*th]
        y1 = max(0, int(th * 0.48))
        y2 = min(th, int(th * 0.82))
        x1 = max(0, int(tw * 0.35))
        x2 = min(tw, int(tw * 0.78))
        band = thresh[y1:y2, x1:x2]
        if band.size == 0:
            return False

        min_bar = max(4, int(round(5 * self.sx)))
        pattern = '1' * min_bar
        return any(pattern in ''.join('1' if p > 0 else '0' for p in row) for row in band)

    def detect_ore_process_state(self, frame: np.ndarray) -> str:
        """
        Detects the trunk ore processing/smelting HUD state for ALL ore types:
        - 'PROCESSING': Pink chain icon + purple 'แปรรูปในท้ายรถ' banner are visible
        - 'FINISHED': Pink chain icon is visible, purple banner is gone, and cyan [E] button appears
        - 'NONE': Not on the ore processing HUD
        """
        # 1. Top-left pink/magenta chain icon (1080p: x=1565..1670, y=340..425)
        ix1, iy1, ix2, iy2 = self.scale_roi(1565, 340, 1670, 425)
        icon_roi = frame[iy1:iy2, ix1:ix2]
        if icon_roi.size == 0:
            return "NONE"
        pink_cnt = int(((icon_roi[:, :, 2] > 160) & (icon_roi[:, :, 0] > 100) & (icon_roi[:, :, 1] < 120)).sum())
        if pink_cnt < max(4, int(round(6 * self.sx * self.sy))):
            return "NONE"

        # 2. Purple 'แปรรูปในท้ายรถ' banner (1080p: x=1590..1875, y=400..465)
        px1, py1, px2, py2 = self.scale_roi(1590, 400, 1875, 465)
        purp_roi = frame[py1:py2, px1:px2]
        if purp_roi.size == 0:
            return "NONE"
        b_ch = purp_roi[:, :, 0].astype(np.int16)
        g_ch = purp_roi[:, :, 1].astype(np.int16)
        r_ch = purp_roi[:, :, 2].astype(np.int16)
        purp_cnt = int(((b_ch >= 50) & (r_ch >= 32) & (g_ch <= 65) & ((b_ch - g_ch) >= 16)).sum())

        if purp_cnt >= max(80, int(round(200 * self.sx * self.sy))):
            return "PROCESSING"

        # 3. Purple banner gone -> check cyan [E] prompt at bottom-left of finished HUD (1080p: x=1580..1690, y=580..690)
        if purp_cnt <= max(40, int(round(120 * self.sx * self.sy))):
            ex1, ey1, ex2, ey2 = self.scale_roi(1580, 580, 1690, 690)
            e_roi = frame[ey1:ey2, ex1:ex2]
            if e_roi.size > 0:
                cyan_cnt = int(((e_roi[:, :, 0] > 150) & (e_roi[:, :, 1] > 120) & (e_roi[:, :, 2] < 135)).sum())
                if cyan_cnt >= max(10, int(round(20 * self.sx * self.sy))):
                    return "FINISHED"

        return "NONE"

    def is_pause_map_visible(self, frame: np.ndarray) -> bool:
        """ESC pause menu or big map is open (any part of the map)."""
        def box(x1, y1, x2, y2):
            a, b, c, d = self.scale_roi(x1, y1, x2, y2)
            return frame[b:d, a:c].astype(np.int16)

        # 1. Pause menu: navy tab bar (MAP GAME INFO ...) with the white MAP tab on the left
        bar, tab = box(490, 190, 1680, 212), box(250, 190, 470, 212)
        if bar.size and tab.size:
            navy = ((bar[..., 2] < 45) & (bar[..., 1] < 50) & (bar[..., 0] < 80) & (bar[..., 0] >= bar[..., 2])).mean()
            if navy > 0.6 and (tab > 200).all(-1).mean() > 0.6:
                return True
        # 2. Big map: thin white crosshair in the middle of the screen
        v, h = box(957, 380, 963, 520), box(780, 537, 930, 544)
        side = box(940, 380, 948, 520)
        if v.size and h.size and side.size:
            vw = (v > 190).all(-1).any(1).mean()
            hw = (h > 190).all(-1).any(0).mean()
            sw = (side > 190).all(-1).any(1).mean()
            if vw > 0.4 and hw > 0.4 and sw < 0.2:
                return True
        # 3. Tan desert map paper + sharp black roads
        h, w = frame.shape[:2]
        roi = frame[int(h * 0.28):int(h * 0.79), int(w * 0.21):int(w * 0.78)]
        if roi.size == 0:
            return False
        roi = cv2.resize(roi, (330, 165), interpolation=cv2.INTER_AREA).astype(np.int16)
        b, g, r = roi[:, :, 0], roi[:, :, 1], roi[:, :, 2]
        tan = (r > 150) & (r < 235) & (g > 120) & (g < 200) & (b > 40) & (b < 130) & ((r - b) > 70) & ((r - g) > 12) & ((r - g) < 60)
        blk = (r < 45) & (g < 45) & (b < 45)
        tf, bf = float(tan.mean()), float(blk.mean())
        if tf < 0.30 or not (0.03 <= bf <= 0.30):
            return False
        # roads are drawn sharp: black right next to tan
        near_tan = cv2.dilate(tan.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        return float((blk & near_tan).mean()) >= 0.01

    def is_inventory_full_toast_visible(self, frame: np.ndarray) -> bool:
        """
        Detects either bottom-left full-inventory toast pill above the delivery/vitals bar:
        1. Red/Pink: '(X) <item> เต็มแล้ว ไม่สามารถทำงานได้'
        2. Yellow/Amber: '(!) เกินจำนวนที่ถือได้'
        """
        # The toast sits higher or lower depending on the HUD layout: check both spots.
        for box in ((10, 825, 380, 915), (10, 950, 380, 1012)):
            x1, y1, x2, y2 = self.scale_roi(*box)
            if self._toast_in_roi(frame[y1:y2, x1:x2]):
                return True
        return False

    def _toast_in_roi(self, roi: np.ndarray) -> bool:
        if roi.size == 0:
            return False

        b = roi[:, :, 0].astype(np.int16)
        g = roi[:, :, 1].astype(np.int16)
        r = roi[:, :, 2].astype(np.int16)

        # 1. Dark/tinted pill background (allow red/amber glow inside pill)
        pill_w = min(roi.shape[1], max(40, int(round(200 * self.sx))))
        dark_cnt = int(((r[:, :pill_w] < 95) & (g[:, :pill_w] < 75) & (b[:, :pill_w] < 75)).sum())
        if dark_cnt < int(roi.shape[0] * pill_w * 0.15):
            return False

        icon_w = max(10, int(roi.shape[1] * 0.25))
        ir, ig, ib = r[:, :icon_w], g[:, :icon_w], b[:, :icon_w]

        # Check A: Red (X) + Pink text ('เต็มแล้ว ไม่สามารถทำงานได้')
        red_cnt = int(((ir > 165) & (ig < 95) & (ib < 105)).sum())
        pink_cnt = int(((r > 175) & ((r - g) >= 40) & (b >= 75)).sum())
        if red_cnt >= max(12, int(round(25 * self.sx * self.sy))) and pink_cnt >= max(20, int(round(45 * self.sx * self.sy))):
            return True

        # Check B: Yellow/Amber (!) + Yellow text ('เกินจำนวนที่ถือได้')
        amber_icon_cnt = int(((ir > 170) & (ig > 120) & (ib < 125) & ((ir - ib) >= 65)).sum())
        amber_text_cnt = int(((r > 175) & (g > 130) & (b < 135) & ((r - b) >= 55)).sum())
        if amber_icon_cnt >= max(10, int(round(20 * self.sx * self.sy))) and amber_text_cnt >= max(20, int(round(40 * self.sx * self.sy))):
            return True

        return False

    def read_vitals(self, frame: np.ndarray) -> Tuple[Optional[float], Optional[float]]:
        """
        Reads (food_ratio, stress_ratio) from the bottom-left circular status modals:
        - Food / Hunger (Blue Burger circle): returns fill ratio (0.0 to 1.0) or None
        - Stress (Purple Brain circle): returns fill ratio (0.0 to 1.0) or None
        Both rings fill clockwise starting from the bottom (6 o'clock).
        """
        h, w = frame.shape[:2]
        rx1 = 0
        ry1 = max(0, int(round(self.scale_pt(0, 800)[1])))
        rx2 = min(w, int(round(self.scale_pt(650, 0)[0])))
        ry2 = h
        roi = frame[ry1:ry2, rx1:rx2]
        if roi.size == 0:
            return None, None

        tpl_burger = self.templates.get("icon_burger")
        tpl_brain = self.templates.get("icon_brain")
        if tpl_burger is None or tpl_brain is None:
            return None, None

        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        food_ratio: Optional[float] = None
        stress_ratio: Optional[float] = None

        # 1. Food (Blue Burger)
        if roi.shape[0] >= tpl_burger.shape[0] and roi.shape[1] >= tpl_burger.shape[1]:
            res_b = cv2.matchTemplate(roi, tpl_burger, cv2.TM_CCOEFF_NORMED)
            _, max_b, _, loc_b = cv2.minMaxLoc(res_b)
            if max_b >= 0.70:
                cx = loc_b[0] + tpl_burger.shape[1] / 2.0
                cy = loc_b[1] + tpl_burger.shape[0] / 2.0
                r_in = 11.0 * self.sy
                r_out = 17.5 * self.sy
                pad = int(round(r_out + 3))
                min_x = max(0, int(cx - pad))
                max_x = min(roi.shape[1], int(cx + pad + 1))
                min_y = max(0, int(cy - pad))
                max_y = min(roi.shape[0], int(cy + pad + 1))
                sub_hsv = hsv[min_y:max_y, min_x:max_x]
                Y, X = np.mgrid[min_y:max_y, min_x:max_x]
                D = np.sqrt((X - cx)**2 + (Y - cy)**2)
                ring = (D >= r_in) & (D <= r_out)
                col_b = cv2.inRange(sub_hsv, (85, 40, 140), (110, 255, 255)) | cv2.inRange(sub_hsv, (85, 120, 50), (110, 255, 255))  # bright or strong cyan, not the grey track (ReShade tints it blue)
                dx = X - cx
                dy = Y - cy
                ang_deg = (np.degrees(np.arctan2(-dx, dy)) + 360) % 360
                num_bins = 72
                bins = np.zeros(num_bins, dtype=int)
                total_bins = np.zeros(num_bins, dtype=int)
                ring_pts = np.where(ring)
                for y_i, x_i in zip(ring_pts[0], ring_pts[1]):
                    b = int(ang_deg[y_i, x_i] // (360 / num_bins)) % num_bins
                    total_bins[b] += 1
                    if col_b[y_i, x_i] > 0:
                        bins[b] += 1
                colored_bins = [i for i in range(num_bins) if total_bins[i] > 0 and bins[i] / total_bins[i] >= 0.25]
                food_ratio = len(colored_bins) / num_bins

        # 2. Stress (Purple Brain)
        if roi.shape[0] >= tpl_brain.shape[0] and roi.shape[1] >= tpl_brain.shape[1]:
            res_br = cv2.matchTemplate(roi, tpl_brain, cv2.TM_CCOEFF_NORMED)
            _, max_br, _, loc_br = cv2.minMaxLoc(res_br)
            if max_br >= 0.70:
                cx = loc_br[0] + tpl_brain.shape[1] / 2.0
                cy = loc_br[1] + tpl_brain.shape[0] / 2.0
                r_in = 11.0 * self.sy
                r_out = 17.5 * self.sy
                pad = int(round(r_out + 3))
                min_x = max(0, int(cx - pad))
                max_x = min(roi.shape[1], int(cx + pad + 1))
                min_y = max(0, int(cy - pad))
                max_y = min(roi.shape[0], int(cy + pad + 1))
                sub_hsv = hsv[min_y:max_y, min_x:max_x]
                Y, X = np.mgrid[min_y:max_y, min_x:max_x]
                D = np.sqrt((X - cx)**2 + (Y - cy)**2)
                ring = (D >= r_in) & (D <= r_out)
                col_p = cv2.inRange(sub_hsv, (108, 40, 140), (145, 255, 255)) | cv2.inRange(sub_hsv, (108, 120, 50), (145, 255, 255))  # bright or strong purple, not the grey track
                dx = X - cx
                dy = Y - cy
                ang_deg = (np.degrees(np.arctan2(-dx, dy)) + 360) % 360
                num_bins = 72
                bins = np.zeros(num_bins, dtype=int)
                total_bins = np.zeros(num_bins, dtype=int)
                ring_pts = np.where(ring)
                for y_i, x_i in zip(ring_pts[0], ring_pts[1]):
                    b = int(ang_deg[y_i, x_i] // (360 / num_bins)) % num_bins
                    total_bins[b] += 1
                    if col_p[y_i, x_i] > 0:
                        bins[b] += 1
                colored_bins = [i for i in range(num_bins) if total_bins[i] > 0 and bins[i] / total_bins[i] >= 0.25]
                stress_ratio = len(colored_bins) / num_bins

        return food_ratio, stress_ratio


# ---------------------------------------------------------------------------
# Configuration & Persistence
# ---------------------------------------------------------------------------
APP_DIR = os.path.dirname(os.path.abspath(__file__))
CLOUD_JSON_PATH = os.path.join(APP_DIR, "remote", "cloud.json")
ORE_COUNT_PATH = os.path.join(APP_DIR, "ore_count.json")
ORE_COUNT_CHANNEL_DEFAULT = ""  # #ore-count
ORE_ICONS = {"gold": "🟨", "iron": "⬜", "copper": "🟫", "diamond": "💎"}
NOTIFY_ORE_KEYS = ("diamond", "gold", "copper", "iron")
CONFIG_PATH = os.path.join(APP_DIR, "config.json")
ICON_PATH = os.path.join(APP_DIR, "chrome.ico")
TEMPLATES_DIR = Path(os.path.join(APP_DIR, "templates"))

def send_phone_notification(
    target: str,
    title: str,
    message: str,
    image_bgr: Optional[np.ndarray] = None,
) -> Tuple[bool, str]:
    """Send push notification to Discord Webhook, ntfy.sh topic/URL, or generic webhook."""
    target = (target or "").strip()
    if not target:
        return False, "No Discord Webhook URL or ntfy topic configured."

    try:
        is_discord = "discord.com/api/webhooks/" in target or "discordapp.com/api/webhooks/" in target

        if is_discord:
            payload = {
                "content": f"@everyone **{title}**\n{message}",
                "allowed_mentions": {"parse": ["everyone"]},
            }
            if image_bgr is not None:
                ok_enc, buf = cv2.imencode(".jpg", image_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
                if ok_enc:
                    boundary = f"----AutoFarmBoundary{int(time.time() * 1000)}"
                    body = bytearray()
                    body.extend(f"--{boundary}\r\n".encode("utf-8"))
                    body.extend(b'Content-Disposition: form-data; name="payload_json"\r\n')
                    body.extend(b"Content-Type: application/json\r\n\r\n")
                    body.extend(json.dumps(payload).encode("utf-8"))
                    body.extend(b"\r\n")

                    body.extend(f"--{boundary}\r\n".encode("utf-8"))
                    body.extend(b'Content-Disposition: form-data; name="file"; filename="fivem_screen.jpg"\r\n')
                    body.extend(b"Content-Type: image/jpeg\r\n\r\n")
                    body.extend(buf.tobytes())
                    body.extend(f"\r\n--{boundary}--\r\n".encode("utf-8"))

                    req = urllib.request.Request(
                        target,
                        data=bytes(body),
                        headers={
                            "Content-Type": f"multipart/form-data; boundary={boundary}",
                            "User-Agent": "FiveMAutoFarm/1.0",
                        },
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        return True, f"Discord alert + screenshot sent (HTTP {resp.status})"

            req = urllib.request.Request(
                target,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "FiveMAutoFarm/1.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                return True, f"Discord alert sent (HTTP {resp.status})"

        if target.lower().startswith("ntfy.sh/"):
            target = target[len("ntfy.sh/"):]  # "ntfy.sh/topic" typed without https://
        url = target if (target.startswith("http://") or target.startswith("https://")) else f"https://ntfy.sh/{target}"
        if "ntfy.sh/" in url or not target.startswith("http"):
            ascii_title = title.encode("ascii", "ignore").decode("ascii").strip() or "FiveM Farm Alert"
            req = urllib.request.Request(
                url,
                data=message.encode("utf-8"),
                headers={
                    "Title": ascii_title,
                    "Priority": "urgent",
                    "Tags": "warning,pick",
                    "User-Agent": "FiveMAutoFarm/1.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                return True, f"ntfy alert sent (HTTP {resp.status})"

        payload = {"title": title, "content": f"{title}\n{message}", "message": message}
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "User-Agent": "FiveMAutoFarm/1.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return True, f"Webhook sent (HTTP {resp.status})"
    except Exception as e:
        return False, f"Failed: {e}"


# ---------------------------------------------------------------------------
# Discord bot REST helper (remote control from phone)
# ---------------------------------------------------------------------------
DISCORD_API_BASE = "https://discord.com/api/v10"

DISCORD_HELP_TEXT = (
    "**Farm bot commands**\n"
    "`!status` — status + screenshot\n"
    "`!shot` — screenshot only\n"
    "`!quitgame` — close FiveM\n"
    "`!orecount` — ores in trunk   `!resetore` — reset it to 0\n"
    "`!restart` — restart the bot (load updates)\n"
    "`!start`  `!stop`  `!pause`  `!resume`\n"
    "`!ore gold` / `iron` / `copper` / `all` / `ratio`\n"
    "`!trunk 800` — set trunk size (kg)\n"
    "`!reset` — reset ore counts\n"
    "`!hide`  `!show` — hide/show the app window\n"
    "`!eat on|off`  `!stress on|off`  `!alttab on|off`  `!beep on|off`  `!alerts on|off`\n"
    "`!eat 30` — eat when food <= 30%   `!stress 70` — de-stress when stress >= 70%"
)

WEB_PANEL_HTML = r"""<!doctype html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#09090b">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<title>Farm</title>
<style>
:root{--bg:#09090b;--card:#18181b;--line:#27272a;--mut:#a1a1aa;--txt:#fafafa;--blue:#38bdf8;--green:#22c55e;--red:#ef4444;--amber:#f59e0b;--purple:#c084fc}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none}
html,body{margin:0;background:var(--bg);color:var(--txt);font:16px/1.35 system-ui,-apple-system,"Segoe UI",sans-serif}
body{padding:12px 12px calc(84px + env(safe-area-inset-bottom));overscroll-behavior-y:contain}
.top{display:flex;align-items:center;gap:8px;margin:2px 2px 10px}
.top b{font-size:18px;flex:1}
.dot{width:10px;height:10px;border-radius:50%;background:#52525b}
.dot.ok{background:var(--green)}
.card{background:var(--card);border-radius:16px;padding:14px;margin-bottom:10px}
.card h3{margin:0 0 10px;font-size:12px;color:var(--mut);text-transform:uppercase;letter-spacing:.06em;font-weight:700}
.state{font-size:24px;font-weight:800}
.sub{color:var(--mut);font-size:14px;margin-top:3px;min-height:1.3em}
.kg{font-size:36px;font-weight:800;margin-top:10px;font-variant-numeric:tabular-nums}
.kg small{font-size:18px;color:var(--mut);font-weight:600}
.bar{height:12px;background:var(--line);border-radius:8px;overflow:hidden;margin-top:6px}
.bar>div{height:100%;background:var(--blue);width:0;transition:width .4s}
.stats{display:grid;grid-template-columns:repeat(5,1fr);gap:6px;margin-top:12px;text-align:center}
.stats div{background:var(--bg);border-radius:10px;padding:8px 2px}
.stats b{display:block;font-size:20px;font-variant-numeric:tabular-nums}
.stats span{font-size:12px;color:var(--mut)}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.g3{grid-template-columns:repeat(3,1fr)}
button{font:inherit;border:0;border-radius:14px;min-height:52px;padding:10px 6px;font-weight:700;color:#fff;background:#3f3f46;touch-action:manipulation;cursor:pointer}
button:active{transform:scale(.97);opacity:.8}
button:disabled{opacity:.35}
.big{width:100%;min-height:72px;font-size:22px;border-radius:18px}
.go{background:var(--green)}.no{background:var(--red)}.warn{background:var(--amber);color:#111}.blue{background:#2563eb}
.sel{background:#2563eb;box-shadow:inset 0 0 0 2px #93c5fd}
.row{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:11px 0;border-top:1px solid var(--line);min-height:56px}
.row:first-of-type{border-top:0}
.row .l{flex:1}
.row .l small{display:block;color:var(--mut);font-size:13px}
.sw{position:relative;width:58px;height:34px;flex:none;border-radius:20px;background:#3f3f46;transition:.2s;padding:0;min-height:0}
.sw::after{content:"";position:absolute;top:3px;left:3px;width:28px;height:28px;border-radius:50%;background:#fff;transition:.2s}
.sw.on{background:var(--green)}
.sw.on::after{left:27px}
.pw{font:800 44px/1 ui-monospace,Consolas,monospace;letter-spacing:.25em;text-align:center;margin:6px 0;color:#4b5267}
.pw.got{color:#00f0ff}
.hist{font:14px ui-monospace,Consolas,monospace;background:var(--bg);border-radius:10px;padding:8px;max-height:200px;overflow:auto;white-space:pre-wrap;color:#d4d4d8}
.badge{display:inline-block;padding:4px 10px;border-radius:999px;font-size:13px;font-weight:800;background:var(--line)}
input[type=range]{width:100%;height:40px;accent-color:var(--blue)}
input[type=text],input[type=number],input[type=password]{width:100%;font:inherit;padding:14px;border-radius:12px;border:0;background:var(--line);color:#fff;-webkit-user-select:text;user-select:text}
.shot{width:100%;border-radius:12px;margin-top:10px;display:none}
.tabs{position:fixed;left:0;right:0;bottom:0;display:grid;grid-template-columns:repeat(3,1fr);background:#111113;border-top:1px solid var(--line);padding:6px 6px calc(6px + env(safe-area-inset-bottom));z-index:5}
.tabs button{background:none;min-height:58px;font-size:12px;color:var(--mut);display:flex;flex-direction:column;align-items:center;gap:2px;font-weight:600;border-radius:12px}
.tabs button i{font-style:normal;font-size:22px}
.tabs button.act{color:#fff;background:#27272a}
.page{display:none}.page.act{display:block}
#toast{position:fixed;left:16px;right:16px;bottom:calc(92px + env(safe-area-inset-bottom));background:#fafafa;color:#09090b;font-weight:700;padding:13px;border-radius:14px;text-align:center;opacity:0;transform:translateY(10px);transition:.2s;pointer-events:none;z-index:9}
#toast.show{opacity:1;transform:none}
#login{max-width:360px;margin:40px auto}
#login input{font-size:28px;text-align:center;letter-spacing:.35em}
.shop{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:12px 0;border-top:1px solid var(--line)}
.shop:first-child{border-top:0}
.shop b{font-size:18px}
.shop .r{text-align:right}
.shop .t{font-size:24px;font-weight:800}
.shop small{display:block;color:var(--mut);font-size:13px}
.keys{color:var(--mut);font-size:13px;margin-top:8px}
.offline{background:#7f1d1d;color:#fff;padding:10px;border-radius:12px;margin-bottom:10px;display:none;text-align:center;font-weight:700}
</style></head><body>

<div id="login" class="card" style="display:none">
<h3>Enter PIN</h3>
<div class="sub" style="margin-bottom:10px">The 6 numbers shown in the app (Phone Alert tab).</div>
<input id="pin" type="password" inputmode="numeric" maxlength="6" autocomplete="off">
<button class="big go" style="margin-top:12px" onclick="savePin()">OK</button>
</div>

<div id="app" style="display:none">
<div class="top"><span class="dot" id="link"></span><b>Farm bot</b><span class="badge" id="fivem">FiveM ?</span></div>
<div class="offline" id="offline">No link to PC. Retrying...</div>

<!-- FARM -->
<section class="page act" id="p-farm">
<div class="card">
<div class="state" id="state">...</div><div class="sub" id="step"></div>
<div class="kg" id="kg">? <small>/ ? kg</small></div><div class="bar"><div id="fill"></div></div>
<div class="stats">
<div><b id="cyc">0</b><span>Cycles</span></div>
<div><b id="cu">0</b><span>Copper</span></div>
<div><b id="au">0</b><span>Gold</span></div>
<div><b id="fe">0</b><span>Iron</span></div>
<div><b id="dia">0</b><span>Diamond</span></div>
</div>
</div>
<div class="card">
<button id="farmBtn" class="big go" onclick="farmBtn()">▶ START</button>
<button id="pauseBtn" class="big warn" style="margin-top:8px;display:none" onclick="act('pause',!S.paused)">⏸ PAUSE</button>
</div>
<div class="card"><h3>Ore</h3>
<div class="grid g3">
<button data-mode="gold" onclick="act('mode','gold')">🟨 Gold</button>
<button data-mode="iron" onclick="act('mode','iron')">⬜ Iron</button>
<button data-mode="copper" onclick="act('mode','copper')">🟫 Copper</button>
<button data-mode="cycle" onclick="act('mode','cycle')">🔁 All</button>
<button data-mode="ratio" onclick="act('mode','ratio')">⚖ Ratio</button>
<button data-mode="diamond" onclick="act('mode','diamond')">💎 Diamond</button>
</div></div>
<div class="card"><h3>Trunk size</h3>
<div class="grid g3">
<button onclick="act('trunk',400)">400</button>
<button onclick="act('trunk',800)">800</button>
<button onclick="trunkAsk()">Other…</button>
</div>
<button style="width:100%;margin-top:8px" onclick="if(confirm('Reset counts and trunk to 0?'))act('reset')">↺ Reset counts</button>
<div class="sub" id="trunkOre" style="margin-top:10px"></div>
<button style="width:100%;margin-top:6px" onclick="if(confirm('Reset #ore-count tally to 0?'))act('ore_reset')">↺ Reset Discord ore count</button>
</div>
<div class="card"><h3>Auto</h3>
<div class="row"><div class="l">🍔 Auto eat<small id="foodTxt">Food ?</small></div><button class="sw" data-t="eat"></button></div>
<div class="row"><div class="l">🧘 Auto stress<small id="stressTxt">Stress ?</small></div><button class="sw" data-t="stress"></button></div>
<div class="g2" style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:6px">
<button id="eatAtBtn" onclick="pctAsk('eat_at','Eat when food is at or below (%)',S.eatAt)">🍔 Eat at ≤?%</button>
<button id="stressAtBtn" onclick="pctAsk('stress_at','De-stress when stress is at or above (%)',S.stressAt)">🧘 Fix at ≥?%</button>
</div>
<div class="row"><div class="l">🪟 Background mode<small>Alt-Tab to FiveM at x40, then back</small></div><button class="sw" data-t="alttab"></button></div>
<div class="row"><div class="l">🔊 Beep sounds</div><button class="sw" data-t="beep"></button></div>
<div class="sub" id="vital"></div>
</div>
</section>

<!-- ETHER -->
<section class="page" id="p-ether">
<div class="card">
<div class="state" id="etherState">...</div>
<div class="sub" id="etherSub"></div>
<button id="etherBtn" class="big go" style="margin-top:12px" onclick="act('ether',!S.ether)">Turn ON</button>
</div>
<div class="card"><h3>Stats</h3>
<div class="stats" style="grid-template-columns:repeat(3,1fr);margin-top:0">
<div><b id="hits">0</b><span>Hits</span></div>
<div><b id="fps">0</b><span>FPS</span></div>
<div><b id="leadV">0</b><span>Lead ms</span></div>
</div>
<div class="sub" id="lastHit" style="margin-top:8px"></div>
</div>
<div class="card"><h3>Timing lead (ms)</h3>
<div class="grid g3">
<button onclick="act('lead',S.lead-1)">−1</button>
<button onclick="act('lead',15)">15</button>
<button onclick="act('lead',S.lead+1)">+1</button>
</div>
<input type="range" id="lead" min="0" max="40" step="1" onchange="act('lead',this.value)">
</div>
<div class="card">
<div class="row"><div class="l">Live preview in app</div><button class="sw" data-t="preview"></button></div>
</div>
<div class="card"><h3>🧪 Auto E</h3>
<div class="row"><div class="l">เก็บสารตั้งต้น → press E<small>FiveM must be in front</small></div><button class="sw" data-t="auto_precursor"></button></div>
</div>
</section>

<!-- SAFE -->
<section class="page" id="p-safe">
<div class="card" style="text-align:center">
<h3>Correct password</h3>
<div class="pw" id="pw">- - - -</div>
<span class="badge" id="safeBadge">...</span>
<div class="sub" id="safeTimer" style="margin-top:6px"></div>
</div>
<div class="card">
<button id="safeBtn" class="big go" onclick="act('safe',!S.safe)">Turn ON</button>
<div class="grid" style="margin-top:8px">
<button class="blue" onclick="act('safe_solve')">▶ Solve now</button>
<button onclick="act('safe_type')">⌨ Type password</button>
</div>
<button style="width:100%;margin-top:8px" onclick="if(confirm('Reset safe?'))act('safe_reset')">🔄 Reset</button>
<div class="row" style="margin-top:6px"><div class="l">Press Enter after 4 digits</div><button class="sw" data-t="safe_enter"></button></div>
</div>
<div class="card"><h3>This round</h3><div class="hist" id="hist">—</div></div>
</section>

<!-- SHOP -->
<section class="page" id="p-shop">
<div class="card"><h3>Family shops (ครอบครัว)</h3>
<div id="shops">—</div>
<div class="sub" id="shopSeen" style="margin-top:8px"></div>
</div>
</section>

<!-- MORE -->
<section class="page" id="p-more">
<div class="card"><h3>Screen</h3>
<div class="grid">
<button class="blue" id="shotBtn" onclick="shotToggle()">📸 See screen</button>
<button id="winBtn" onclick="act('window',S.hidden)">Hide app</button>
</div>
<img id="shot" class="shot" onclick="shot()" alt="">
<button class="no" style="width:100%;margin-top:8px" onclick="if(confirm('Close FiveM now? (F8 → quit → Enter)'))act('quit_game')">❌ Close game</button>
<button class="warn" style="width:100%;margin-top:8px" onclick="if(confirm('Restart the bot? Farm/Ether turn off.'))act('restart')">🔄 Restart bot</button>
</div>
<div class="card"><h3>Phone alerts</h3>
<div class="row"><div class="l">Alerts on</div><button class="sw" data-t="notify"></button></div>
<div class="row"><div class="l">When stuck / error</div><button class="sw" data-t="notify_error"></button></div>
<div class="row"><div class="l">When trunk is full</div><button class="sw" data-t="notify_full"></button></div>
<div class="row"><div class="l">When processing done</div><button class="sw" data-t="notify_done"></button></div>
<div class="row"><div class="l">Add screenshot</div><button class="sw" data-t="notify_shot"></button></div>
<div style="margin-top:8px"><input type="text" id="target" placeholder="Discord webhook URL or ntfy topic"></div>
<div class="grid" style="margin-top:8px">
<button onclick="act('notify_target',$('target').value)">💾 Save</button>
<button onclick="act('test_alert')">🔔 Test</button>
</div>
</div>
<div class="card"><h3>Discord control</h3>
<div class="row"><div class="l">Listen for !commands</div><button class="sw" data-t="discord"></button></div>
</div>
<div class="card"><h3>App</h3>
<div class="row"><div class="l">Tray icon</div><button class="sw" data-t="tray"></button></div>
<div class="row"><div class="l">Start hidden</div><button class="sw" data-t="start_hidden"></button></div>
<div class="row"><div class="l">X button hides</div><button class="sw" data-t="close_to_tray"></button></div>
<div class="row"><div class="l">Always on top</div><button class="sw" data-t="topmost"></button></div>
<div class="row"><div class="l">Fullscreen capture (DXGI)</div><button class="sw" data-t="dxgi"></button></div>
<div class="row"><div class="l">Monitor</div>
<div style="display:flex;gap:6px"><button style="min-width:52px" data-mon="1" onclick="act('monitor',1)">1</button><button style="min-width:52px" data-mon="2" onclick="act('monitor',2)">2</button></div></div>
<div class="keys" id="keys"></div>
<button style="width:100%;margin-top:10px" onclick="logout()">Log out (forget PIN)</button>
</div>
</section>
</div>

<nav class="tabs" id="tabs" style="display:none">
<button class="act" data-p="farm"><i>⛏</i>Farm</button>
<button data-p="ether"><i>⚡</i>Ether</button>
<button data-p="more"><i>⚙</i>More</button>
</nav>
<div id="toast"></div>

<script>
let S={t:{}},PIN="",busy=false,editing=false;
const $=id=>document.getElementById(id);
try{PIN=localStorage.getItem("pin")||""}catch(e){}
function toast(m){const e=$("toast");e.textContent=m;e.classList.add("show");clearTimeout(e._t);e._t=setTimeout(()=>e.classList.remove("show"),1800)}
function needPin(){$("app").style.display="none";$("tabs").style.display="none";$("login").style.display="block"}
function savePin(){PIN=$("pin").value.trim();try{localStorage.setItem("pin",PIN)}catch(e){}load()}
function logout(){try{localStorage.removeItem("pin")}catch(e){}PIN="";needPin()}
async function api(path,body){
 const r=await fetch(path,{method:body?"POST":"GET",headers:{"X-Pin":PIN,"Content-Type":"application/json"},body:body?JSON.stringify(body):undefined});
 if(r.status==401){needPin();throw new Error("pin")}
 return r.json();
}
function txt(id,v){const e=$(id);if(e.textContent!==String(v))e.textContent=v}
function draw(s){
 if(!s||s.error)return;S=s;
 $("login").style.display="none";$("app").style.display="block";$("tabs").style.display="grid";
 $("link").classList.add("ok");$("offline").style.display="none";
 txt("fivem",s.fivem?"FiveM ✓":"FiveM ✗");
 txt("state",s.running?(s.paused?"⏸ Paused":"🟢 Farming"):"⚪ Stopped");
 txt("step",s.step||"");
 $("kg").innerHTML=(s.weight==null?"?":s.weight)+" <small>/ "+s.cap+" kg</small>";
 $("fill").style.width=(s.weight==null?0:Math.min(100,s.weight/s.cap*100))+"%";
 if(s.trunkOre){const o=s.trunkOre;txt("trunkOre","In trunk (Discord count): 🟨 "+o.gold+"  ⬜ "+o.iron+"  🟫 "+o.copper+"  💎 "+o.diamond)}
 txt("cyc",s.cycles);txt("cu",s.copper);txt("au",s.gold);txt("fe",s.iron);txt("dia",s.diamond??0);
 const fb=$("farmBtn");fb.textContent=s.running?"■ STOP":"▶ START";fb.className="big "+(s.running?"no":"go");
 const pb=$("pauseBtn");pb.style.display=s.running?"block":"none";pb.textContent=s.paused?"▶ RESUME":"⏸ PAUSE";
 document.querySelectorAll("[data-mode]").forEach(b=>b.classList.toggle("sel",b.dataset.mode==s.mode));
 document.querySelectorAll("[data-t]").forEach(b=>b.classList.toggle("on",!!s.t[b.dataset.t]));
 document.querySelectorAll("[data-mon]").forEach(b=>b.classList.toggle("sel",+b.dataset.mon==s.monitor));
 txt("foodTxt","Food "+(s.food??"?")+"%");txt("stressTxt","Stress "+(s.stressPct??"?")+"%");txt("vital",s.vital||"");txt("eatAtBtn","🍔 Eat at ≤"+(s.eatAt??"?")+"%");txt("stressAtBtn","🧘 Fix at ≥"+(s.stressAt??"?")+"%");
 txt("etherState",s.ether?(s.etherVisible?"🎯 Minigame seen":"🟢 ON — listening"):"⚪ OFF");
 txt("etherSub","PC key: "+s.keys.ether);
 const eb=$("etherBtn");eb.textContent=s.ether?"Turn OFF":"Turn ON";eb.className="big "+(s.ether?"no":"go");
 txt("hits",s.hits);txt("fps",s.fps);txt("leadV",s.lead);txt("lastHit","Last: "+s.lastHit);
 if(document.activeElement!==$("lead"))$("lead").value=s.lead;
 const pw=s.safePw||s.safeGuess;const p=$("pw");p.textContent=pw?pw.split("").join(" "):"- - - -";p.classList.toggle("got",!!s.safePw);
 txt("safeBadge",s.safeBadge||(s.safe?"ON":"OFF"));txt("safeTimer",s.safeTimer||"");
 const sb=$("safeBtn");sb.textContent=s.safe?"🟢 Safe bot ON — tap to turn off":"🔴 Safe bot OFF — tap to turn on";sb.className="big "+(s.safe?"go":"no");
 txt("hist",s.safeHist&&s.safeHist.length?s.safeHist.join("\n"):"—");
 if(!editing)$("target").value=s.notifyTarget||"";
 const wb=$("winBtn");wb.textContent=s.hidden?"👀 Show app":"🙈 Hide app";
 drawShops(s.shops||[]);
 txt("keys","PC keys: Farm "+s.keys.farm+" · Ether "+s.keys.ether+" · Show/Hide"+s.keys.window+". (Change keys on the PC.)");
}
function fmtLeft(l){if(l==null)return"";if(l<600)return Math.floor(l/60)+":"+String(l%60).padStart(2,"0")+" left";return Math.round(l/60)+" min left"}
function drawShops(a){
 const h=a.map(r=>{let t,c,sm="";
  if(r.state=="wait"){t="ready "+r.ready;c="#f472b6";sm=fmtLeft(r.left)}
  else if(r.state=="ready"){t="OPEN";c="var(--blue)";sm="since "+r.ready}
  else{t="—";c="var(--mut)";sm="tap to set"}
  return '<div class="shop" onclick="shopAsk(\''+r.key+'\',\''+r.name+'\')"><b>'+r.name+'</b><div class="r"><div class="t" style="color:'+c+'">'+t+'</div><small>'+sm+'</small></div></div>'}).join("");
 const e=$("shops");if(e.innerHTML!==h)e.innerHTML=h;
 txt("shopSeen","Tap a shop, type time left: 30 = 30 min, 4:51 = 4 min 51 s. Empty = clear. Discord ping 5 min before.");
}
function shopAsk(k,n){const v=prompt("Time left for "+n+"\n30 = 30 min, 4:51 = min:sec\nEmpty = clear","");if(v!==null)act("shop_set",{k:k,t:v})}
async function load(){if(busy)return;try{draw(await api("/api/status"))}catch(e){if(e.message!="pin"){$("link").classList.remove("ok");$("offline").style.display="block"}}}
async function act(a,v){
 if(navigator.vibrate)navigator.vibrate(15);
 busy=true;try{const r=await api("/api/do",{a:a,v:v});toast(r.reply||r.error||"OK");draw(r)}catch(e){if(e.message!="pin")toast("No link to PC")}finally{busy=false}
}
function farmBtn(){if(S.running){if(confirm("Stop farming?"))act("farm",false)}else act("farm",true)}
function pctAsk(a,q,cur){const v=prompt(q,cur);if(v&&+v>=1&&+v<=99)act(a,+v)}
function trunkAsk(){const v=prompt("Trunk size (kg)",S.cap);if(v&&+v>0)act("trunk",+v)}
function shot(){const i=$("shot");i.style.display="block";i.src="/api/shot?pin="+encodeURIComponent(PIN)+"&t="+Date.now();$("shotBtn").textContent="✖ Close screen"}
function shotToggle(){const i=$("shot");if(i.style.display=="block"){i.style.display="none";i.removeAttribute("src");$("shotBtn").textContent="📸 See screen"}else shot()}
document.querySelectorAll("[data-t]").forEach(b=>b.onclick=()=>act(b.dataset.t,!S.t[b.dataset.t]));
$("target").onfocus=()=>editing=true;$("target").onblur=()=>setTimeout(()=>editing=false,500);
document.querySelectorAll("#tabs button").forEach(b=>b.onclick=()=>{
 document.querySelectorAll("#tabs button").forEach(x=>x.classList.toggle("act",x===b));
 document.querySelectorAll(".page").forEach(p=>p.classList.toggle("act",p.id=="p-"+b.dataset.p));
 try{localStorage.setItem("tab",b.dataset.p)}catch(e){}window.scrollTo(0,0)});
try{const t=localStorage.getItem("tab");if(t)document.querySelector('#tabs [data-p="'+t+'"]').click()}catch(e){}
if(PIN)load();else needPin();
setInterval(()=>{if(PIN&&!document.hidden)load()},2000);
document.addEventListener("visibilitychange",()=>{if(!document.hidden&&PIN)load()});
</script></body></html>"""


def discord_api(
    token: str,
    method: str,
    path: str,
    payload: Optional[dict] = None,
    image_bgr: Optional[np.ndarray] = None,
) -> Tuple[int, object]:
    """Call the Discord REST API as a bot. Returns (http_status, parsed_json_or_text)."""
    url = DISCORD_API_BASE + path
    headers = {
        "Authorization": f"Bot {token}",
        "User-Agent": "DiscordBot (https://localhost, 1.0)",
    }
    data: Optional[bytes] = None
    if payload is not None:
        payload = dict(payload)
        payload.setdefault("allowed_mentions", {"parse": []})
    if image_bgr is not None and payload is not None:
        img = image_bgr
        if img.shape[1] > 1280:
            scale = 1280.0 / img.shape[1]
            img = cv2.resize(img, (1280, int(img.shape[0] * scale)), interpolation=cv2.INTER_AREA)
        ok_enc, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        if ok_enc:
            boundary = f"----FarmBot{int(time.time() * 1000)}"
            body = bytearray()
            body.extend(f"--{boundary}\r\n".encode())
            body.extend(b'Content-Disposition: form-data; name="payload_json"\r\nContent-Type: application/json\r\n\r\n')
            body.extend(json.dumps(payload).encode("utf-8"))
            body.extend(f"\r\n--{boundary}\r\n".encode())
            body.extend(b'Content-Disposition: form-data; name="files[0]"; filename="screen.jpg"\r\nContent-Type: image/jpeg\r\n\r\n')
            body.extend(buf.tobytes())
            body.extend(f"\r\n--{boundary}--\r\n".encode())
            data = bytes(body)
            headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    if data is None and payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    for _attempt in range(3):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read().decode("utf-8", "replace")
                try:
                    return resp.status, json.loads(raw) if raw else None
                except ValueError:
                    return resp.status, raw
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            try:
                body_obj: object = json.loads(raw)
            except ValueError:
                body_obj = raw
            if e.code == 429 and isinstance(body_obj, dict):
                time.sleep(min(10.0, float(body_obj.get("retry_after", 2.0))) + 0.2)
                continue
            return e.code, body_obj
        except Exception as e:
            return 0, str(e)
    return 429, "rate limited"


def discord_error_hint(status: int, data: object) -> str:
    if status == 401:
        return "Bad bot token (401). Copy it again from the Developer Portal → Bot → Reset Token."
    if status == 403:
        return "Bot has no access to that channel (403). Invite it to your server and allow View/Send/Attach in the channel."
    if status == 404:
        return "Channel not found (404). Check the Channel ID."
    if status == 0:
        return f"No internet / Discord unreachable: {data}"
    msg = data.get("message") if isinstance(data, dict) else str(data)
    return f"Discord error {status}: {str(msg)[:120]}"


# ---------------------------------------------------------------------------
# Godung 4-Digit Safe Solver Constants & Logic
# ---------------------------------------------------------------------------
SLOT_CENTERS_X_NORM = [0.4517, 0.4849, 0.5181, 0.5513]
INPUT_BOX_X_NORM = [0.4512, 0.4834, 0.5186, 0.5508]
BG_SAMPLE_X_NORM = [0.440, 0.470, 0.500, 0.530, 0.560]
ROW_BG_X_NORM = [0.436, 0.468, 0.501, 0.535, 0.564]
ROW_SLOTS_Y_NORM = [
    (0.5944, 0.6454),
    (0.5370, 0.5880),
    (0.4796, 0.5306),
    (0.4222, 0.4731),
    (0.3648, 0.4157),
]
SAFE_RESET_DURATION_SECONDS = 300


def play_beep_on() -> None:
    def _sound() -> None:
        try:
            winsound.Beep(750, 85)
            winsound.Beep(1200, 120)
        except Exception:
            pass
    threading.Thread(target=_sound, daemon=True).start()


def play_beep_off() -> None:
    def _sound() -> None:
        try:
            winsound.Beep(620, 85)
            winsound.Beep(340, 150)
        except Exception:
            pass
    threading.Thread(target=_sound, daemon=True).start()


# ---------------------------------------------------------------------------
# Central market (ตลาดกลาง) price reader. Frames are read at 1920x1080.
# Windows OCR has no Thai, so items are shown as pictures and the numbers are
# read with the game's own digit shapes (templates/mkt_glyphs.npz).
# ---------------------------------------------------------------------------
MOUSEEVENTF_WHEEL = 0x0800


def mouse_wheel(x: int, y: int, notches: int) -> None:
    """notches < 0 scrolls down."""
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.04)
    for _ in range(abs(notches)):
        d = (120 if notches > 0 else -120) & 0xFFFFFFFF
        ev = INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dx=0, dy=0, mouseData=d, dwFlags=MOUSEEVENTF_WHEEL, time=0, dwExtraInfo=None))
        user32.SendInput(1, ctypes.byref(ev), ctypes.sizeof(INPUT))
        time.sleep(0.03)


class MarketReader:
    QTY_X = (1000, 1125)
    SELL_X = (1130, 1340)
    BUY_X = (1340, 1550)

    def __init__(self) -> None:
        self.ok = False
        try:
            b = np.load(str(TEMPLATES_DIR / "mkt_glyphs.npz"))
            self.XW = b["XW"].reshape(len(b["XW"]), -1)
            self.YW = b["YW"]
            self.XP = b["XP"].reshape(len(b["XP"]), -1)
            self.YP = b["YP"]
            self.ok = True
        except Exception as e:
            logging.warning(f"[MARKET] digit shapes missing: {e}")

    @staticmethod
    def norm(frame: np.ndarray) -> np.ndarray:
        h, w = frame.shape[:2]
        if abs(w - 1920) <= 12 and abs(h - 1080) <= 12:  # cropped screenshot: pad, do not stretch
            frame = cv2.copyMakeBorder(frame[:1080, :1920], 0, max(0, 1080 - h), 0, max(0, 1920 - w), cv2.BORDER_REPLICATE)
        elif w != 1920 or h != 1080:
            frame = cv2.resize(frame, (1920, 1080), interpolation=cv2.INTER_AREA)
        return frame

    @staticmethod
    def rows(f: np.ndarray) -> List[Tuple[int, int]]:
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.int32)
        band = g[:, 700:1500]
        m = band.mean(1)
        sd = band.std(1)
        seps: List[int] = []
        for y in range(215, 945):
            if 35 <= m[y] <= 90 and m[y] - max(m[y - 2], m[y + 2]) > 12 and sd[y] < 12:  # thin line, darker without ReShade
                if not seps or y - seps[-1] > 5:
                    seps.append(y)
        r = [(a, b) for a, b in zip(seps, seps[1:]) if 60 < b - a < 76]
        if seps and seps[-1] + 68 <= 948:
            r.append((seps[-1], seps[-1] + 68))
        return r

    @staticmethod
    def _glyphs_color(f, a, b, x0, x1, top_line=False):
        c = f[a + 4:b - 4, x0:x1].astype(np.float32)
        mx, mn = c.max(2), c.min(2)
        v = np.where((mx - mn > 30) | (mx > 200), mx, 0)  # coloured or bright white; grey Thai text dropped
        if v.max() < 90:
            return []
        v = cv2.resize(v, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        m = (v > max(105, 0.62 * v.max())).astype(np.uint8)
        n, _, st, _ = cv2.connectedComponentsWithStats(m, 8)
        comps = [st[i] for i in range(1, n) if st[i][4] > 20]
        if not comps:
            return []
        comps.sort(key=lambda q: q[1] + q[3] / 2)
        lines = [[comps[0]]]
        for q in comps[1:]:
            if abs((q[1] + q[3] / 2) - (lines[-1][-1][1] + lines[-1][-1][3] / 2)) < 24:
                lines[-1].append(q)
            else:
                lines.append([q])
        line = lines[0] if top_line else max(lines, key=len)
        H = max(q[3] for q in line)
        out = []
        parts = [q for q in sorted(line, key=lambda q: q[0]) if q[3] >= 0.6 * H]
        if len(parts) >= 2:
            rest = sorted(q[3] for q in parts[1:])
            med = rest[len(rest) // 2]
            gap = parts[1][0] - (parts[0][0] + parts[0][2])
            # '$' sticks out above/below the digits, or (faint) is shorter and has a space after it
            if parts[0][3] > 1.08 * med or (parts[0][3] < 0.92 * med and gap > 12):
                parts = parts[1:]
        for q in parts:
            x, y, w, h, _ = q
            k = max(1, int(round(w / (0.78 * h))))
            for j in range(k):
                xa, xb = x + int(round(j * w / k)), x + int(round((j + 1) * w / k))
                g = (m[y:y + h, xa:xb] * 255).astype(np.uint8)
                out.append(cv2.resize(g, (10, 16), interpolation=cv2.INTER_AREA).astype(np.float32) / 255)
        return out

    @staticmethod
    def _glyphs_white(f, a, b, x0, x1):
        mx = f[a + 4:b - 4, x0:x1].max(2)
        mask = (mx > 150).astype(np.uint8)
        n, _, st, _ = cv2.connectedComponentsWithStats(mask, 8)
        comps = [st[i] for i in range(1, n) if st[i][4] >= 4]
        if not comps:
            return []
        H = max(q[3] for q in comps)
        out = []
        for q in sorted(comps, key=lambda q: q[0]):
            x, y, w, h, _ = q
            if h < 0.6 * H:
                continue
            g = (mask[y:y + h, x:x + w] * 255).astype(np.uint8)
            out.append(cv2.resize(g, (10, 16), interpolation=cv2.INTER_AREA).astype(np.float32) / 255)
        return out

    @staticmethod
    def _cls(gs, X, Y) -> Optional[int]:
        s = "".join(str(Y[((X - q.reshape(-1)) ** 2).sum(1).argmin()]) for q in gs).replace("$", "")
        return int(s) if s.isdigit() and len(s) <= 12 else None

    def read(self, frame: np.ndarray) -> List[dict]:
        f = self.norm(frame)
        out = []
        for a, b in self.rows(f):
            icon = f[a + 9:b - 9, 557:606].copy()
            name = f[a + 8:b - 8, 610:905].copy()
            out.append({
                "icon": icon, "name": name,
                "q": self._cls(self._glyphs_white(f, a, b, *self.QTY_X), self.XW, self.YW),
                "s": self._cls(self._glyphs_color(f, a, b, *self.SELL_X, top_line=True), self.XP, self.YP),
                "b": self._cls(self._glyphs_color(f, a, b, *self.BUY_X), self.XP, self.YP),
            })
        return out

    @staticmethod
    def same(r1: dict, r2: dict) -> bool:
        try:
            if (r1["q"], r1["s"], r1["b"]) != (r2["q"], r2["s"], r2["b"]):
                return False
            # same item = (almost) no strongly different pixels; '5' vs '6' in a name is enough to differ
            d = int((np.abs(r1["name"].astype(np.int16) - r2["name"].astype(np.int16)).max(2) > 70).sum())
            d2 = int((np.abs(r1["icon"].astype(np.int16) - r2["icon"].astype(np.int16)).max(2) > 70).sum())
            return d < 12 and d2 < 30
        except Exception:
            return False


def compute_feedback_includes(guess: str, secret: str) -> Tuple[str, str, str, str]:
    res = []
    for i in range(4):
        if guess[i] == secret[i]:
            res.append("BLUE")
        elif guess[i] in secret:
            res.append("WHITE_ARROW")
        else:
            res.append("GRAY")
    return tuple(res)  # type: ignore


def compute_feedback_wordle(guess: str, secret: str) -> Tuple[str, str, str, str]:
    res = ["GRAY"] * 4
    secret_rem = []
    guess_rem = []
    for i in range(4):
        if guess[i] == secret[i]:
            res[i] = "BLUE"
        else:
            secret_rem.append(secret[i])
            guess_rem.append(i)
    counts = Counter(secret_rem)
    for i in guess_rem:
        d = guess[i]
        if counts[d] > 0:
            res[i] = "WHITE_ARROW"
            counts[d] -= 1
    return tuple(res)  # type: ignore


class PuzzleSolver:
    def __init__(self) -> None:
        self.all_codes: List[str] = [f"{i:04d}" for i in range(10000)]
        self.unique_codes: List[str] = [c for c in self.all_codes if len(set(c)) == 4]
        self.reset()

    def reset(self) -> None:
        self.history: List[Tuple[str, Tuple[str, str, str, str]]] = []
        self.candidates_unique: List[str] = list(self.unique_codes)
        self.candidates_all: List[str] = list(self.all_codes)

    def record_turn(self, guess: str, feedback: Tuple[str, str, str, str]) -> None:
        self.history.append((guess, feedback))
        self.candidates_unique = [
            c
            for c in self.candidates_unique
            if compute_feedback_includes(guess, c) == feedback
            or compute_feedback_wordle(guess, c) == feedback
        ]
        self.candidates_all = [
            c
            for c in self.candidates_all
            if compute_feedback_includes(guess, c) == feedback
            or compute_feedback_wordle(guess, c) == feedback
        ]

    def get_active_candidates(self) -> List[str]:
        if self.candidates_unique:
            return self.candidates_unique
        return self.candidates_all

    def next_guess(self) -> str:
        turn_idx = len(self.history)
        if turn_idx == 0:
            return "1234"
        if turn_idx == 1 and self.history[0][0] == "1234":
            fb0 = self.history[0][1]
            hits = sum(1 for f in fb0 if f != "GRAY")
            if hits <= 2:
                return "5678"

        candidates = self.get_active_candidates()
        if not candidates:
            return "9012"
        if len(candidates) <= 2:
            return candidates[0]

        candidate_set = set(candidates)
        search_pool = candidates if len(candidates) <= 600 else candidates[:600]
        best_guess = candidates[0]
        best_score = -1.0
        n_total = len(candidates)

        for g in search_pool:
            buckets = Counter(compute_feedback_includes(g, c) for c in candidates)
            entropy = 0.0
            for count in buckets.values():
                p = count / n_total
                entropy -= p * math.log2(p)
            bonus = (0.05 if g in candidate_set else 0.0) + (0.01 * len(set(g)))
            score = entropy + bonus
            if score > best_score:
                best_score = score
                best_guess = g
        return best_guess


def detect_puzzle_details(
    arr: np.ndarray,
    aspect_mode: str = "16:9",
) -> Tuple[bool, bool, Optional[Tuple[int, int]], List[Tuple[int, int]]]:
    H, W = arr.shape[:2]
    x_off, sx, _ = get_aspect_transform(W, H, aspect_mode)
    eff_w = sx * REF_W
    y_top = int(0.668 * H)
    box_xs = [x_off + int(nx * eff_w) for nx in INPUT_BOX_X_NORM]
    box_colors = [arr[y_top, x].astype(int) for x in box_xs]

    y_bg1 = int(0.750 * H)
    y_bg2 = int(0.785 * H)
    bg_pts_main = [arr[y_bg1, x_off + int(nx * eff_w)].astype(int) for nx in BG_SAMPLE_X_NORM] + [
        arr[y_bg2, x_off + int(nx * eff_w)].astype(int) for nx in BG_SAMPLE_X_NORM
    ]
    panel_bg_dark = sum(1 for c in bg_pts_main if c[0] < 45 and c[1] < 50 and c[2] < 65) >= 7
    navy_boxes = (
        sum(1 for c in box_colors if (c[2] > c[1] >= c[0] - 8) and (12 <= c[2] <= 135)) >= 3
    )

    is_open = panel_bg_dark and navy_boxes
    box1_focused = bool(box_colors[0][0] >= 24 and box_colors[0][2] >= 55)
    box1_xy = (box_xs[0], int(0.687 * H))

    active_rows: List[Tuple[int, int]] = []
    half_w = max(4, int(0.012 * eff_w))

    for y1_n, y2_n in ROW_SLOTS_Y_NORM:
        y1, y2 = int(y1_n * H), int(y2_n * H)
        ym = (y1 + y2) // 2
        bg_pts = [arr[ym, x_off + int(nx * eff_w)].astype(int) for nx in ROW_BG_X_NORM]
        bg_ok = sum(1 for c in bg_pts if c[0] < 48 and c[1] < 52 and c[2] < 68) >= 3
        if not bg_ok:
            break

        bg_b_median = float(np.median([c[2] for c in bg_pts]))
        digits_ok = True
        for cx_n in SLOT_CENTERS_X_NORM:
            cx = x_off + int(cx_n * eff_w)
            patch = arr[y1 : y2 + 1, cx - half_w : cx + half_w + 1]
            max_b = float(patch[:, :, 2].max())
            if max_b < 85 or (max_b - bg_b_median) < 35:
                digits_ok = False
                break
        if not digits_ok:
            break
        active_rows.append((y1, y2))

    active_rows.reverse()
    return (is_open, box1_focused, box1_xy, active_rows)


def classify_row_colors(arr: np.ndarray, y1: int, y2: int, aspect_mode: str = "16:9") -> Tuple[str, str, str, str]:
    H, W = arr.shape[:2]
    x_off, sx, _ = get_aspect_transform(W, H, aspect_mode)
    eff_w = sx * REF_W
    half_w = max(4, int(0.012 * eff_w))
    results: List[str] = []

    for cx_norm in SLOT_CENTERS_X_NORM:
        cx = x_off + int(cx_norm * eff_w)
        patch = arr[y1 : y2 + 1, cx - half_w : cx + half_w + 1].astype(int)
        bright_mask = (patch[:, :, 1] > 170) & (patch[:, :, 2] > 180)
        if not np.any(bright_mask):
            results.append("GRAY")
            continue
        bright_pixels = patch[bright_mask]
        cyan_diff = float(np.mean(bright_pixels[:, 2] - bright_pixels[:, 0]))
        results.append("BLUE" if cyan_diff > 40.0 else "WHITE_ARROW")

    return tuple(results)  # type: ignore


def godung_send_digits(guess: str, press_enter: bool = False, delay: float = 0.06) -> None:
    for ch in guess:
        if "0" <= ch <= "9":
            press_key_scancode(ord(ch), hold_ms=35.0)
            time.sleep(delay)
    if press_enter:
        press_key_scancode(0x0D, hold_ms=40.0)


def format_feedback_badges(fb: Tuple[str, str, str, str]) -> str:
    mapping = {"BLUE": "🔵", "WHITE_ARROW": "↔️", "GRAY": "⬛"}
    return " ".join(mapping.get(x, "?") for x in fb)


DEFAULT_CONFIG = {
    "ether_enabled": True,
    "toggle_vk": 161,  # Right Shift
    "lead_ms": 15.0,
    "monitor": 1,
    "aspect_mode": "16:9",  # "16:9" (or stretched 16:10) vs "16:10" (pillarboxed 1920x1080)
    "fullscreen_dxgi": True,
    "show_preview": True,
    "always_on_top": False,
    "farm_mode": "cycle",  # "cycle", "ratio", "copper", "gold", "iron"
    "farm_toggle_vk": VK_F9,
    "farm_trunk_capacity": 400,
    "auto_eat_enabled": True,
    "auto_stress_enabled": True,
    "vital_cooldown_s": 12.0,
    "auto_switch_enabled": True,
    "sound_alert_enabled": True,
    "notify_enabled": False,
    "notify_target": "",
    "notify_on_error": True,
    "notify_on_full": True,
    "notify_on_process_done": True,
    "notify_screenshot": True,
    "notify_every_cycles": 0,
    "notify_every_diamond": 0,
    "notify_every_gold": 0,
    "notify_every_copper": 0,
    "notify_every_iron": 0,
    "safe_enabled": False,
    "safe_toggle_vk": VK_F7,
    "safe_type_vk": VK_F8,
    "safe_press_enter": False,
}


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    cfg.update(data)
        except Exception:
            pass
    return cfg


def save_config(cfg: dict) -> None:
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Cloud link (Firebase Auth + Realtime Database over plain REST, no extra packages)
# ---------------------------------------------------------------------------
CLOUD_EMAIL_DOMAIN = "farmbot.app"  # usernames become <name>@farmbot.app (must match remote/index.html)


def clean_username(raw: object) -> str:
    return re.sub(r"[^a-z0-9._-]", "", str(raw or "").strip().lower())[:24]


def clean_pc_name(raw: object) -> str:
    """PC name used as this PC's folder in the shared account (a-z 0-9 _ -)."""
    return re.sub(r"[^a-z0-9_-]", "", str(raw or "").strip().lower().replace(" ", "-"))[:24]


def default_pc_name() -> str:
    return clean_pc_name(os.environ.get("COMPUTERNAME", "")) or "pc1"


def load_cloud_settings() -> dict:
    """remote/cloud.json: {apiKey, databaseURL, pageUrl}. Empty dict while it is still the placeholder."""
    try:
        with open(CLOUD_JSON_PATH, "r", encoding="utf-8-sig") as f:
            d = json.load(f)
    except Exception:
        return {}
    if not isinstance(d, dict):
        return {}
    key = str(d.get("apiKey", "")).strip()
    url = str(d.get("databaseURL", "")).strip().rstrip("/")
    if not key or not url or "PASTE" in key.upper() or "PASTE" in url.upper() or not url.startswith("https://"):
        return {}
    d["apiKey"], d["databaseURL"] = key, url
    return d


class CloudAuthError(Exception):
    """Wrong login, auth switched off, or database rules refuse this account."""


class CloudHTTPError(Exception):
    def __init__(self, code: int, msg: str) -> None:
        super().__init__(f"HTTP {code}: {msg}")
        self.code = code
        self.msg = msg


class CloudLink:
    """One signed-in Firebase account. Only ever reads/writes /users/<own uid>/..."""

    def __init__(self, api_key: str, db_url: str) -> None:
        self.api_key = api_key
        self.db_url = db_url.rstrip("/")
        self.id_token = ""
        self.refresh_token = ""
        self.uid = ""
        self.exp = 0.0
        self.prefix = ""  # "bots/<pc>/": several PCs can share one account, each in its own folder

    @staticmethod
    def _request(method: str, url: str, data: object = None, form: bool = False, timeout: float = 15.0) -> object:
        body: Optional[bytes] = None
        headers = {"User-Agent": "FarmBot/1.0"}
        if data is not None:
            if form:
                body = urllib.parse.urlencode(data).encode("utf-8")  # type: ignore[arg-type]
                headers["Content-Type"] = "application/x-www-form-urlencoded"
            else:
                body = json.dumps(data).encode("utf-8")
                headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as e:
            msg = ""
            try:
                j = json.loads(e.read().decode("utf-8", "ignore"))
                err = j.get("error")
                msg = str(err.get("message", "")) if isinstance(err, dict) else str(err or "")
            except Exception:
                pass
            raise CloudHTTPError(e.code, msg) from None
        return json.loads(raw) if raw else None

    @staticmethod
    def _auth_text(msg: str) -> str:
        m = msg.upper()
        if any(k in m for k in ("INVALID_LOGIN_CREDENTIALS", "EMAIL_NOT_FOUND", "INVALID_PASSWORD", "INVALID_EMAIL")):
            return "Wrong username or password. Create the account on the phone page first."
        if "TOO_MANY_ATTEMPTS" in m:
            return "Too many tries. Wait a few minutes, then press Connect."
        if "USER_DISABLED" in m:
            return "This account was disabled in Firebase."
        if "OPERATION_NOT_ALLOWED" in m or "ADMIN_ONLY" in m:
            return "Email/Password sign-in is switched off in Firebase (Authentication > Sign-in method)."
        if "API_KEY" in m or "API KEY" in m:
            return "The apiKey in remote/cloud.json is wrong."
        return f"Sign-in failed ({msg or 'unknown error'})."

    def _store(self, d: dict) -> None:
        self.id_token = str(d.get("idToken") or d.get("id_token") or "")
        self.refresh_token = str(d.get("refreshToken") or d.get("refresh_token") or self.refresh_token)
        self.exp = time.time() + float(d.get("expiresIn") or d.get("expires_in") or 3600)
        if d.get("localId") or d.get("user_id"):
            self.uid = str(d.get("localId") or d.get("user_id"))

    def sign_in(self, username: str, password: str) -> None:
        email = f"{clean_username(username)}@{CLOUD_EMAIL_DOMAIN}"
        try:
            d = self._request(
                "POST",
                f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={self.api_key}",
                {"email": email, "password": password, "returnSecureToken": True},
            )
        except CloudHTTPError as e:
            if e.code in (400, 401, 403):
                raise CloudAuthError(self._auth_text(e.msg)) from None
            raise
        self._store(d)  # type: ignore[arg-type]

    def refresh(self) -> None:
        try:
            d = self._request(
                "POST",
                f"https://securetoken.googleapis.com/v1/token?key={self.api_key}",
                {"grant_type": "refresh_token", "refresh_token": self.refresh_token},
                form=True,
            )
        except CloudHTTPError as e:
            if e.code in (400, 401, 403):
                raise CloudAuthError("Login expired. Press Connect again.") from None
            raise
        self._store(d)  # type: ignore[arg-type]

    def db(self, method: str, path: str, body: object = None, query: str = "") -> object:
        """Read/write /users/<uid>/<path>. GET of a missing path returns None."""
        if time.time() > self.exp - 300:
            self.refresh()
        for attempt in (0, 1):
            url = f"{self.db_url}/users/{self.uid}/{self.prefix}{path}.json?auth={self.id_token}{query}"
            try:
                return self._request(method, url, body)
            except CloudHTTPError as e:
                if e.code == 401 and attempt == 0:
                    self.refresh()  # token may have just expired
                    continue
                if e.code in (401, 403):
                    raise CloudAuthError(
                        "The database refuses this account. Publish remote/database.rules.json in Firebase."
                    ) from None
                raise
        return None


# ---------------------------------------------------------------------------
# Unified 2-in-1 GUI Application
# ---------------------------------------------------------------------------
def compute_ratio_plan(trunk_kg: int) -> Tuple[List[str], Dict[str, int]]:
    """
    Given total trunk weight (1 item = 1 kg, 1 mining batch = 40 items/kg),
    allocates batches in 1:2:4 ratio (Gold=1x, Iron=2x, Copper=4x)
    and returns a sequential list (all Gold, then all Iron, then all Copper).
    """
    total_batches = max(0, int(trunk_kg) // 40)
    if total_batches == 0:
        return [], {"gold": 0, "iron": 0, "copper": 0}

    weights = [("gold", 1), ("iron", 2), ("copper", 4)]
    total_w = 7
    raw = [(ore, (total_batches * w) / total_w) for ore, w in weights]
    counts = {ore: int(val) for ore, val in raw}
    remainder = total_batches - sum(counts.values())
    remainders = sorted(raw, key=lambda item: (item[1] - int(item[1])), reverse=True)
    for i in range(remainder):
        ore = remainders[i % len(remainders)][0]
        counts[ore] += 1

    seq: List[str] = (
        ["gold"] * counts["gold"]
        + ["iron"] * counts["iron"]
        + ["copper"] * counts["copper"]
    )
    return seq, counts


class UnifiedApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.cfg = load_config()

        self.root.title("Google Chrome")
        # Fit the screen: never taller than the usable height (leaves room for the taskbar).
        # Width follows Windows display scaling (125% / 150% laptops have bigger text, so the
        # window must be wider or tab names and the footer get cut off).
        _sw, _sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        try:
            _scale = max(1.0, min(2.0, self.root.winfo_fpixels("1i") / 96.0))
        except Exception:
            _scale = 1.0
        _w = min(int(520 * _scale), _sw - 40)
        _h = max(480, min(int(900 * max(1.0, _scale * 0.9)), _sh - 100))
        self.root.geometry(f"{_w}x{_h}+{max(0, (_sw - _w) // 2)}+{max(0, (_sh - _h) // 2 - 20)}")
        self.root.minsize(min(520, _w), 420)
        self.root.resizable(True, True)
        self.root.configure(bg="#18181B")

        if os.path.exists(ICON_PATH):
            try:
                self.root.iconbitmap(default=ICON_PATH)
            except Exception:
                pass

        self.running = True
        self.binding_mode: Optional[str] = None  # None, "ether", or "farm"

        # --- Ether Minigame State ---
        self.ether_enabled = bool(self.cfg.get("ether_enabled", True))
        self.ether_toggle_vk: int = int(self.cfg.get("toggle_vk", 161))
        self.lead_ms_var = tk.DoubleVar(value=float(self.cfg.get("lead_ms", 15.0)))
        self.preview_var = tk.BooleanVar(value=bool(self.cfg.get("show_preview", True)))
        self.simulating_clip = False

        self.minigame_visible = False
        self.total_hits = 0
        self.last_hit_info = "None yet"
        self.fps_val = 0.0
        self.latest_preview_pil: Optional[Image.Image] = None
        self.preview_photo: Optional[ImageTk.PhotoImage] = None

        # --- Auto Farm State ---
        self.farm_enabled = False
        self.farm_paused = False
        self.farm_toggle_vk: int = int(self.cfg.get("farm_toggle_vk", VK_F9))
        self.farm_mode_var = tk.StringVar(value=str(self.cfg.get("farm_mode", "cycle")))
        self.trunk_capacity = int(self.cfg.get("farm_trunk_capacity", 400))
        self.trunk_weight_input_var = tk.StringVar(value=str(self.trunk_capacity))
        self.ratio_plan, self.ratio_counts = compute_ratio_plan(self.trunk_capacity)
        self.batches_completed = 0
        self.copper_count = 0
        self.gold_count = 0
        self.iron_count = 0
        self.diamond_count = 0
        # Family shop timers: key -> {state, ready_at, seen}
        self.shop_info: Dict[str, dict] = self._load_shop_info()
        self.shop_pinged: Dict[str, float] = {}
        self.cycle_ore_idx = 0
        self.ratio_ore_idx = 0
        self.farm_status_text = "Idle (Press Start or F9)"
        self.trunk_weight_val: Optional[float] = None

        # --- Vitals Auto-Care State ---
        self.auto_eat_var = tk.BooleanVar(value=bool(self.cfg.get("auto_eat_enabled", True)))
        self.auto_stress_var = tk.BooleanVar(value=bool(self.cfg.get("auto_stress_enabled", True)))
        self.vital_cooldown_s = float(self.cfg.get("vital_cooldown_s", 12.0))
        self.vital_eat_thresh = max(1, min(99, int(self.cfg.get("eat_at_pct", 25)))) / 100.0
        self.vital_stress_thresh = max(1, min(99, int(self.cfg.get("stress_at_pct", 75)))) / 100.0
        self.eat_pct_var = tk.StringVar(value=str(round(self.vital_eat_thresh * 100)))
        self.stress_pct_var = tk.StringVar(value=str(round(self.vital_stress_thresh * 100)))
        self.vital_refill_at = max(0, min(9, int(self.cfg.get("vital_refill_at", 1))))
        self.refill_at_var = tk.StringVar(value=str(self.vital_refill_at))
        self.vital_eat_vk = VK_6
        self.vital_stress_vk = VK_7
        self.last_eat_time = 0.0
        self.last_stress_time = 0.0
        # Food (key 6 = ปิ่นโต) / stress (key 7 = ชานมไข่มุก) items in the bag. Count is read from the
        # inventory whenever it is open and lowered by 1 per press in between. None = not known yet.
        self.vital_count: Dict[str, Optional[int]] = {"food": None, "stress": None}
        self.vital_fail: Dict[str, int] = {"food": 0, "stress": 0}  # presses that changed nothing
        self.vital_no_spare: Dict[str, bool] = {"food": False, "stress": False}
        self.vital_alert_t: Dict[str, float] = {"food": 0.0, "stress": 0.0}
        self.live_food_ratio: Optional[float] = None
        self.live_stress_ratio: Optional[float] = None
        self.vital_action_text = "Monitoring active"

        # --- Auto-Switch Focus State ---
        self.auto_switch_var = tk.BooleanVar(value=bool(self.cfg.get("auto_switch_enabled", True)))
        self.sound_alert_var = tk.BooleanVar(value=bool(self.cfg.get("sound_alert_enabled", True)))
        self.bg_capturer = FiveMBackgroundCapturer()
        self.saved_user_hwnd: Optional[int] = None
        self.fivem_detected: bool = False

        # --- Phone Alert State ---
        self.notify_enabled_var = tk.BooleanVar(value=bool(self.cfg.get("notify_enabled", False)))
        self.notify_target_var = tk.StringVar(value=str(self.cfg.get("notify_target", "")))
        self.notify_on_error_var = tk.BooleanVar(value=bool(self.cfg.get("notify_on_error", True)))
        self.notify_on_full_var = tk.BooleanVar(value=bool(self.cfg.get("notify_on_full", True)))
        self.notify_on_process_done_var = tk.BooleanVar(value=bool(self.cfg.get("notify_on_process_done", True)))
        self.notify_screenshot_var = tk.BooleanVar(value=bool(self.cfg.get("notify_screenshot", True)))
        self.notify_every_var = tk.StringVar(value=str(self._notify_every_from(self.cfg.get("notify_every_cycles", 0))))
        self.notify_ore_vars = {
            k: tk.StringVar(value=str(self._notify_every_from(self.cfg.get(f"notify_every_{k}", 0))))
            for k in NOTIFY_ORE_KEYS
        }
        self.consecutive_failures: int = 0

        # --- Discord Remote Control State ---
        self.discord_bot_enabled_var = tk.BooleanVar(value=False)  # Discord control removed from the UI
        self.discord_token_var = tk.StringVar(value=str(self.cfg.get("discord_bot_token", "")))
        self.discord_channel_var = tk.StringVar(value=str(self.cfg.get("discord_channel_id", "")))
        self.discord_owner_var = tk.StringVar(value=str(self.cfg.get("discord_owner_id", "")))
        self.ore_channel_id: str = str(self.cfg.get("discord_ore_channel_id", ORE_COUNT_CHANNEL_DEFAULT)).strip()
        self.trunk_ore: Dict[str, int] = {k: 0 for k in ORE_ICONS}
        try:
            with open(ORE_COUNT_PATH, encoding="utf-8") as fh:
                for k, val in json.load(fh).items():
                    if k in self.trunk_ore:
                        self.trunk_ore[k] = int(val)
        except Exception:
            pass
        self._ore_lock = threading.Lock()
        self.discord_bot_status = "Off" if not self.discord_bot_enabled_var.get() else "Starting..."
        self.web_panel_enabled_var = tk.BooleanVar(value=False)  # same-WiFi phone panel removed (use the Netlify page)
        self.web_panel_port: int = int(self.cfg.get("web_panel_port", 8765))
        if not str(self.cfg.get("web_pin", "")).strip():
            import secrets
            self.cfg["web_pin"] = f"{secrets.randbelow(1_000_000):06d}"
            save_config(self.cfg)
        self.web_pin: str = str(self.cfg["web_pin"]).strip()
        self._web_server = None
        # --- Cloud link (phone from anywhere, own username + password) ---
        self.cloud_enabled: bool = bool(self.cfg.get("cloud_enabled", False))
        self.cloud_user: str = clean_username(self.cfg.get("cloud_user", ""))
        self.cloud_pass: str = str(self.cfg.get("cloud_pass", ""))
        self.cloud_enabled_var = tk.BooleanVar(value=self.cloud_enabled)
        self.cloud_user_var = tk.StringVar(value=self.cloud_user)
        self.cloud_pass_var = tk.StringVar(value=self.cloud_pass)
        # Same account on several PCs: each PC has its own name and shows up on the phone as its own bot
        self.cloud_pc: str = clean_pc_name(self.cfg.get("cloud_pc", "")) or default_pc_name()
        self.cloud_pc_var = tk.StringVar(value=self.cloud_pc)
        self.cloud_status_text: str = "Off"
        self.cloud_status_ok: bool = False
        self.cloud_wake = threading.Event()
        self.cloud_force: bool = False
        self._discord_reset = False
        self._ui_queue: "queue.Queue" = queue.Queue()

        # --- Godung Safe Solver State ---
        self.safe_enabled = bool(self.cfg.get("safe_enabled", False))
        self.safe_toggle_vk: int = int(self.cfg.get("safe_toggle_vk", VK_F7))
        self.safe_type_vk: int = int(self.cfg.get("safe_type_vk", VK_F8))
        self.safe_press_enter_var = tk.BooleanVar(value=bool(self.cfg.get("safe_press_enter", False)))
        self.safe_is_solving = False
        self.safe_correct_password: Optional[str] = None
        self.safe_reset_deadline: Optional[float] = None
        self.safe_last_typed_guess: Optional[str] = None
        self.safe_waiting_for_close = False

        # Shared settings
        self.monitor_var = tk.IntVar(value=int(self.cfg.get("monitor", 1)))
        self.aspect_16_10_var = tk.BooleanVar(value=(str(self.cfg.get("aspect_mode", "16:9")) == "16:10"))
        self.dxgi_var = tk.BooleanVar(value=bool(self.cfg.get("fullscreen_dxgi", True)))
        # User choice: off = never use DXGI (normal screenshots; FiveM must be Borderless)
        self.dxgi_allowed_var = tk.BooleanVar(value=bool(self.cfg.get("dxgi_allowed", True)))
        self.auto_precursor_var = tk.BooleanVar(value=bool(self.cfg.get("auto_precursor", False)))
        self.precursor_presses = 0
        self.dxgi_capturer = DXGICapturer()
        self.topmost_var = tk.BooleanVar(value=bool(self.cfg.get("always_on_top", False)))

        # --- Tray / Hide Window State ---
        self.tray_enabled_var = tk.BooleanVar(value=bool(self.cfg.get("tray_enabled", True)))
        self.start_hidden_var = tk.BooleanVar(value=bool(self.cfg.get("start_hidden", False)))
        self.close_to_tray_var = tk.BooleanVar(value=bool(self.cfg.get("close_to_tray", False)))
        self.tray_toggle_vk: int = int(self.cfg.get("tray_toggle_vk", VK_INSERT)) or VK_INSERT  # no key set -> Insert
        self.tray_icon = None
        self.window_hidden = False
        self._tray_tip_t = 0.0

        # Build UI layout
        self._build_ui()
        self._apply_topmost()
        self._prev_toggle_states = self._snapshot_toggle_states()
        self._refresh_toggle_effects()

        self.root.protocol("WM_DELETE_WINDOW", self._on_window_close)
        if self.tray_enabled_var.get():
            self._start_tray()
        if self.start_hidden_var.get():
            self.root.after(400, self._hide_window)

        # Worker Threads
        self.ether_thread = threading.Thread(target=self._ether_capture_loop, daemon=True)
        self.ether_thread.start()

        self.farm_thread = threading.Thread(target=self._auto_farm_worker, daemon=True)
        self.farm_thread.start()

        self.vital_thread = threading.Thread(target=self._vital_monitor_worker, daemon=True)
        self.vital_thread.start()

        self.discord_thread = threading.Thread(target=self._discord_bot_worker, daemon=True)
        self.discord_thread.start()

        self.precursor_thread = threading.Thread(target=self._precursor_worker, daemon=True)
        self.precursor_thread.start()

        if bool(self.web_panel_enabled_var.get()):
            self._start_web_panel()
        threading.Thread(target=self._cloud_worker, daemon=True).start()

        self._schedule_ui_refresh()

    def _build_ui(self) -> None:
        # Style ttk Notebook for modern dark tabs
        style = ttk.Style()
        style.theme_use("clam")
        # No light outline: the clam theme draws the tab panel border with light/dark/border colors.
        style.configure("Dark.TNotebook", background="#18181B", borderwidth=0,
                        bordercolor="#18181B", lightcolor="#18181B", darkcolor="#18181B")
        style.configure("Dark.Vertical.TScrollbar", background="#3F3F46", troughcolor="#18181B",
                        bordercolor="#18181B", lightcolor="#3F3F46", darkcolor="#3F3F46",
                        arrowcolor="#A1A1AA", gripcount=0)
        style.map("Dark.Vertical.TScrollbar", background=[("active", "#52525B")])
        style.configure(
            "Dark.TNotebook.Tab",
            background="#27272A",
            foreground="#A1A1AA",
            padding=[10, 7],
            font=("Segoe UI", 9, "bold"),
            borderwidth=0,
            bordercolor="#18181B", lightcolor="#27272A", darkcolor="#27272A", focuscolor="#27272A",
        )
        style.map(
            "Dark.TNotebook.Tab",
            background=[("selected", "#09090B"), ("active", "#3F3F46")],
            foreground=[("selected", "#38BDF8"), ("active", "#FFFFFF")],
        )

        self.notebook = ttk.Notebook(self.root, style="Dark.TNotebook")
        self.notebook.pack(fill="both", expand=True, padx=12, pady=(10, 4))

        # Each tab scrolls vertically, so nothing is cut off on small screens.
        self.farm_tab = self._scroll_tab(" ⛏ Ore Farm ")        # Tab 1: Auto Ore Farm
        self.ether_tab = self._scroll_tab(" 🎯 Ether ")          # Tab 2: Ether Minigame
        self.notify_tab = self._scroll_tab(" 🔔 Phone Alert ")   # Tab 3: Phone Alert
        self.dtx_tab = self._scroll_tab(" 💎 Diamond ")          # Move diamonds bag -> open trunk
        self.mkt_tab = self._scroll_tab(" 📈 Market ")           # Central market prices -> phone
        self.settings_tab = self._scroll_tab(" ⚙ Settings ")     # Tab 4: window / capture options

        self._build_farm_tab()
        self._build_ether_tab()
        self._build_notify_tab()
        self._build_autoe_tab()
        self._build_dtx_tab()
        self._build_mkt_tab()
        self._build_global_footer()
        # Re-pack the notebook last so the footer is laid out first and can never be squeezed out.
        self.notebook.pack_forget()
        self.notebook.pack(fill="both", expand=True, padx=12, pady=(10, 4))

    def _scroll_tab(self, text: str) -> tk.Frame:
        """Add a vertically scrollable tab to the notebook; returns the frame to build into."""
        bg = "#18181B"
        outer = tk.Frame(self.notebook, bg=bg)
        canvas = tk.Canvas(outer, bg=bg, highlightthickness=0, bd=0)
        bar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview, style="Dark.Vertical.TScrollbar")
        inner = tk.Frame(canvas, bg=bg)
        win = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")

        def on_inner(_e=None) -> None:
            canvas.configure(scrollregion=canvas.bbox("all"))
            need = inner.winfo_reqheight() > canvas.winfo_height()
            if need and not bar.winfo_ismapped():
                bar.pack(side="right", fill="y")
            elif not need and bar.winfo_ismapped():
                bar.pack_forget()

        inner.bind("<Configure>", on_inner)
        canvas.bind("<Configure>", lambda e: (canvas.itemconfigure(win, width=e.width), on_inner()))

        def wheel(e) -> None:
            if inner.winfo_reqheight() > canvas.winfo_height():
                canvas.yview_scroll(int(-e.delta / 120), "units")

        outer.bind("<Enter>", lambda _e: canvas.bind_all("<MouseWheel>", wheel))
        outer.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))
        self.notebook.add(outer, text=text)
        return inner

    # -----------------------------------------------------------------------
    # TAB 1: Auto Ore Farm UI
    # -----------------------------------------------------------------------
    def _farm_card(self, title: str, pady: Tuple[int, int] = (0, 8), parent: Optional[tk.Frame] = None) -> tk.Frame:
        """Rounded-look card with a small grey title. Returns the inner body frame."""
        card = tk.Frame(parent or self.farm_tab, bg="#232329", highlightthickness=1, highlightbackground="#303038")
        card.pack(fill="x", padx=12, pady=pady)
        if title:
            tk.Label(
                card, text=title.upper(), font=("Segoe UI", 8, "bold"),
                fg="#8B8B96", bg="#232329",
            ).pack(anchor="w", padx=12, pady=(8, 0))
        body = tk.Frame(card, bg="#232329")
        body.pack(fill="x", padx=12, pady=(4, 10))
        return body

    def _build_farm_tab(self) -> None:
        card_bg = "#232329"

        # ---- 1. Status banner (colour changes: green running / amber paused / grey stopped)
        self.farm_status_frame = tk.Frame(self.farm_tab, bg="#232329", highlightthickness=1, highlightbackground="#3F3F46")
        self.farm_status_frame.pack(fill="x", padx=12, pady=(12, 8))

        self.farm_status_dot = tk.Label(
            self.farm_status_frame, text="● STOPPED",
            font=("Segoe UI", 14, "bold"), fg="#A1A1AA", bg="#232329",
        )
        self.farm_status_dot.pack(anchor="w", padx=14, pady=(10, 0))

        self.farm_sub_status_lbl = tk.Label(
            self.farm_status_frame, text=self.farm_status_text,
            font=("Segoe UI", 9), fg="#D4D4D8", bg="#232329",
            wraplength=440, justify="left",
        )
        self.farm_sub_status_lbl.pack(anchor="w", padx=14, pady=(2, 10))

        # ---- 2. One big Start / Stop button + hotkeys
        ctrl = tk.Frame(self.farm_tab, bg="#18181B")
        ctrl.pack(fill="x", padx=12, pady=(0, 8))

        self.farm_toggle_btn = tk.Button(
            ctrl, text="▶  START FARMING",
            font=("Segoe UI", 12, "bold"), bg="#16A34A", fg="#FFFFFF",
            activebackground="#22C55E", activeforeground="#FFFFFF",
            relief="flat", cursor="hand2", pady=10, command=self.toggle_farm,
        )
        self.farm_toggle_btn.pack(fill="x")

        key_row = tk.Frame(ctrl, bg="#18181B")
        key_row.pack(fill="x", pady=(6, 0))
        tk.Label(key_row, text="Start/Stop key:", font=("Segoe UI", 9), fg="#A1A1AA", bg="#18181B").pack(side="left")
        self.farm_key_lbl = tk.Label(
            key_row, text=vk_to_name(self.farm_toggle_vk),
            font=("Segoe UI", 9, "bold"), fg="#38BDF8", bg="#18181B",
        )
        self.farm_key_lbl.pack(side="left", padx=(4, 8))
        self.farm_bind_btn = tk.Button(
            key_row, text="Change Key...", font=("Segoe UI", 8),
            bg="#3F3F46", fg="#FAFAFA", activebackground="#52525B", activeforeground="#FFFFFF",
            relief="flat", cursor="hand2", padx=8, pady=1,
            command=lambda: self.start_key_bind("farm"),
        )
        self.farm_bind_btn.pack(side="left")
        self.farm_hint_lbl = tk.Label(
            key_row, text="F10 pause  ·  F12 stop",
            font=("Segoe UI", 8), fg="#71717A", bg="#18181B",
        )
        self.farm_hint_lbl.pack(side="right")

        # ---- 3. What to farm (big toggle buttons instead of a long radio list)
        ore_body = self._farm_card("What to farm")
        ore_grid = tk.Frame(ore_body, bg=card_bg)
        ore_grid.pack(fill="x")
        opts = [
            ("gold", "🟨 Gold"),
            ("iron", "⬜ Iron"),
            ("copper", "🟫 Copper"),
            ("cycle", "🔄 All (cycle)"),
            ("ratio", "⚖ Ratio 1:2:4"),
            ("diamond", "💎 Diamond"),
        ]
        for i, (mode_val, mode_text) in enumerate(opts):
            rb = tk.Radiobutton(
                ore_grid, text=mode_text, value=mode_val, variable=self.farm_mode_var,
                indicatoron=0, font=("Segoe UI", 9, "bold"),
                fg="#E4E4E7", bg="#303038", selectcolor="#0369A1",
                activebackground="#3F3F46", activeforeground="#FFFFFF",
                relief="flat", bd=0, padx=6, pady=6, cursor="hand2",
                command=self._on_farm_mode_change,
            )
            rb.grid(row=i // 3, column=i % 3, sticky="ew", padx=2, pady=2)
        for c in range(3):
            ore_grid.grid_columnconfigure(c, weight=1, uniform="ore")

        self.ratio_plan_lbl = tk.Label(
            ore_body, text=self._format_ratio_plan_text(),
            font=("Segoe UI", 8), fg="#FBBF24", bg=card_bg,
        )
        if self.farm_mode_var.get() == "ratio":
            self.ratio_plan_lbl.pack(anchor="w", pady=(6, 0))

        # ---- 4. Trunk progress
        trunk_body = self._farm_card("Trunk")

        t_top = tk.Frame(trunk_body, bg=card_bg)
        t_top.pack(fill="x")
        self.trunk_val_lbl = tk.Label(
            t_top, text=f"0 / {self.trunk_capacity} kg",
            font=("Segoe UI", 16, "bold"), fg="#FAFAFA", bg=card_bg,
        )
        self.trunk_val_lbl.pack(side="left")
        self.farm_cur_ore_lbl = tk.Label(
            t_top, text="Target: —", font=("Segoe UI", 9, "bold"), fg="#38BDF8", bg=card_bg,
        )
        self.farm_cur_ore_lbl.pack(side="right", anchor="s", pady=(0, 3))

        style = ttk.Style()
        style.configure(
            "Trunk.Horizontal.TProgressbar",
            troughcolor="#18181B", background="#38BDF8",
            bordercolor="#18181B", lightcolor="#38BDF8", darkcolor="#0EA5E9",
            thickness=14,
        )
        self.trunk_progress = ttk.Progressbar(
            trunk_body, style="Trunk.Horizontal.TProgressbar",
            maximum=self.trunk_capacity, value=0,
        )
        self.trunk_progress.pack(fill="x", pady=(6, 8))

        t_stats = tk.Frame(trunk_body, bg=card_bg)
        t_stats.pack(fill="x")
        self.ores_breakdown_lbl = tk.Label(
            t_stats, text="🟫 Copper: 0   🟨 Gold: 0   ⬜ Iron: 0   💎 Diamond: 0",
            font=("Segoe UI", 9), fg="#D4D4D8", bg=card_bg,
        )
        self.ores_breakdown_lbl.pack(side="left")
        self.farm_batches_lbl = tk.Label(
            t_stats, text="Cycles: 0", font=("Segoe UI", 9), fg="#A1A1AA", bg=card_bg,
        )
        self.farm_batches_lbl.pack(side="right")

        t_bottom = tk.Frame(trunk_body, bg=card_bg)
        t_bottom.pack(fill="x", pady=(8, 0))
        tk.Label(t_bottom, text="Trunk size", font=("Segoe UI", 9), fg="#A1A1AA", bg=card_bg).pack(side="left")
        self.trunk_wt_entry = tk.Entry(
            t_bottom, textvariable=self.trunk_weight_input_var,
            font=("Segoe UI", 10, "bold"), bg="#18181B", fg="#38BDF8",
            insertbackground="#FFFFFF", relief="flat", width=6, justify="center",
        )
        self.trunk_wt_entry.pack(side="left", padx=(6, 2), ipady=3)
        tk.Label(t_bottom, text="kg", font=("Segoe UI", 9), fg="#A1A1AA", bg=card_bg).pack(side="left")
        self.trunk_wt_entry.bind("<Return>", self._on_trunk_weight_apply)
        self.trunk_wt_entry.bind("<FocusOut>", self._on_trunk_weight_apply)
        tk.Button(
            t_bottom, text="Save", font=("Segoe UI", 8, "bold"),
            bg="#0284C7", fg="#FFFFFF", activebackground="#0369A1", activeforeground="#FFFFFF",
            relief="flat", cursor="hand2", padx=10, pady=1,
            command=self._on_trunk_weight_apply,
        ).pack(side="left", padx=(6, 0))
        self.reset_btn = tk.Button(
            t_bottom, text="↺ Reset counts", font=("Segoe UI", 8, "bold"),
            bg="#3F3F46", fg="#F87171", activebackground="#52525B", activeforeground="#EF4444",
            relief="flat", cursor="hand2", padx=8, pady=1,
            command=self.reset_ore_count,
        )
        self.reset_btn.pack(side="right")

        # ---- 5. Auto food / stress
        vit_body = self._farm_card("Auto food & stress")

        def _vital_row(var: tk.BooleanVar, color: str, pct_var: tk.StringVar, word: str) -> Tuple[tk.Checkbutton, tk.Label]:
            row = tk.Frame(vit_body, bg=card_bg)
            row.pack(fill="x", pady=1)
            chk = tk.Checkbutton(
                row, text="", variable=var, font=("Segoe UI", 9, "bold"),
                fg=color, bg=card_bg, selectcolor="#18181B",
                activebackground=card_bg, activeforeground="#FFFFFF",
                cursor="hand2", command=self._on_settings_change,
            )
            chk.pack(side="left")
            live = tk.Label(row, text="Waiting...", font=("Segoe UI", 9, "bold"), fg=color, bg=card_bg)
            live.pack(side="right")
            tk.Label(row, text="%", font=("Segoe UI", 9), fg="#A1A1AA", bg=card_bg).pack(side="right", padx=(0, 10))
            ent = tk.Entry(
                row, textvariable=pct_var, width=3, justify="center", font=("Segoe UI", 9, "bold"),
                bg="#18181B", fg="#FFFFFF", insertbackground="#FFFFFF", relief="flat",
            )
            ent.pack(side="right", ipady=2)
            ent.bind("<Return>", self._on_vital_pct_entry)
            ent.bind("<FocusOut>", self._on_vital_pct_entry)
            tk.Label(row, text=word, font=("Segoe UI", 8), fg="#A1A1AA", bg=card_bg).pack(side="right", padx=(0, 4))
            return chk, live

        self.chk_eat, self.live_food_lbl = _vital_row(self.auto_eat_var, "#38BDF8", self.eat_pct_var, "eat at ≤")
        self.chk_stress, self.live_stress_lbl = _vital_row(self.auto_stress_var, "#C084FC", self.stress_pct_var, "fix at ≥")
        rf_row = tk.Frame(vit_body, bg=card_bg)
        rf_row.pack(fill="x", pady=(4, 1))
        tk.Label(rf_row, text="🍱 Refill from trunk when ≤", font=("Segoe UI", 9),
                 fg="#E4E4E7", bg=card_bg).pack(side="left")
        rf_ent = tk.Entry(
            rf_row, textvariable=self.refill_at_var, width=3, justify="center", font=("Segoe UI", 9, "bold"),
            bg="#18181B", fg="#FFFFFF", insertbackground="#FFFFFF", relief="flat",
        )
        rf_ent.pack(side="left", padx=4, ipady=2)
        tk.Label(rf_row, text="left in bag", font=("Segoe UI", 9), fg="#A1A1AA", bg=card_bg).pack(side="left")
        rf_ent.bind("<Return>", lambda _e: self.set_refill_at(self.refill_at_var.get()))
        rf_ent.bind("<FocusOut>", lambda _e: self.set_refill_at(self.refill_at_var.get()))
        self.vital_action_lbl = tk.Label(
            vit_body, text=self.vital_action_text, font=("Segoe UI", 8),
            fg="#71717A", bg=card_bg, wraplength=440, justify="left",
        )
        self.vital_action_lbl.pack(anchor="w", pady=(4, 0))

        # ---- 6. Background mode (Alt-Tab)
        bg_body = self._farm_card("Background mode")
        sw_row = tk.Frame(bg_body, bg=card_bg)
        sw_row.pack(fill="x")
        self.chk_autoswitch = tk.Checkbutton(
            sw_row, text="", variable=self.auto_switch_var, font=("Segoe UI", 9, "bold"),
            fg="#4ADE80", bg=card_bg, selectcolor="#18181B",
            activebackground=card_bg, activeforeground="#FFFFFF",
            cursor="hand2", command=self._on_settings_change,
        )
        self.chk_autoswitch.pack(side="left")
        self.fivem_status_lbl = tk.Label(
            sw_row, text="Looking for FiveM...", font=("Segoe UI", 8, "bold"), fg="#38BDF8", bg=card_bg,
        )
        self.fivem_status_lbl.pack(side="right")

        self.chk_soundalert = tk.Checkbutton(
            bg_body, text="", variable=self.sound_alert_var, font=("Segoe UI", 9),
            fg="#4ADE80", bg=card_bg, selectcolor="#18181B",
            activebackground=card_bg, activeforeground="#FFFFFF",
            cursor="hand2", command=self._on_settings_change,
        )
        self.chk_soundalert.pack(anchor="w")
        tk.Label(
            bg_body,
            text="Watch videos or chat while it mines. At x40 it jumps to FiveM, stores the ore, then jumps back.",
            font=("Segoe UI", 8), fg="#71717A", bg=card_bg, wraplength=440, justify="left",
        ).pack(anchor="w", pady=(2, 0))

    # -----------------------------------------------------------------------
    # TAB 2: Ether Minigame UI
    # -----------------------------------------------------------------------
    def _build_ether_tab(self) -> None:
        # Status Card
        self.ether_status_frame = tk.Frame(self.ether_tab, bg="#0F291E", highlightthickness=1, highlightbackground="#22C55E")
        self.ether_status_frame.pack(fill="x", padx=12, pady=(10, 6))

        self.ether_status_dot = tk.Label(
            self.ether_status_frame,
            text="● MINIGAME MACRO ON — LISTENING",
            font=("Segoe UI", 12, "bold"),
            fg="#4ADE80",
            bg="#0F291E",
        )
        self.ether_status_dot.pack(anchor="w", padx=12, pady=(8, 2))

        self.ether_sub_status_lbl = tk.Label(
            self.ether_status_frame,
            text=f"Press [{vk_to_name(self.ether_toggle_vk)}] anytime in-game to toggle",
            font=("Segoe UI", 9),
            fg="#A1A1AA",
            bg="#0F291E",
        )
        self.ether_sub_status_lbl.pack(anchor="w", padx=12, pady=(0, 8))

        # Toggle Button + Shortcut Row
        ctrl_frame = tk.Frame(self.ether_tab, bg="#18181B")
        ctrl_frame.pack(fill="x", padx=12, pady=6)

        self.ether_toggle_btn = tk.Button(
            ctrl_frame,
            text="Turn OFF",
            font=("Segoe UI", 10, "bold"),
            bg="#27272A",
            fg="#FAFAFA",
            activebackground="#3F3F46",
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            width=14,
            pady=8,
            command=self.toggle_ether,
        )
        self.ether_toggle_btn.pack(side="left", padx=(0, 8))

        bind_box = tk.Frame(ctrl_frame, bg="#27272A", padx=10, pady=4)
        bind_box.pack(side="left", fill="both", expand=True)

        tk.Label(bind_box, text="Toggle Shortcut Key:", font=("Segoe UI", 8), fg="#A1A1AA", bg="#27272A").pack(anchor="w")
        b_inner = tk.Frame(bind_box, bg="#27272A")
        b_inner.pack(fill="x", pady=(2, 0))

        self.ether_key_lbl = tk.Label(b_inner, text=vk_to_name(self.ether_toggle_vk), font=("Segoe UI", 10, "bold"), fg="#38BDF8", bg="#27272A")
        self.ether_key_lbl.pack(side="left")

        self.ether_bind_btn = tk.Button(
            b_inner,
            text="Change Key...",
            font=("Segoe UI", 8),
            bg="#3F3F46",
            fg="#FAFAFA",
            activebackground="#52525B",
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            padx=8,
            pady=2,
            command=lambda: self.start_key_bind("ether"),
        )
        self.ether_bind_btn.pack(side="right")

        # Stats Bar
        stats_frame = tk.Frame(self.ether_tab, bg="#27272A", padx=12, pady=6)
        stats_frame.pack(fill="x", padx=12, pady=4)

        self.hits_lbl = tk.Label(stats_frame, text="Hits: 0", font=("Segoe UI", 9, "bold"), fg="#FAFAFA", bg="#27272A")
        self.hits_lbl.pack(side="left")

        self.last_hit_lbl = tk.Label(stats_frame, text="Last: —", font=("Segoe UI", 9), fg="#A1A1AA", bg="#27272A")
        self.last_hit_lbl.pack(side="left", padx=14)

        self.fps_lbl = tk.Label(stats_frame, text="0 FPS", font=("Segoe UI", 9), fg="#71717A", bg="#27272A")
        self.fps_lbl.pack(side="right")

        # Settings: Lead Slider
        settings_frame = tk.Frame(self.ether_tab, bg="#27272A", padx=12, pady=8)
        settings_frame.pack(fill="x", padx=12, pady=4)

        lead_top = tk.Frame(settings_frame, bg="#27272A")
        lead_top.pack(fill="x")
        tk.Label(lead_top, text="Timing Lead Compensation:", font=("Segoe UI", 9), fg="#D4D4D8", bg="#27272A").pack(side="left")
        self.lead_val_lbl = tk.Label(lead_top, text=f"{self.lead_ms_var.get():.0f} ms", font=("Segoe UI", 9, "bold"), fg="#38BDF8", bg="#27272A")
        self.lead_val_lbl.pack(side="right")

        self.lead_scale = tk.Scale(
            settings_frame,
            from_=0,
            to=40,
            resolution=1,
            orient="horizontal",
            variable=self.lead_ms_var,
            showvalue=False,
            bg="#27272A",
            fg="#FAFAFA",
            troughcolor="#18181B",
            highlightthickness=0,
            bd=0,
            command=self._on_settings_change,
        )
        self.lead_scale.pack(fill="x", pady=(2, 4))

        # Live ROI Preview Box
        preview_card = tk.Frame(self.ether_tab, bg="#09090B", height=76, highlightthickness=1, highlightbackground="#27272A")
        preview_card.pack(fill="x", padx=12, pady=5)
        preview_card.pack_propagate(False)

        self.preview_canvas = tk.Label(preview_card, text="Minigame ROI Preview", font=("Segoe UI", 9), fg="#52525B", bg="#09090B")
        self.preview_canvas.pack(expand=True, fill="both")

        # Clip Test Button
        test_frame = tk.Frame(self.ether_tab, bg="#18181B")
        test_frame.pack(fill="x", padx=12, pady=(2, 4))

        self.test_btn = tk.Button(
            test_frame,
            text="▶ Test on 'real clip.mp4'",
            font=("Segoe UI", 8),
            bg="#27272A",
            fg="#E4E4E7",
            activebackground="#3F3F46",
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            padx=10,
            pady=4,
            command=self.start_clip_simulation,
        )
        self.test_btn.pack(side="left")

    # -----------------------------------------------------------------------
    # TAB 3: Godung 4-Digit Safe Solver UI & Workers
    # -----------------------------------------------------------------------
    def _build_safe_tab(self) -> None:
        hdr = tk.Frame(self.safe_tab, bg="#18181B")
        hdr.pack(fill="x", padx=14, pady=(10, 4))

        tk.Label(
            hdr,
            text="🔐 GODUNG SAFE SOLVER v2.1",
            font=("Segoe UI", 11, "bold"),
            fg="#FAFAFA",
            bg="#18181B",
        ).pack(side="left")

        self.safe_status_badge = tk.Label(
            hdr,
            text="ON (ACTIVE)" if self.safe_enabled else "OFF (PAUSED)",
            font=("Segoe UI", 9, "bold"),
            fg="#2ed573" if self.safe_enabled else "#ff4757",
            bg="#14291f" if self.safe_enabled else "#2b161b",
            padx=8,
            pady=2,
        )
        self.safe_status_badge.pack(side="right")

        # Saved Password Card
        pw_card = tk.Frame(
            self.safe_tab,
            bg="#161925",
            highlightbackground="#262b3d",
            highlightthickness=1,
        )
        pw_card.pack(fill="x", padx=14, pady=6)

        tk.Label(
            pw_card,
            text="CORRECT PASSWORD (BACK SAFE)",
            font=("Segoe UI", 8, "bold"),
            fg="#8b93a7",
            bg="#161925",
        ).pack(pady=(8, 2))

        self.safe_password_label = tk.Label(
            pw_card,
            text="- - - -",
            font=("Consolas", 30, "bold"),
            fg="#4b5267",
            bg="#161925",
        )
        self.safe_password_label.pack(pady=(0, 2))

        self.safe_timer_label = tk.Label(
            pw_card,
            text="Auto-types numbers when puzzle opens",
            font=("Segoe UI", 8),
            fg="#8b93a7",
            bg="#161925",
        )
        self.safe_timer_label.pack(pady=(0, 8))

        # Toggle ON/OFF & Keybind Row
        tog_frame = tk.Frame(
            self.safe_tab,
            bg="#27272A",
            highlightbackground="#3F3F46",
            highlightthickness=1,
        )
        tog_frame.pack(fill="x", padx=14, pady=4)

        self.safe_toggle_btn = tk.Button(
            tog_frame,
            text=f"🟢 BOT IS ON  [{vk_to_name(self.safe_toggle_vk)}]" if self.safe_enabled else f"🔴 BOT IS OFF [{vk_to_name(self.safe_toggle_vk)}]",
            font=("Segoe UI", 9, "bold"),
            fg="#0b0d14" if self.safe_enabled else "#ffffff",
            bg="#2ed573" if self.safe_enabled else "#ff4757",
            activebackground="#26b962" if self.safe_enabled else "#e03a48",
            relief="flat",
            cursor="hand2",
            command=self.toggle_safe_bot,
            pady=6,
        )
        self.safe_toggle_btn.pack(side="left", fill="x", expand=True, padx=(6, 4), pady=6)

        self.safe_bind_toggle_btn = tk.Button(
            tog_frame,
            text="⚙ Set Key",
            font=("Segoe UI", 8, "bold"),
            fg="#38BDF8",
            bg="#18181B",
            activebackground="#3F3F46",
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            command=lambda: self.start_key_bind("safe_toggle"),
            padx=10,
            pady=6,
        )
        self.safe_bind_toggle_btn.pack(side="right", padx=(0, 6), pady=6)

        # Solve & Type Password Row
        act_frame = tk.Frame(self.safe_tab, bg="#18181B")
        act_frame.pack(fill="x", padx=14, pady=4)

        self.safe_solve_btn = tk.Button(
            act_frame,
            text="▶ Solve Open Puzzle Now",
            font=("Segoe UI", 9, "bold"),
            fg="#0b0d14",
            bg="#00e5ff",
            activebackground="#00b8cc",
            relief="flat",
            cursor="hand2",
            command=self.trigger_safe_solve,
            pady=6,
        )
        self.safe_solve_btn.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.safe_type_btn = tk.Button(
            act_frame,
            text=f"⌨ Type Safe ({vk_to_name(self.safe_type_vk)})",
            font=("Segoe UI", 9, "bold"),
            fg="#ffffff",
            bg="#252a3d",
            activebackground="#323850",
            relief="flat",
            cursor="hand2",
            command=self.trigger_safe_type_password,
            pady=6,
        )
        self.safe_type_btn.pack(side="left", fill="x", expand=True, padx=(4, 4))

        self.safe_bind_type_btn = tk.Button(
            act_frame,
            text="⚙",
            font=("Segoe UI", 9, "bold"),
            fg="#38BDF8",
            bg="#27272A",
            activebackground="#3F3F46",
            relief="flat",
            cursor="hand2",
            command=lambda: self.start_key_bind("safe_type"),
            padx=8,
            pady=6,
        )
        self.safe_bind_type_btn.pack(side="right")

        # Copy & Reset Row
        sub_frame = tk.Frame(self.safe_tab, bg="#18181B")
        sub_frame.pack(fill="x", padx=14, pady=4)

        tk.Button(
            sub_frame,
            text="📋 Copy Password",
            font=("Segoe UI", 8, "bold"),
            fg="#d0d6e2",
            bg="#27272A",
            activebackground="#3F3F46",
            relief="flat",
            cursor="hand2",
            command=self.copy_safe_password,
            pady=5,
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))

        tk.Button(
            sub_frame,
            text="🔄 Reset Now",
            font=("Segoe UI", 8, "bold"),
            fg="#ff6b81",
            bg="#27272A",
            activebackground="#3F3F46",
            relief="flat",
            cursor="hand2",
            command=self.reset_safe_state,
            pady=5,
        ).pack(side="left", fill="x", expand=True, padx=(4, 0))

        # Guess History Listbox
        hist_frame = tk.Frame(
            self.safe_tab,
            bg="#161925",
            highlightbackground="#262b3d",
            highlightthickness=1,
        )
        hist_frame.pack(fill="both", expand=True, padx=14, pady=6)

        tk.Label(
            hist_frame,
            text="CURRENT ROUND ATTEMPTS",
            font=("Segoe UI", 8, "bold"),
            fg="#8b93a7",
            bg="#161925",
            anchor="w",
        ).pack(fill="x", padx=10, pady=(8, 4))

        self.safe_history_listbox = tk.Listbox(
            hist_frame,
            font=("Consolas", 10),
            fg="#e1e6f0",
            bg="#11131d",
            selectbackground="#252a3d",
            relief="flat",
            highlightthickness=0,
            height=8,
        )
        self.safe_history_listbox.pack(fill="both", expand=True, padx=10, pady=(0, 8))

        # Safe Solver Options Row
        opt_row = tk.Frame(self.safe_tab, bg="#18181B")
        opt_row.pack(fill="x", padx=14, pady=(0, 6))

        tk.Checkbutton(
            opt_row,
            text="Press Enter after 4 digits",
            variable=self.safe_press_enter_var,
            font=("Segoe UI", 8),
            fg="#A1A1AA",
            bg="#18181B",
            selectcolor="#09090B",
            activebackground="#18181B",
            activeforeground="#FFFFFF",
            command=self._on_settings_change,
        ).pack(side="left")

    def _safe_set_status(self, text: str, fg: str = "#00f0ff") -> None:
        if hasattr(self, "safe_status_badge"):
            self.root.after(0, lambda: self.safe_status_badge.configure(text=text, fg=fg))

    def _safe_log_history(self, line: str) -> None:
        if hasattr(self, "safe_history_listbox"):
            def _append() -> None:
                self.safe_history_listbox.insert(tk.END, line)
                self.safe_history_listbox.yview(tk.END)
            self.root.after(0, _append)

    def _safe_clear_history(self) -> None:
        if hasattr(self, "safe_history_listbox"):
            self.root.after(0, lambda: self.safe_history_listbox.delete(0, tk.END))

    def _refresh_safe_toggle_ui(self) -> None:
        if not hasattr(self, "safe_toggle_btn"):
            return
        self.safe_bind_toggle_btn.configure(text="⚙ Set Key", fg="#38BDF8")
        self.safe_bind_type_btn.configure(text="⚙", fg="#38BDF8")
        self.safe_type_btn.configure(text=f"⌨ Type Safe ({vk_to_name(self.safe_type_vk)})")
        if self.safe_enabled:
            self.safe_toggle_btn.configure(
                text=f"🟢 BOT IS ON  [{vk_to_name(self.safe_toggle_vk)}]",
                bg="#2ed573",
                fg="#0b0d14",
                activebackground="#26b962",
            )
            self.safe_status_badge.configure(text="ON (ACTIVE)", fg="#2ed573", bg="#14291f")
        else:
            self.safe_toggle_btn.configure(
                text=f"🔴 BOT IS OFF [{vk_to_name(self.safe_toggle_vk)}]",
                bg="#ff4757",
                fg="#ffffff",
                activebackground="#e03a48",
            )
            self.safe_status_badge.configure(text="OFF (PAUSED)", fg="#ff4757", bg="#2b161b")

    def toggle_safe_bot(self) -> None:
        if self.binding_mode:
            return
        self.safe_enabled = not self.safe_enabled
        if self.safe_enabled:
            self.safe_waiting_for_close = False
            play_beep_on()
        else:
            play_beep_off()
        self._on_settings_change()
        self.root.after(0, self._refresh_safe_toggle_ui)

    def _set_safe_correct_password(self, password: str) -> None:
        self.safe_correct_password = password
        self.safe_reset_deadline = time.time() + SAFE_RESET_DURATION_SECONDS
        spaced = " ".join(password)

        def _update() -> None:
            self.safe_password_label.configure(text=spaced, fg="#00f0ff")
            self.safe_status_badge.configure(text="UNLOCKED", fg="#2ed573")

        self.root.after(0, _update)

    def reset_safe_state(self) -> None:
        self.safe_correct_password = None
        self.safe_reset_deadline = None
        self.safe_last_typed_guess = None
        self.safe_waiting_for_close = False
        if hasattr(self, "safe_password_label"):
            self.safe_password_label.configure(text="- - - -", fg="#4b5267")
            self.safe_timer_label.configure(text="Auto-types numbers when puzzle opens", fg="#8b93a7")
            self._refresh_safe_toggle_ui()
            self.safe_history_listbox.delete(0, tk.END)

    def copy_safe_password(self) -> None:
        pw = self.safe_correct_password or self.safe_last_typed_guess
        if not pw:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(pw)
        self._safe_set_status("COPIED!", "#2ed573")

    def trigger_safe_type_password(self) -> None:
        pw = self.safe_correct_password or self.safe_last_typed_guess
        if not pw or self.safe_is_solving:
            return

        def _worker() -> None:
            self._safe_set_status(f"TYPING {pw}", "#ffa502")
            godung_send_digits(
                pw,
                press_enter=bool(self.safe_press_enter_var.get()),
                delay=0.06,
            )
            self._safe_set_status("UNLOCKED", "#2ed573")

        threading.Thread(target=_worker, daemon=True).start()

    def trigger_safe_solve(self) -> None:
        if self.safe_is_solving:
            return
        if not self.safe_enabled:
            self.safe_enabled = True
            self._on_settings_change()
            self.root.after(0, self._refresh_safe_toggle_ui)
        self.safe_waiting_for_close = False
        threading.Thread(target=self._safe_solve_worker, daemon=True).start()

    def _grab_safe_rgb(self, sct: mss.mss) -> np.ndarray:
        mon_idx = min(max(1, int(self.monitor_var.get())), len(sct.monitors) - 1)
        if self._dxgi_ok():
            dx_frame = self.dxgi_capturer.get_frame(max(0, mon_idx - 1))
            if dx_frame is not None:
                return cv2.cvtColor(dx_frame, cv2.COLOR_BGR2RGB)
        mon = sct.monitors[mon_idx]
        sct_img = sct.grab(mon)
        img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
        return np.array(img)

    def _safe_watcher_worker(self) -> None:
        mss_cls = getattr(mss, "MSS", mss.mss)
        with mss_cls() as sct:
            while self.running:
                time.sleep(0.20)
                if not self.safe_enabled or self.safe_is_solving or self.binding_mode:
                    continue
                try:
                    frame = self._grab_safe_rgb(sct)
                    am = "16:10" if bool(self.aspect_16_10_var.get()) else "16:9"
                    is_open, _, _, rows = detect_puzzle_details(frame, aspect_mode=am)
                    if not is_open:
                        self.safe_waiting_for_close = False
                        continue

                    if is_open and not self.safe_waiting_for_close and len(rows) == 0:
                        self.safe_waiting_for_close = True
                        time.sleep(0.14)
                        if self.safe_enabled:
                            self._safe_solve_worker()
                except Exception as e:
                    self._safe_log_history(f"[Watcher Error] {e}")
                    time.sleep(1.0)

    def _safe_solve_worker(self) -> None:
        if self.safe_is_solving:
            return
        self.safe_is_solving = True
        self._safe_clear_history()
        self._safe_set_status("SOLVING...", "#ffa502")

        solver = PuzzleSolver()
        press_enter = bool(self.safe_press_enter_var.get())
        mss_cls = getattr(mss, "MSS", mss.mss)

        try:
            with mss_cls() as sct:
                am = "16:10" if bool(self.aspect_16_10_var.get()) else "16:9"
                initial_screen = self._grab_safe_rgb(sct)
                was_open, _, _, existing_rows = detect_puzzle_details(initial_screen, aspect_mode=am)
                num_rows_before = len(existing_rows)

                for attempt in range(1, 6):
                    if not self.safe_enabled or not self.running:
                        self._safe_log_history("[*] Paused (Bot toggled OFF)")
                        return

                    guess = solver.next_guess()
                    self.safe_last_typed_guess = guess
                    cands = len(solver.get_active_candidates())
                    self._safe_log_history(f"Try {attempt}: {guess}  ({cands} left)")

                    godung_send_digits(guess, press_enter=press_enter, delay=0.06)

                    deadline = time.time() + 2.8
                    new_rows = existing_rows
                    is_open_now = was_open
                    closed_streak = 0

                    while time.time() < deadline:
                        if not self.safe_enabled or not self.running:
                            self._safe_log_history("[*] Paused (Bot toggled OFF)")
                            return
                        time.sleep(0.12)
                        frame = self._grab_safe_rgb(sct)
                        is_open_now, _, _, new_rows = detect_puzzle_details(frame, aspect_mode=am)

                        if len(new_rows) > num_rows_before:
                            break
                        if was_open and not is_open_now:
                            closed_streak += 1
                            if closed_streak >= 3:
                                break
                        else:
                            closed_streak = 0

                    if len(new_rows) > num_rows_before:
                        was_open = True
                        time.sleep(0.36)
                        frame_a = self._grab_safe_rgb(sct)
                        _, _, _, rows_a = detect_puzzle_details(frame_a, aspect_mode=am)
                        if rows_a:
                            new_rows = rows_a
                        latest_y1, latest_y2 = new_rows[-1]

                        time.sleep(0.08)
                        frame_b = self._grab_safe_rgb(sct)
                        feedback = classify_row_colors(frame_b, latest_y1, latest_y2, aspect_mode=am)

                        badges = format_feedback_badges(feedback)
                        self._safe_log_history(f"   -> {badges}")

                        if all(f == "BLUE" for f in feedback):
                            self._safe_log_history(f"✓ PASSWORD FOUND: {guess}")
                            self._set_safe_correct_password(guess)
                            return

                        solver.record_turn(guess, feedback)
                        num_rows_before = len(new_rows)
                        existing_rows = new_rows
                        continue

                    if (was_open or num_rows_before > 0) and not is_open_now:
                        self._safe_log_history(f"✓ LOCK OPENED WITH: {guess}")
                        self._set_safe_correct_password(guess)
                        return

                    self._safe_log_history("[!] No row detected — focus FiveM puzzle")
                    self.root.after(0, self._refresh_safe_toggle_ui)
                    return

                remaining = solver.get_active_candidates()
                if len(remaining) == 1:
                    final_pw = remaining[0]
                    self._safe_log_history(f"✓ DEDUCED CODE: {final_pw}")
                    self._set_safe_correct_password(final_pw)
                elif self.safe_last_typed_guess:
                    self._set_safe_correct_password(self.safe_last_typed_guess)

        except Exception as e:
            self._safe_log_history(f"[Error] {e}")
            self._safe_set_status("ERROR", "#ff4757")
        finally:
            self.safe_is_solving = False

    # -----------------------------------------------------------------------
    # TAB 4: Phone Alert UI
    # -----------------------------------------------------------------------
    def _build_notify_tab(self) -> None:
        # Header Card
        hdr_frame = tk.Frame(self.notify_tab, bg="#1E1E24", highlightthickness=1, highlightbackground="#3F3F46")
        hdr_frame.pack(fill="x", padx=12, pady=(10, 6))

        tk.Label(
            hdr_frame,
            text="🔔 Phone Push Notifications (แจ้งเตือนเข้ามือถือ)",
            font=("Segoe UI", 11, "bold"),
            fg="#38BDF8",
            bg="#1E1E24",
        ).pack(anchor="w", padx=12, pady=(8, 2))

        tk.Label(
            hdr_frame,
            text="ส่งแจ้งเตือนเข้ามือถือทันทีเมื่อบอทขุดไม่ได้แล้ว (ตัวละครตาย/หลุด/บั๊ก) หรือท้ายรถเต็ม 400kg\nเหมาะมากเวลาเดินไปเข้าห้องน้ำ หรือนอนหลับ!",
            font=("Segoe UI", 8),
            fg="#A1A1AA",
            bg="#1E1E24",
            justify="left",
        ).pack(anchor="w", padx=12, pady=(0, 8))

        # Enable & Target URL Card
        cfg_frame = tk.Frame(self.notify_tab, bg="#27272A", padx=12, pady=10)
        cfg_frame.pack(fill="x", padx=12, pady=5)

        self.chk_notify = tk.Checkbutton(
            cfg_frame,
            text="✅ เปิดใช้งานแจ้งเตือนเข้ามือถือ (Enable Phone Alert)",
            variable=self.notify_enabled_var,
            font=("Segoe UI", 9, "bold"),
            fg="#4ADE80",
            bg="#27272A",
            selectcolor="#18181B",
            activebackground="#27272A",
            activeforeground="#FFFFFF",
            command=self._on_settings_change,
        )
        self.chk_notify.pack(anchor="w", pady=(0, 8))

        tk.Label(
            cfg_frame,
            text="Discord Webhook URL หรือ ชื่อ Topic ของแอป ntfy:",
            font=("Segoe UI", 8, "bold"),
            fg="#FAFAFA",
            bg="#27272A",
        ).pack(anchor="w")

        entry_row = tk.Frame(cfg_frame, bg="#27272A")
        entry_row.pack(fill="x", pady=(4, 6))

        self.notify_entry = tk.Entry(
            entry_row,
            textvariable=self.notify_target_var,
            font=("Segoe UI", 9),
            bg="#18181B",
            fg="#FAFAFA",
            insertbackground="#FFFFFF",
            relief="flat",
        )
        self.notify_entry.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 6))
        self.notify_entry.bind("<FocusOut>", self._on_settings_change)
        self.notify_entry.bind("<Return>", self._on_settings_change)

        btn_row = tk.Frame(cfg_frame, bg="#27272A")
        btn_row.pack(fill="x", pady=(2, 2))

        tk.Button(
            btn_row,
            text="💾 Save",
            font=("Segoe UI", 8, "bold"),
            bg="#3F3F46",
            fg="#FAFAFA",
            activebackground="#52525B",
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            padx=12,
            pady=4,
            command=self._on_settings_change,
        ).pack(side="left", padx=(0, 6))

        self.notify_test_btn = tk.Button(
            btn_row,
            text="📲 Send Test Alert (ทดสอบส่งเข้ามือถือ)",
            font=("Segoe UI", 8, "bold"),
            bg="#0284C7",
            fg="#FFFFFF",
            activebackground="#0369A1",
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            padx=12,
            pady=4,
            command=self.test_phone_alert,
        )
        self.notify_test_btn.pack(side="left")

        self.notify_status_lbl = tk.Label(
            cfg_frame,
            text="Status: Ready",
            font=("Segoe UI", 8),
            fg="#A1A1AA",
            bg="#27272A",
        )
        self.notify_status_lbl.pack(anchor="w", pady=(6, 0))

        # Trigger Options Card
        trig_frame = tk.Frame(self.notify_tab, bg="#27272A", padx=12, pady=8)
        trig_frame.pack(fill="x", padx=12, pady=5)

        tk.Label(
            trig_frame,
            text="เงื่อนไขการแจ้งเตือน (Triggers):",
            font=("Segoe UI", 9, "bold"),
            fg="#FAFAFA",
            bg="#27272A",
        ).pack(anchor="w", pady=(0, 4))

        tk.Checkbutton(
            trig_frame,
            text="⚠️ แจ้งเตือนเมื่อบอทขุดไม่ได้ / ติดบั๊ก (ล้มเหลว 3 รอบติดกัน)",
            variable=self.notify_on_error_var,
            font=("Segoe UI", 8),
            fg="#FBBF24",
            bg="#27272A",
            selectcolor="#18181B",
            activebackground="#27272A",
            activeforeground="#FFFFFF",
            command=self._on_settings_change,
        ).pack(anchor="w", pady=1)

        self.chk_notify_full = tk.Checkbutton(
            trig_frame,
            text=f"✅ แจ้งเตือนเมื่อท้ายรถเต็ม {self.trunk_capacity}/{self.trunk_capacity} kg (ฟาร์มเสร็จแล้ว)",
            variable=self.notify_on_full_var,
            font=("Segoe UI", 8),
            fg="#4ADE80",
            bg="#27272A",
            selectcolor="#18181B",
            activebackground="#27272A",
            activeforeground="#FFFFFF",
            command=self._on_settings_change,
        )
        self.chk_notify_full.pack(anchor="w", pady=1)

        def _every_row(var: tk.StringVar, before: str, after: str) -> None:
            row = tk.Frame(trig_frame, bg="#27272A")
            row.pack(anchor="w", pady=1)
            tk.Label(row, text=before, font=("Segoe UI", 8), fg="#38BDF8", bg="#27272A").pack(side="left")
            ent = tk.Entry(
                row, textvariable=var, width=5, font=("Segoe UI", 9), justify="center",
                bg="#18181B", fg="#FAFAFA", insertbackground="#FFFFFF", relief="flat",
            )
            ent.pack(side="left", padx=4, ipady=2)
            ent.bind("<Return>", self._on_settings_change)
            ent.bind("<FocusOut>", self._on_settings_change)
            tk.Label(row, text=after, font=("Segoe UI", 8), fg="#38BDF8", bg="#27272A").pack(side="left")

        tk.Label(
            trig_frame, text="แจ้งเตือนเมื่อเก็บแร่ได้ครบทุก ๆ N ชิ้น (0 = ปิด) · ข้อความบอกยอดรวมทุกเครื่องด้วย",
            font=("Segoe UI", 8, "bold"), fg="#A1A1AA", bg="#27272A",
        ).pack(anchor="w", pady=(6, 0))
        for k in NOTIFY_ORE_KEYS:
            _every_row(self.notify_ore_vars[k], f"{ORE_ICONS.get(k, '')} ทุก ๆ", f"{k.capitalize()}")
        _every_row(self.notify_every_var, "🔁 ทุก ๆ", "รอบที่ฟาร์มเสร็จ")

        tk.Checkbutton(
            trig_frame,
            text="🔥 แจ้งเตือนเมื่อแปรรูปแร่ในท้ายรถหมด (0 → หน้า [E])",
            variable=self.notify_on_process_done_var,
            font=("Segoe UI", 8),
            fg="#C084FC",
            bg="#27272A",
            selectcolor="#18181B",
            activebackground="#27272A",
            activeforeground="#FFFFFF",
            command=self._on_settings_change,
        ).pack(anchor="w", pady=1)

        tk.Checkbutton(
            trig_frame,
            text="📸 แนบภาพหน้าจอ FiveM ล่าสุด (เฉพาะ Discord Webhook)",
            variable=self.notify_screenshot_var,
            font=("Segoe UI", 8),
            fg="#38BDF8",
            bg="#27272A",
            selectcolor="#18181B",
            activebackground="#27272A",
            activeforeground="#FFFFFF",
            command=self._on_settings_change,
        ).pack(anchor="w", pady=1)

        # Quick Setup Guide Card
        self._build_cloud_card()

        guide_frame = tk.Frame(self.notify_tab, bg="#09090B", padx=12, pady=10, highlightthickness=1, highlightbackground="#27272A")
        guide_frame.pack(fill="both", expand=True, padx=12, pady=5)

        tk.Label(
            guide_frame,
            text="📖 วิธีตั้งค่าง่ายๆ 2 แบบ (เลือกใช้อย่างใดอย่างหนึ่ง):",
            font=("Segoe UI", 9, "bold"),
            fg="#FAFAFA",
            bg="#09090B",
        ).pack(anchor="w", pady=(0, 6))

        guide_text = (
            "วิธีที่ 1: ใช้ Discord (แนะนำ — เห็นรูปหน้าจอเกมด้วย!)\n"
            "  1. สร้างห้องแชทส่วนตัวใน Discord (เปิดแจ้งเตือนมือถือไว้)\n"
            "  2. กดฟันเฟืองห้อง -> Integrations -> Webhooks -> New Webhook -> Copy URL\n"
            "  3. นำ URL มาวางในช่องด้านบนแล้วกด Test!\n\n"
            "วิธีที่ 2: ใช้แอป ntfy (ดังปลุกเสียงดังมาก เหมาะตอนนอนหลับ!)\n"
            "  1. โหลดแอปฟรีชื่อ 'ntfy' บน iPhone / Android (ไม่ต้องสมัครสมาชิก)\n"
            "  2. กด '+' ในแอปแล้วตั้งชื่อ Topic ลับของตัวเอง เช่น fivem-farm-9988\n"
            "  3. พิมพ์ชื่อ Topic เดียวกันในช่องด้านบน แล้วกด Test!"
        )
        tk.Label(
            guide_frame,
            text=guide_text,
            font=("Segoe UI", 8),
            fg="#A1A1AA",
            bg="#09090B",
            justify="left",
        ).pack(anchor="w")

    def trigger_phone_alert(self, title: str, message: str, image_bgr: Optional[np.ndarray] = None) -> None:
        if not bool(self.notify_enabled_var.get()):
            return
        target = self.notify_target_var.get().strip()
        if not target:
            return
        img_to_send = image_bgr if bool(self.notify_screenshot_var.get()) else None
        pc = getattr(self, "cloud_pc", "") or default_pc_name()
        title = f"[{pc}] {title}"

        def _worker() -> None:
            body = message
            tot = self._all_pcs_totals()
            if tot:
                body += "\n" + tot
            ok, info = send_phone_notification(target, title, body, img_to_send)
            logging.info(f"[NOTIFY] {info}")
            try:
                if hasattr(self, "notify_status_lbl"):
                    color = "#4ADE80" if ok else "#F87171"
                    self.root.after(0, lambda: self.notify_status_lbl.configure(text=f"Last Alert: {info}", fg=color))
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def _all_pcs_totals(self) -> str:
        """'All 2 PCs: ...' line from the phone cloud, or '' (one PC / not connected)."""
        link = getattr(self, "cloud_link", None)
        if link is None:
            return ""
        try:
            import copy
            link = copy.copy(link)  # own copy: the cloud thread keeps using the original
            link.prefix = ""
            names = link.db("GET", "bots", query="&shallow=true") or {}
            if len(names) < 2:
                return ""
            tot = {k: 0 for k in ("cycles",) + NOTIFY_ORE_KEYS}
            for name in names:
                j = link.db("GET", f"bots/{name}/status/j")
                st = json.loads(j) if isinstance(j, str) else (j or {})
                for k in tot:
                    tot[k] += int(st.get(k, 0) or 0)
            ores = ", ".join(f"{ORE_ICONS.get(k, '')}{tot[k]} {k}" for k in NOTIFY_ORE_KEYS if tot[k])
            return f"All {len(names)} PCs: {tot['cycles']} cycles" + (f" | {ores}" if ores else "")
        except Exception as e:
            logging.info(f"[NOTIFY] Could not read all-PC totals: {e}")
            return ""

    def test_phone_alert(self) -> None:
        self._on_settings_change()
        target = self.notify_target_var.get().strip()
        if not target:
            self.notify_status_lbl.configure(text="❌ กรุณาใส่ Discord Webhook URL หรือชื่อ ntfy Topic ก่อน", fg="#F87171")
            return
        self.notify_status_lbl.configure(text="⏳ กำลังส่งข้อความทดสอบ...", fg="#38BDF8")

        def _worker() -> None:
            bg_img = self.bg_capturer.get_frame() if (bool(self.notify_screenshot_var.get()) and hasattr(self, "bg_capturer")) else None
            ok, info = send_phone_notification(
                target,
                "🔔 Test Alert from FiveM Auto Farm",
                "การเชื่อมต่อสำเร็จ! บอทจะแจ้งเตือนเข้ามือถือคุณทันทีเมื่อขุดแร่ไม่ได้หรือท้ายรถเต็ม",
                bg_img,
            )
            color = "#4ADE80" if ok else "#F87171"
            try:
                self.root.after(0, lambda: self.notify_status_lbl.configure(text=f"{'✅' if ok else '❌'} {info}", fg=color))
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()
    # -----------------------------------------------------------------------
    # Global Footer (Always on Top, Admin status)
    # -----------------------------------------------------------------------
    # -----------------------------------------------------------------------
    # Discord Remote Control (phone -> PC). Pure urllib, no extra packages.
    # -----------------------------------------------------------------------
    def _build_discord_card(self) -> None:
        card = tk.Frame(self.notify_tab, bg="#27272A", padx=12, pady=8)
        card.pack(fill="x", padx=12, pady=5)

        top = tk.Frame(card, bg="#27272A")
        top.pack(fill="x")
        tk.Label(
            top, text="📱 Control from Discord (!start, !stop, !status...)",
            font=("Segoe UI", 9, "bold"), fg="#FAFAFA", bg="#27272A",
        ).pack(side="left")
        tk.Checkbutton(
            top, text="On", variable=self.discord_bot_enabled_var,
            font=("Segoe UI", 9, "bold"), fg="#4ADE80", bg="#27272A", selectcolor="#18181B",
            activebackground="#27272A", activeforeground="#FFFFFF", cursor="hand2",
            command=self._on_discord_save,
        ).pack(side="right")

        def _field(label: str, var: tk.StringVar, secret: bool = False) -> tk.Entry:
            row = tk.Frame(card, bg="#27272A")
            row.pack(fill="x", pady=2)
            tk.Label(row, text=label, width=12, font=("Segoe UI", 8), fg="#A1A1AA", bg="#27272A", anchor="w").pack(side="left")
            ent = tk.Entry(
                row, textvariable=var, font=("Segoe UI", 9), bg="#09090B", fg="#FAFAFA",
                insertbackground="#FFFFFF", relief="flat", show="•" if secret else "",
            )
            ent.pack(side="left", fill="x", expand=True, ipady=3)
            return ent

        _field("Bot token", self.discord_token_var, secret=True)
        _field("Channel ID", self.discord_channel_var)
        _field("Your user ID", self.discord_owner_var)

        btn_row = tk.Frame(card, bg="#27272A")
        btn_row.pack(fill="x", pady=(4, 0))
        tk.Button(
            btn_row, text="💾 Save & Test", font=("Segoe UI", 8, "bold"),
            bg="#5865F2", fg="#FFFFFF", activebackground="#4752C4", activeforeground="#FFFFFF",
            relief="flat", cursor="hand2", padx=10, pady=2,
            command=self._on_discord_test,
        ).pack(side="left")
        self.discord_bot_status_lbl = tk.Label(
            btn_row, text=self.discord_bot_status, font=("Segoe UI", 8),
            fg="#A1A1AA", bg="#27272A", wraplength=330, justify="left",
        )
        self.discord_bot_status_lbl.pack(side="left", padx=(8, 0))

    def _set_discord_status(self, text: str, ok: Optional[bool] = None) -> None:
        self.discord_bot_status = text
        color = "#A1A1AA" if ok is None else ("#4ADE80" if ok else "#F87171")
        if hasattr(self, "discord_bot_status_lbl"):
            try:
                self.root.after(0, lambda: self.discord_bot_status_lbl.configure(text=text, fg=color))
            except Exception:
                pass

    def _discord_settings(self) -> Tuple[str, str, str]:
        return (
            self.discord_token_var.get().strip(),
            self.discord_channel_var.get().strip(),
            self.discord_owner_var.get().strip(),
        )

    def _on_discord_save(self, _unused: object = None) -> None:
        token, channel, owner = self._discord_settings()
        self.cfg["discord_bot_enabled"] = bool(self.discord_bot_enabled_var.get())
        self.cfg["discord_bot_token"] = token
        self.cfg["discord_channel_id"] = channel
        self.cfg["discord_owner_id"] = owner
        save_config(self.cfg)
        self._discord_reset = True
        if bool(self.discord_bot_enabled_var.get()):
            play_beep_on()
        else:
            play_beep_off()
            self._set_discord_status("Off", None)

    def _on_discord_test(self) -> None:
        self._on_discord_save()
        token, channel, owner = self._discord_settings()
        if not (token and channel and owner):
            self._set_discord_status("Fill in token, channel ID and your user ID first.", False)
            return
        self._set_discord_status("Testing...", None)

        def _worker() -> None:
            st, data = discord_api(token, "POST", f"/channels/{channel}/messages",
                                   {"content": "✅ Farm bot connected. Type `!help` to see commands."})
            if st == 200:
                on = bool(self.discord_bot_enabled_var.get())
                self._set_discord_status("Connected!" + ("" if on else " Tick 'On' to listen for commands."), True)
            else:
                self._set_discord_status(discord_error_hint(st, data), False)

        threading.Thread(target=_worker, daemon=True).start()

    def _drain_ui_queue(self) -> None:
        while True:
            try:
                fn = self._ui_queue.get_nowait()
            except queue.Empty:
                return
            try:
                fn()
            except Exception as e:
                logging.warning(f"[DISCORD] UI action failed: {e}")

    def _grab_screen_for_discord(self) -> Optional[np.ndarray]:
        try:
            mon_idx = max(1, int(self.monitor_var.get()))
            if self._dxgi_ok():
                f = self.dxgi_capturer.get_frame(mon_idx - 1)
                if f is not None:
                    return f
            if getattr(self.bg_capturer, "running", False):
                f = self.bg_capturer.get_frame()
                if f is not None:
                    return f
            mss_cls = getattr(mss, "MSS", mss.mss)
            with mss_cls() as sct:
                mon = sct.monitors[min(mon_idx, len(sct.monitors) - 1)]
                return np.ascontiguousarray(np.array(sct.grab(mon))[:, :, :3])
        except Exception as e:
            logging.warning(f"[DISCORD] Screenshot failed: {e}")
            return None

    def _discord_status_text(self) -> str:
        if self.farm_enabled:
            state = "⏸ PAUSED" if self.farm_paused else "🟢 RUNNING"
        else:
            state = "⚪ STOPPED"
        cap = self.trunk_capacity
        wt = self.trunk_weight_val
        wt_txt = f"{wt:.0f} / {cap} kg" if wt is not None else f"? / {cap} kg"
        mode = self.farm_mode_var.get()
        mode_txt = {"cycle": "All (cycle)", "ratio": "Ratio 1:2:4"}.get(mode, ORE_LABELS.get(mode, mode))
        food = f"{int(round(self.live_food_ratio * 100))}%" if self.live_food_ratio is not None else "?"
        stress = f"{int(round(self.live_stress_ratio * 100))}%" if self.live_stress_ratio is not None else "?"

        def onoff(v: tk.BooleanVar) -> str:
            return "ON" if bool(v.get()) else "OFF"

        return (
            f"**Farm: {state}**\n"
            f"Step: {self.farm_status_text}\n"
            f"Trunk: **{wt_txt}**   ·   Ore: {mode_txt}\n"
            f"Cycles {self.batches_completed}  ·  Copper {self.copper_count}  ·  Gold {self.gold_count}  ·  Iron {self.iron_count}  ·  💎 Diamond {self.diamond_count}\n"
            f"Food {food}  ·  Stress {stress}  (eat at ≤{round(self.vital_eat_thresh * 100)}%, fix at ≥{round(self.vital_stress_thresh * 100)}%)\n"
            f"Auto eat {onoff(self.auto_eat_var)}  ·  Auto stress {onoff(self.auto_stress_var)}  ·  "
            f"Alt-Tab {onoff(self.auto_switch_var)}  ·  Alerts {onoff(self.notify_enabled_var)}"
        )

    def _handle_discord_command(self, text: str) -> Tuple[str, bool]:
        """Returns (reply_text, attach_screenshot). Runs on the Discord thread."""
        parts = text.strip().split()
        cmd = parts[0].lower().lstrip("!")
        arg = parts[1].lower() if len(parts) > 1 else ""
        q = self._ui_queue.put

        def _set_bool(var: tk.BooleanVar, name: str) -> str:
            if arg not in ("on", "off"):
                return f"Use `!{cmd} on` or `!{cmd} off`. Now: {'ON' if var.get() else 'OFF'}"
            val = arg == "on"

            def _do() -> None:
                var.set(val)
                self._on_settings_change()

            q(_do)
            return f"{name}: **{'ON' if val else 'OFF'}**"

        if cmd in ("help", "h", "commands"):
            return DISCORD_HELP_TEXT, False
        if cmd in ("status", "s"):
            return self._discord_status_text(), True
        if cmd in ("shot", "screen", "ss"):
            return "📸 Screen now:", True
        if cmd in ("resetore", "orereset", "resetcount"):
            self.reset_trunk_ore(announce=False)
            return "🔄 **Ore count reset to 0.**", False
        if cmd in ("orecount", "count", "trunk"):
            return "🚚 **In trunk now:**\n" + self._ore_count_text(), False
        if cmd in ("restart", "reboot"):
            q(self.restart_program)
            return "🔄 Restarting bot... back in about 10 s.", False
        if cmd in ("quitgame", "closegame"):
            if not get_fivem_hwnd():
                return "FiveM is not open.", False
            q(self.quit_game)
            return "❌ Closing FiveM (F8 → quit → Enter)...", False
        if cmd == "start":
            if self.farm_enabled:
                return "Already running.", False
            q(self.toggle_farm)
            return "▶ Farming **started**.", False
        if cmd == "stop":
            if not self.farm_enabled:
                return "Already stopped.", False
            q(self.toggle_farm)
            return "■ Farming **stopped**.", False
        if cmd in ("pause", "resume"):
            if not self.farm_enabled:
                return "Farm is stopped. Use `!start`.", False
            want_pause = cmd == "pause"
            if self.farm_paused == want_pause:
                return f"Already {'paused' if want_pause else 'running'}.", False
            self.farm_paused = want_pause
            (play_beep_off if want_pause else play_beep_on)()
            return ("⏸ Paused." if want_pause else "▶ Resumed."), False
        if cmd == "ore":
            alias = {"gold": "gold", "iron": "iron", "copper": "copper", "all": "cycle", "cycle": "cycle", "ratio": "ratio", "diamond": "diamond"}
            if arg not in alias:
                return "Use `!ore gold` / `iron` / `copper` / `all` / `ratio` / `diamond`.", False
            mode = alias[arg]

            def _do_ore() -> None:
                self.farm_mode_var.set(mode)
                self._on_farm_mode_change()

            q(_do_ore)
            return f"Ore set to **{arg}**.", False
        if cmd == "trunk":
            try:
                val = max(40, int(float(arg)))
            except ValueError:
                return f"Use `!trunk 800`. Now: {self.trunk_capacity} kg", False

            def _do_trunk() -> None:
                self.trunk_weight_input_var.set(str(val))
                self._on_trunk_weight_apply()

            q(_do_trunk)
            return f"Trunk size set to **{val} kg**.", False
        if cmd in ("hide", "show"):
            q(self._hide_window if cmd == "hide" else self._show_window)
            return ("🙈 Window hidden." if cmd == "hide" else "👀 Window shown."), False
        if cmd == "reset":
            q(self.reset_ore_count)
            return "Counts reset to 0.", False
        if cmd in ("eat", "stress", "eatat", "stressat") and arg.rstrip("%").isdigit():
            num = int(arg.rstrip("%"))
            if not 1 <= num <= 99:
                return "Use a number 1-99.", False
            if cmd.startswith("eat"):
                q(lambda: self.set_vital_pct(eat=num))
                return f"🍔 Will eat when food is **{num}%** or less.", False
            q(lambda: self.set_vital_pct(stress=num))
            return f"🧘 Will de-stress when stress is **{num}%** or more.", False
        if cmd == "eat":
            return _set_bool(self.auto_eat_var, "Auto eat"), False
        if cmd == "stress":
            return _set_bool(self.auto_stress_var, "Auto stress"), False
        if cmd == "alttab":
            return _set_bool(self.auto_switch_var, "Auto Alt-Tab"), False
        if cmd == "beep":
            return _set_bool(self.sound_alert_var, "Beep"), False
        if cmd == "alerts":
            return _set_bool(self.notify_enabled_var, "Webhook alerts"), False
        return f"Unknown command `{text.strip()[:40]}`. Type `!help`.", False

    def _discord_bot_worker(self) -> None:
        threading.Thread(target=self._ore_channel_worker, daemon=True).start()
        last_id: Optional[str] = None
        warned_empty = False
        while self.running:
            token, channel, owner = self._discord_settings()
            if getattr(self, "_discord_reset", False):
                self._discord_reset = False
                last_id = None
                warned_empty = False
            if not bool(self.discord_bot_enabled_var.get()) or not (token and channel and owner):
                last_id = None
                if bool(self.discord_bot_enabled_var.get()):
                    self._set_discord_status("Fill in token, channel ID and your user ID.", False)
                time.sleep(2.0)
                continue

            try:
                if last_id is None:
                    st, data = discord_api(token, "GET", f"/channels/{channel}/messages?limit=1")
                    if st != 200:
                        self._set_discord_status(discord_error_hint(st, data), False)
                        time.sleep(15.0)
                        continue
                    last_id = data[0]["id"] if data else "0"
                    self._set_discord_status("Listening for commands ✓", True)
                    logging.info("[DISCORD] Remote control listening.")

                st, data = discord_api(token, "GET", f"/channels/{channel}/messages?after={last_id}&limit=20")
                if st != 200:
                    self._set_discord_status(discord_error_hint(st, data), False)
                    time.sleep(10.0)
                    continue

                for msg in sorted(data, key=lambda m: int(m["id"])):
                    last_id = msg["id"]
                    author = msg.get("author", {})
                    if author.get("bot") or str(author.get("id")) != owner:
                        continue
                    content = (msg.get("content") or "").strip()
                    if not content:
                        if not warned_empty:
                            warned_empty = True
                            self._set_discord_status(
                                "Got your message but it was empty: turn ON 'Message Content Intent' in the Discord Developer Portal (Bot page).",
                                False,
                            )
                        continue
                    if not content.startswith("!"):
                        continue
                    logging.info(f"[DISCORD] Command: {content[:60]}")
                    reply, with_shot = self._handle_discord_command(content)
                    img = self._grab_screen_for_discord() if with_shot else None
                    if with_shot:
                        time.sleep(0.2)
                    st2, data2 = discord_api(
                        token, "POST", f"/channels/{channel}/messages",
                        {"content": reply, "message_reference": {"message_id": msg["id"], "fail_if_not_exists": False}},
                        image_bgr=img,
                    )
                    if st2 != 200:
                        logging.warning(f"[DISCORD] Reply failed: {discord_error_hint(st2, data2)}")
                    else:
                        self._set_discord_status(f"Listening ✓  (last: {content[:20]})", True)
            except Exception as e:
                logging.warning(f"[DISCORD] Loop error: {e}")
                time.sleep(5.0)
            time.sleep(3.0)

    def _ore_channel_worker(self) -> None:
        """Reads !commands typed in #ore-count (works even when 'Listen for !commands' is off)."""
        last_id: Optional[str] = None
        while self.running:
            token, cmd_channel, owner = self._discord_settings()
            ch = self.ore_channel_id
            if not (token and owner and ch) or ch == cmd_channel and bool(self.discord_bot_enabled_var.get()):
                last_id = None
                time.sleep(5.0)
                continue
            try:
                if last_id is None:
                    st, data = discord_api(token, "GET", f"/channels/{ch}/messages?limit=1")
                    if st != 200:
                        logging.warning(f"[ORE] Can't read #ore-count: {discord_error_hint(st, data)}")
                        time.sleep(60.0)
                        continue
                    last_id = data[0]["id"] if data else "0"
                st, data = discord_api(token, "GET", f"/channels/{ch}/messages?after={last_id}&limit=20")
                if st == 200:
                    for msg in sorted(data, key=lambda m: int(m["id"])):
                        last_id = msg["id"]
                        author = msg.get("author", {})
                        content = (msg.get("content") or "").strip()
                        if author.get("bot") or str(author.get("id")) != owner or not content.startswith("!"):
                            continue
                        cmd = content[1:].strip().lower().replace(" ", "")
                        if cmd in ("resetore", "orereset", "resetcount", "reset"):
                            self.reset_trunk_ore(announce=False)
                            reply = "🔄 **Ore count reset to 0.**"
                        elif cmd in ("orecount", "count", "trunk"):
                            reply = "🚚 **In trunk now:**\n" + self._ore_count_text()
                        else:
                            reply = "Here: `!count` = ores in trunk, `!reset` = set to 0."
                        discord_api(token, "POST", f"/channels/{ch}/messages",
                                    {"content": reply, "message_reference": {"message_id": msg["id"], "fail_if_not_exists": False}})
            except Exception as e:
                logging.warning(f"[ORE] channel loop error: {e}")
            time.sleep(4.0)

    # -----------------------------------------------------------------------
    # Phone Web Panel (tap buttons in phone browser, same WiFi)
    # -----------------------------------------------------------------------
    def _web_panel_url(self) -> str:
        import socket
        ip = "127.0.0.1"
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("10.255.255.255", 1))
            ip = s.getsockname()[0]
            s.close()
        except Exception:
            pass
        return f"http://{ip}:{self.web_panel_port}"

    def _build_web_panel_card(self) -> None:
        card = tk.Frame(self.notify_tab, bg="#27272A", padx=12, pady=8)
        card.pack(fill="x", padx=12, pady=5)
        top = tk.Frame(card, bg="#27272A")
        top.pack(fill="x")
        tk.Label(
            top, text="📲 Phone buttons (open in phone browser, same WiFi)",
            font=("Segoe UI", 9, "bold"), fg="#FAFAFA", bg="#27272A",
        ).pack(side="left")
        tk.Checkbutton(
            top, text="On", variable=self.web_panel_enabled_var,
            font=("Segoe UI", 9, "bold"), fg="#4ADE80", bg="#27272A", selectcolor="#18181B",
            activebackground="#27272A", activeforeground="#FFFFFF", cursor="hand2",
            command=self._on_web_panel_toggle,
        ).pack(side="right")
        self.web_panel_lbl = tk.Label(
            card, text="", font=("Consolas", 11, "bold"), fg="#38BDF8", bg="#27272A", anchor="w", justify="left",
        )
        self.web_panel_lbl.pack(fill="x", pady=(4, 0))
        self._refresh_web_panel_label()

    def _refresh_web_panel_label(self, err: str = "") -> None:
        if not hasattr(self, "web_panel_lbl"):
            return
        if err:
            self.web_panel_lbl.configure(text=err, fg="#F87171")
        elif self._web_server is not None:
            self.web_panel_lbl.configure(text=f"{self._web_panel_url()}\nPIN: {self.web_pin}", fg="#38BDF8")
        else:
            self.web_panel_lbl.configure(text="Off", fg="#A1A1AA")

    def _on_web_panel_toggle(self) -> None:
        on = bool(self.web_panel_enabled_var.get())
        self.cfg["web_panel_enabled"] = on
        save_config(self.cfg)
        if on:
            self._start_web_panel()
        else:
            self._stop_web_panel()

    def _stop_web_panel(self) -> None:
        srv, self._web_server = self._web_server, None
        if srv is not None:
            threading.Thread(target=lambda: (srv.shutdown(), srv.server_close()), daemon=True).start()
        self._refresh_web_panel_label()

    def _start_web_panel(self) -> None:
        if self._web_server is not None:
            return
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        app = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_a) -> None:
                pass

            def _send(self, code: int, body: bytes, ctype: str) -> None:
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def _json(self, obj: dict, code: int = 200) -> None:
                self._send(code, json.dumps(obj).encode("utf-8"), "application/json")

            def _authed(self) -> bool:
                import hmac
                pin = self.headers.get("X-Pin", "")
                if not pin and "?" in self.path:
                    from urllib.parse import parse_qs, urlsplit
                    pin = parse_qs(urlsplit(self.path).query).get("pin", [""])[0]
                if hmac.compare_digest(pin.strip(), app.web_pin):
                    return True
                time.sleep(1.0)
                self._json({"error": "Wrong PIN"}, 401)
                return False

            def do_GET(self) -> None:
                path = self.path.split("?")[0]
                if path in ("/", "/index.html"):
                    self._send(200, WEB_PANEL_HTML.encode("utf-8"), "text/html; charset=utf-8")
                elif path == "/api/status":
                    if self._authed():
                        self._json(app._web_on_main(app._web_status))
                elif path == "/api/shot":
                    if not self._authed():
                        return
                    img = app._grab_screen_for_discord()
                    if img is None:
                        self._json({"error": "No screen"}, 500)
                        return
                    h, w = img.shape[:2]
                    if w > 1280:
                        img = cv2.resize(img, (1280, int(h * 1280 / w)), interpolation=cv2.INTER_AREA)
                    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 70])
                    self._send(200, buf.tobytes(), "image/jpeg")
                else:
                    self._send(404, b"Not found", "text/plain")

            def do_POST(self) -> None:
                if self.path.split("?")[0] != "/api/do":
                    self._send(404, b"Not found", "text/plain")
                    return
                if not self._authed():
                    return
                try:
                    n = min(int(self.headers.get("Content-Length", "0")), 8192)
                    body = json.loads(self.rfile.read(n) or b"{}")
                    action = str(body.get("a", "")).strip()
                    value = body.get("v")
                except Exception:
                    action, value = "", None
                if not action:
                    self._json({"error": "No action"}, 400)
                    return
                logging.info(f"[WEB] Action: {action} {str(value)[:30] if action != 'notify_target' else ''}")
                try:
                    reply = app._web_on_main(lambda: app._web_do(action, value))
                except Exception as e:
                    logging.warning(f"[WEB] Action failed: {e}")
                    reply = f"Error: {e}"
                time.sleep(0.25)
                self._json({"reply": reply, **app._web_on_main(app._web_status)})

        try:
            srv = ThreadingHTTPServer(("0.0.0.0", self.web_panel_port), Handler)
        except OSError as e:
            logging.warning(f"[WEB] Could not start on port {self.web_panel_port}: {e}")
            self._refresh_web_panel_label(f"Port {self.web_panel_port} busy. Change web_panel_port in config.")
            return
        srv.daemon_threads = True
        self._web_server = srv
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        logging.info(f"[WEB] Phone panel at {self._web_panel_url()}")
        self._refresh_web_panel_label()

    # ---------- Cloud link: phone page from anywhere, one login per person ----------
    # The PC signs in to Firebase with the user's OWN username + password and only ever
    # touches /users/<its own uid>/... . Database rules (remote/database.rules.json) stop
    # every other account from reading or writing that data. No admin key is used.
    def _cloud_set_status(self, text: str, ok: bool = False) -> None:
        self.cloud_status_text = text
        self.cloud_status_ok = ok
        self._ui_queue.put(self._refresh_cloud_label)

    def _on_cloud_apply(self, _unused: object = None) -> None:
        self.cloud_enabled = bool(self.cloud_enabled_var.get())
        self.cloud_user = clean_username(self.cloud_user_var.get())
        self.cloud_pass = self.cloud_pass_var.get()
        self.cloud_user_var.set(self.cloud_user)
        self.cloud_pc = clean_pc_name(self.cloud_pc_var.get()) or default_pc_name()
        self.cloud_pc_var.set(self.cloud_pc)
        self.cfg["cloud_pc"] = self.cloud_pc
        self.cfg["cloud_enabled"] = self.cloud_enabled
        self.cfg["cloud_user"] = self.cloud_user
        self.cfg["cloud_pass"] = self.cloud_pass
        save_config(self.cfg)
        self.cloud_force = True
        self.cloud_wake.set()

    def _copy_cloud_url(self) -> None:
        url = str(load_cloud_settings().get("pageUrl", "")).strip()
        if url:
            self.root.clipboard_clear()
            self.root.clipboard_append(url)
            self._cloud_set_status("Link copied. Open it on your phone and log in.", True)

    def _build_cloud_card(self) -> None:
        bg = "#27272A"
        card = tk.Frame(self.notify_tab, bg=bg, padx=12, pady=8)
        card.pack(fill="x", padx=12, pady=5)
        top = tk.Frame(card, bg=bg)
        top.pack(fill="x")
        tk.Label(
            top, text="☁️ Phone from anywhere (your own username + password)",
            font=("Segoe UI", 9, "bold"), fg="#FAFAFA", bg=bg,
        ).pack(side="left")
        tk.Checkbutton(
            top, text="On", variable=self.cloud_enabled_var,
            font=("Segoe UI", 9, "bold"), fg="#4ADE80", bg=bg, selectcolor="#18181B",
            activebackground=bg, activeforeground="#FFFFFF", cursor="hand2",
            command=self._on_cloud_apply,
        ).pack(side="right")

        row = tk.Frame(card, bg=bg)
        row.pack(fill="x", pady=(6, 0))
        for label, var, show in (("Username", self.cloud_user_var, ""), ("Password", self.cloud_pass_var, "•")):
            tk.Label(row, text=label, font=("Segoe UI", 8, "bold"), fg="#A1A1AA", bg=bg).pack(side="left")
            ent = tk.Entry(
                row, textvariable=var, show=show, width=14, font=("Segoe UI", 9),
                bg="#18181B", fg="#FAFAFA", insertbackground="#FFFFFF", relief="flat",
            )
            ent.pack(side="left", padx=(4, 10), ipady=4)
            ent.bind("<Return>", self._on_cloud_apply)
        tk.Button(
            row, text="💾 Connect", font=("Segoe UI", 8, "bold"), bg="#3F3F46", fg="#FAFAFA",
            activebackground="#52525B", activeforeground="#FFFFFF", relief="flat", cursor="hand2",
            padx=12, pady=4, command=self._on_cloud_apply,
        ).pack(side="left")

        pc_row = tk.Frame(card, bg=bg)
        pc_row.pack(fill="x", pady=(6, 0))
        tk.Label(pc_row, text="PC name", font=("Segoe UI", 8, "bold"), fg="#A1A1AA", bg=bg).pack(side="left")
        pc_ent = tk.Entry(
            pc_row, textvariable=self.cloud_pc_var, width=14, font=("Segoe UI", 9),
            bg="#18181B", fg="#FAFAFA", insertbackground="#FFFFFF", relief="flat",
        )
        pc_ent.pack(side="left", padx=(4, 10), ipady=4)
        pc_ent.bind("<Return>", self._on_cloud_apply)
        tk.Label(
            pc_row, text="Same login on many PCs: give each PC its own name (a-z, 0-9)",
            font=("Segoe UI", 8), fg="#71717A", bg=bg,
        ).pack(side="left")

        self.cloud_lbl = tk.Label(
            card, text="", font=("Segoe UI", 9, "bold"), fg="#A1A1AA", bg=bg,
            anchor="w", justify="left", wraplength=520,
        )
        self.cloud_lbl.pack(fill="x", pady=(6, 0))

        link_row = tk.Frame(card, bg=bg)
        link_row.pack(fill="x", pady=(2, 0))
        self.cloud_url_lbl = tk.Label(
            link_row, text="", font=("Consolas", 9), fg="#38BDF8", bg=bg, anchor="w", justify="left",
        )
        self.cloud_url_lbl.pack(side="left")
        tk.Button(
            link_row, text="📋 Copy link", font=("Segoe UI", 8, "bold"), bg="#3F3F46", fg="#FAFAFA",
            activebackground="#52525B", activeforeground="#FFFFFF", relief="flat", cursor="hand2",
            padx=8, pady=2, command=self._copy_cloud_url,
        ).pack(side="right")
        self._refresh_cloud_label()

    def _refresh_cloud_label(self) -> None:
        if not hasattr(self, "cloud_lbl"):
            return
        self.cloud_lbl.configure(
            text=self.cloud_status_text,
            fg="#4ADE80" if self.cloud_status_ok else ("#A1A1AA" if self.cloud_status_text == "Off" else "#F87171"),
        )
        url = str(load_cloud_settings().get("pageUrl", "")).strip()
        self.cloud_url_lbl.configure(text=url or "(set pageUrl in remote/cloud.json after you publish the page)")

    def _cloud_worker(self) -> None:
        """Phone page <-> this PC. Status goes up, commands come down."""
        import base64
        link: Optional[CloudLink] = None
        link_key: tuple = ()
        bad_key: tuple = ()      # credentials Firebase already rejected: do not retry until they change
        last_push = 0.0
        last_watch_val: object = None
        last_watch_change = 0.0  # PC clock: when the phone page last said "I'm open"
        push_now = False

        def ms() -> int:
            return int(time.time() * 1000)

        def push_status(lk: CloudLink) -> None:
            st = self._web_on_main(self._web_status)
            lk.db("PUT", "status", {"j": json.dumps(st), "ts": ms()})

        def push_shot(lk: CloudLink) -> None:
            img = self._grab_screen_for_discord()
            if img is None:
                lk.db("PUT", "shot", {"err": "No screen", "ts": ms()})
                return
            h, w = img.shape[:2]
            if w > 1100:
                img = cv2.resize(img, (1100, int(h * 1100 / w)), interpolation=cv2.INTER_AREA)
            ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 60])
            if not ok:
                lk.db("PUT", "shot", {"err": "Encode failed", "ts": ms()})
                return
            lk.db("PUT", "shot", {"b64": base64.b64encode(buf.tobytes()).decode("ascii"), "ts": ms()})

        def handle_cmd(lk: CloudLink, cid: str, cmd: object) -> None:
            if not isinstance(cmd, dict):
                return
            a = str(cmd.get("a", "")).strip()[:40]
            try:
                v = json.loads(cmd.get("v", "null"))
            except Exception:
                v = None
            if not a:
                return
            logging.info(f"[CLOUD] Action: {a} {str(v)[:30] if a != 'notify_target' else ''}")
            try:
                if a == "shot":
                    push_shot(lk)
                    reply = "Screen sent"
                else:
                    reply = self._web_on_main(lambda: self._web_do(a, v))
            except Exception as e:
                logging.warning(f"[CLOUD] Action failed: {e}")
                reply = f"Error: {e}"
            lk.db("PUT", f"reply/{cid}", {"r": str(reply), "ts": ms()})

        def nap(secs: float) -> None:
            self.cloud_wake.wait(secs)
            self.cloud_wake.clear()

        while self.running:
            if self.cloud_force:  # user pressed Connect: try again even with the same details
                self.cloud_force = False
                bad_key = ()
            if not self.cloud_enabled:
                link = None
                self._cloud_set_status("Off")
                nap(2.0)
                continue
            settings = load_cloud_settings()
            if not settings:
                link = None
                self._cloud_set_status("Not set up yet: fill in remote/cloud.json (see SETUP REMOTE.txt).")
                nap(3.0)
                continue
            user = clean_username(self.cloud_user)
            pw = self.cloud_pass
            if len(user) < 3 or len(pw) < 6:
                link = None
                self._cloud_set_status("Type your username (3+ letters) and password (6+ characters), then press Connect.")
                nap(2.0)
                continue

            pc = self.cloud_pc or default_pc_name()
            key = (settings["apiKey"], settings["databaseURL"], user, pw, pc)
            if link is None or key != link_key:
                if key == bad_key:
                    nap(5.0)
                    continue
                try:
                    new = CloudLink(settings["apiKey"], settings["databaseURL"])
                    new.sign_in(user, pw)
                    new.prefix = f"bots/{pc}/"
                    new.db("DELETE", "reply")
                    new.db("DELETE", "cmd")
                    link, link_key = new, key
                    self.cloud_link = new
                    last_push, last_watch_val, last_watch_change, push_now = 0.0, None, 0.0, True
                    logging.info(f"[CLOUD] Signed in as {user}, PC name {pc}")
                    self._cloud_set_status(f"✅ Connected as {user} (this PC: {pc}). Log in with the same details on your phone.", True)
                except CloudAuthError as e:
                    link = None
                    bad_key = key
                    logging.warning(f"[CLOUD] Sign-in failed: {e}")
                    self._cloud_set_status(f"❌ {e}")
                except Exception as e:
                    link = None
                    logging.warning(f"[CLOUD] Cannot reach Firebase: {e}")
                    self._cloud_set_status("⚠ No internet / cannot reach Firebase. Retrying...")
                    nap(10.0)
                continue

            try:
                now = time.time()
                w = link.db("GET", "watch")
                if w != last_watch_val:
                    last_watch_val = w
                    if w is not None:
                        if now - last_watch_change > 25.0:
                            push_now = True  # phone page just opened
                        last_watch_change = now
                watching = (now - last_watch_change) < 25.0

                pending = link.db("GET", "cmd", query="&shallow=true")
                if isinstance(pending, dict):
                    for cid in sorted(pending):
                        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", cid):
                            continue  # never put an odd key into a URL
                        raw = link.db("GET", f"cmd/{cid}")
                        link.db("DELETE", f"cmd/{cid}")  # delete first: a command never runs twice
                        handle_cmd(link, cid, raw)
                        push_now = True

                if push_now or (time.time() - last_push) >= (2.0 if watching else 60.0):
                    push_now = False
                    push_status(link)
                    last_push = time.time()
                if getattr(self, "mkt_dirty", False):
                    self.mkt_dirty = False
                    link.db("PUT", "market", self._mkt_payload())
                    logging.info(f"[MARKET] Sent {len(self.mkt_rows)} prices to the phone")
                if not self.cloud_status_ok:
                    self._cloud_set_status(f"✅ Connected as {user} (this PC: {pc}). Log in with the same details on your phone.", True)
                nap(0.7 if watching else 3.0)
            except CloudAuthError as e:
                link = None
                logging.warning(f"[CLOUD] Auth problem: {e}")
                self._cloud_set_status(f"❌ {e}")
                nap(15.0)
            except Exception as e:
                logging.warning(f"[CLOUD] Link error, retrying: {e}")
                self._cloud_set_status("⚠ Connection lost. Retrying...")
                nap(5.0)

    def _web_on_main(self, fn, timeout: float = 4.0):
        """Run fn on the Tk thread and wait for its result."""
        done = threading.Event()
        box: dict = {}

        def _run() -> None:
            try:
                box["r"] = fn()
            except Exception as e:
                box["e"] = e
            finally:
                done.set()

        self._ui_queue.put(_run)
        if not done.wait(timeout):
            raise TimeoutError("App is busy, try again")
        if "e" in box:
            raise box["e"]
        return box["r"]

    def _web_toggles(self) -> Dict[str, Tuple[tk.BooleanVar, object]]:
        s = self._on_settings_change
        return {
            "eat": (self.auto_eat_var, s),
            "stress": (self.auto_stress_var, s),
            "alttab": (self.auto_switch_var, s),
            "beep": (self.sound_alert_var, s),
            "notify": (self.notify_enabled_var, s),
            "notify_error": (self.notify_on_error_var, s),
            "notify_full": (self.notify_on_full_var, s),
            "notify_done": (self.notify_on_process_done_var, s),
            "notify_shot": (self.notify_screenshot_var, s),
            "safe_enter": (self.safe_press_enter_var, s),
            "preview": (self.preview_var, s),
            "dxgi": (self.dxgi_var, s),
            "auto_precursor": (self.auto_precursor_var, s),
            "topmost": (self.topmost_var, self._on_topmost_change),
            "tray": (self.tray_enabled_var, self._on_tray_settings_change),
            "start_hidden": (self.start_hidden_var, self._on_tray_settings_change),
            "close_to_tray": (self.close_to_tray_var, self._on_tray_settings_change),
        }

    # -----------------------------------------------------------------------
    # Auto E on the "เก็บสารตั้งต้น" (collect precursor) prompt
    # -----------------------------------------------------------------------
    def _dxgi_ok(self) -> bool:
        """DXGI only while an automation is on (Ether, farm, safe, Auto E). Else it is closed."""
        return bool(self.dxgi_var.get()) and bool(self.dxgi_allowed_var.get()) and bool(
            self.ether_enabled or self.farm_enabled or self.safe_enabled
            or self.auto_precursor_var.get()
        )

    PRECURSOR_ROI = (560, 760, 1360, 1060)  # 1080p box around the prompt (seen at 898..1022, 904..932)

    def _precursor_worker(self) -> None:
        tpl_raw = cv2.imread(str(TEMPLATES_DIR / "prompt_precursor.png"), cv2.IMREAD_COLOR)
        if tpl_raw is None:
            logging.warning("[PRECURSOR] templates/prompt_precursor.png missing; auto E off")
            return
        mss_cls = getattr(mss, "MSS", mss.mss)
        tpl, key = None, None
        last_press = 0.0
        with mss_cls() as sct:
            while self.running:
                time.sleep(0.4)
                try:
                    if not bool(self.auto_precursor_var.get()):
                        continue
                    fh = get_fivem_hwnd()
                    if not fh or user32.GetForegroundWindow() != fh:
                        continue  # E only reaches the game when it is in front
                    if time.time() - last_press < 1.5:
                        continue
                    mon_idx = min(max(1, int(self.monitor_var.get())), len(sct.monitors) - 1)
                    mon = sct.monitors[mon_idx]
                    am = "16:10" if bool(self.aspect_16_10_var.get()) else "16:9"
                    xo, sx, sy = get_aspect_transform(mon["width"], mon["height"], am)
                    if key != (mon["width"], mon["height"], am):
                        key = (mon["width"], mon["height"], am)
                        tpl = tpl_raw
                        if abs(sx - 1.0) > 1e-3 or abs(sy - 1.0) > 1e-3:
                            tpl = cv2.resize(tpl_raw, (max(4, round(tpl_raw.shape[1] * sx)),
                                                       max(4, round(tpl_raw.shape[0] * sy))),
                                             interpolation=cv2.INTER_AREA)
                    x1, y1, x2, y2 = self.PRECURSOR_ROI
                    box = {
                        "left": mon["left"] + xo + int(x1 * sx), "top": mon["top"] + int(y1 * sy),
                        "width": int((x2 - x1) * sx), "height": int((y2 - y1) * sy),
                    }
                    crop = None
                    if self._dxgi_ok():
                        full = self.dxgi_capturer.get_frame(max(0, mon_idx - 1))
                        if full is not None:
                            lx, ty = box["left"] - mon["left"], box["top"] - mon["top"]
                            crop = full[ty:ty + box["height"], lx:lx + box["width"]]
                    if crop is None:
                        crop = np.asarray(sct.grab(box))[:, :, :3]
                    crop = np.ascontiguousarray(crop)
                    if crop.shape[0] < tpl.shape[0] or crop.shape[1] < tpl.shape[1]:
                        continue
                    conf = float(cv2.matchTemplate(crop, tpl, cv2.TM_CCOEFF_NORMED).max())
                    if conf >= 0.75:
                        press_key_scancode(VK_E, hold_ms=100.0)
                        last_press = time.time()
                        self.precursor_presses += 1
                        logging.info(f"[PRECURSOR] Prompt seen (conf={conf:.2f}), pressed E (#{self.precursor_presses})")
                except Exception as e:
                    logging.warning(f"[PRECURSOR] error: {e}")
                    time.sleep(2)

    # -----------------------------------------------------------------------
    # Family shop timers (typed in by the user, no screen capture)
    # -----------------------------------------------------------------------
    SHOP_FILE = os.path.join(APP_DIR, "shop_timers.json")

    def _load_shop_info(self) -> Dict[str, dict]:
        try:
            with open(self.SHOP_FILE, encoding="utf-8") as f:
                d = json.load(f)
            return {k: v for k, v in d.items() if k in SHOP_NAMES and isinstance(v, dict)}
        except Exception:
            return {}

    def _save_shop_info(self) -> None:
        try:
            with open(self.SHOP_FILE, "w", encoding="utf-8") as f:
                json.dump(self.shop_info, f)
        except Exception as e:
            logging.warning(f"[SHOP] save failed: {e}")

    @staticmethod
    def _parse_time_left(text: str) -> Optional[int]:
        """'30' -> 30 min, '4:51' -> 4m51s, '1:05:00' -> 1h5m. Returns seconds."""
        t = str(text).strip().replace(".", ":").replace(" ", "")
        if not t:
            return None
        try:
            parts = [int(p) for p in t.split(":")]
        except ValueError:
            return None
        if any(p < 0 for p in parts):
            return None
        if len(parts) == 1:
            return parts[0] * 60
        if len(parts) == 2:
            return parts[0] * 60 + parts[1]
        if len(parts) == 3:
            return parts[0] * 3600 + parts[1] * 60 + parts[2]
        return None

    def _shop_set(self, key: str, text: str) -> str:
        if key not in SHOP_NAMES:
            return "Unknown shop"
        name = SHOP_NAMES[key]
        if str(text).strip() in ("", "0", "x", "clear"):
            self.shop_info.pop(key, None)
            self.shop_pinged.pop(key, None)
            self._save_shop_info()
            return f"{name} cleared"
        secs = self._parse_time_left(text)
        if secs is None or secs > 24 * 3600:
            return "Bad time. Use 30 or 4:51"
        now = time.time()
        ra = now + secs
        self.shop_info[key] = {"state": "wait", "ready_at": ra, "seen": now}
        self.shop_pinged.pop(key, None)
        if secs <= 300:
            self.shop_pinged[key] = ra  # already inside 5 min; no late ping
        self._save_shop_info()
        ready = time.strftime("%H:%M", time.localtime(ra))
        logging.info(f"[SHOP] {name}: ready at {ready} (typed {text})")
        return f"{name} ready at {ready}"

    def _shop_rows(self) -> List[dict]:
        """One row per family shop, fixed order."""
        now = time.time()
        rows = []
        for key, name in SHOP_NAMES.items():
            info = self.shop_info.get(key) or {}
            ra = info.get("ready_at")
            st, left = "?", None
            if info.get("state") == "wait" and ra:
                left = int(ra - now)
                st = "wait" if left > 0 else "ready"
            rows.append({
                "key": key, "name": name, "state": st, "left": left,
                "ready": time.strftime("%H:%M", time.localtime(ra)) if ra and st != "?" else "",
            })
        return rows

    def _shop_check_pings(self) -> None:
        now = time.time()
        for key, info in list(self.shop_info.items()):
            ra = info.get("ready_at")
            if info.get("state") != "wait" or not ra:
                continue
            left = ra - now
            if 0 < left <= 300 and abs(self.shop_pinged.get(key, 0) - ra) > 1:
                self.shop_pinged[key] = ra
                name = SHOP_NAMES.get(key, key)
                ready = time.strftime("%H:%M", time.localtime(ra))
                mins = max(1, int(round(left / 60)))
                logging.info(f"[SHOP] Ping: {name} ready at {ready} ({mins} min)")
                self.trigger_phone_alert(
                    f"🏪 {name} (ครอบครัว) ready in {mins} min",
                    f"{name} (ครอบครัว) opens at **{ready}** ({mins} min left).",
                    None,
                )

    def _shop_ping_worker(self) -> None:
        # Clock only. No screen capture.
        while self.running:
            time.sleep(5)
            try:
                self._shop_check_pings()
            except Exception as e:
                logging.warning(f"[SHOP] ping error: {e}")

    @staticmethod
    def _fmt_left(left: Optional[int]) -> str:
        if left is None:
            return ""
        if left < 600:
            return f"{left // 60}:{left % 60:02d} left"
        return f"{int(round(left / 60))} min left"

    def _build_shop_tab(self) -> None:
        bg = "#18181B"
        body = tk.Frame(self.shop_tab, bg=bg)
        body.pack(fill="both", expand=True, padx=16, pady=14)
        tk.Label(body, text="🏪 Family shops (ครอบครัว)", bg=bg, fg="#FAFAFA",
                 font=("Leelawadee UI", 13, "bold"), anchor="w").pack(fill="x", pady=(0, 8))
        self.shop_lbls = {}
        for key, name in SHOP_NAMES.items():
            row = tk.Frame(body, bg="#27272A")
            row.pack(fill="x", pady=4, ipady=6)
            top = tk.Frame(row, bg="#27272A")
            top.pack(fill="x", padx=10)
            tk.Label(top, text=name, bg="#27272A", fg="#FAFAFA", font=("Leelawadee UI", 12, "bold"),
                     anchor="w").pack(side="left")
            l = tk.Label(top, text="", bg="#27272A", fg="#A1A1AA", font=("Segoe UI", 10), anchor="e")
            l.pack(side="right")
            s = tk.Label(top, text="", bg="#27272A", fg="#A1A1AA", font=("Segoe UI", 12, "bold"), anchor="e")
            s.pack(side="right", padx=(0, 8))
            bot = tk.Frame(row, bg="#27272A")
            bot.pack(fill="x", padx=10, pady=(4, 0))
            tk.Label(bot, text="Time left:", bg="#27272A", fg="#A1A1AA", font=("Segoe UI", 9)).pack(side="left")
            ent = tk.Entry(bot, width=8, bg="#18181B", fg="#FAFAFA", insertbackground="#FAFAFA",
                           relief="flat", font=("Segoe UI", 11))
            ent.pack(side="left", padx=6, ipady=2)

            def _set(k=key, e=ent):
                msg = self._shop_set(k, e.get())
                e.delete(0, tk.END)
                self.shop_seen_lbl.configure(text=msg)

            def _clear(k=key):
                self.shop_seen_lbl.configure(text=self._shop_set(k, ""))

            ent.bind("<Return>", lambda _e, f=_set: f())
            tk.Button(bot, text="Set", command=_set, bg="#0284C7", fg="#FFFFFF", activebackground="#0369A1",
                      activeforeground="#FFFFFF", relief="flat", cursor="hand2", padx=10).pack(side="left")
            tk.Button(bot, text="✖", command=_clear, bg="#3F3F46", fg="#F87171", activebackground="#52525B",
                      activeforeground="#EF4444", relief="flat", cursor="hand2", padx=8).pack(side="left", padx=(6, 0))
            self.shop_lbls[key] = (s, l)
        self.shop_seen_lbl = tk.Label(body, text="Type time left as 30 (min) or 4:51 (min:sec). "
                                      "Discord ping 5 min before ready.", bg=bg, fg="#71717A",
                                      font=("Segoe UI", 9), anchor="w", justify="left", wraplength=420)
        self.shop_seen_lbl.pack(fill="x", pady=(10, 0))

    def _build_autoe_tab(self) -> None:
        """Auto E card, shown at the bottom of the Ether page."""
        card = "#27272A"
        box = tk.Frame(self.ether_tab, bg=card, padx=12, pady=8)
        box.pack(fill="x", padx=12, pady=(8, 4))
        top = tk.Frame(box, bg=card)
        top.pack(fill="x")
        tk.Label(top, text="🧪 Auto E: เก็บสารตั้งต้น", bg=card, fg="#E879F9",
                 font=("Leelawadee UI", 10, "bold")).pack(side="left")
        self.autoe_stat = tk.Label(top, text="", bg=card, fg="#A1A1AA", font=("Segoe UI", 9))
        self.autoe_stat.pack(side="right")
        self.autoe_btn = tk.Button(box, text="", command=self._toggle_autoe, relief="flat",
                                   cursor="hand2", font=("Segoe UI", 10, "bold"), pady=6)
        self.autoe_btn.pack(fill="x", pady=(6, 2))
        tk.Label(box, text="Prompt shows -> press E. FiveM must be in front.", bg=card, fg="#71717A",
                 font=("Segoe UI", 8), anchor="w").pack(fill="x")

    def _toggle_autoe(self) -> None:
        self.auto_precursor_var.set(not bool(self.auto_precursor_var.get()))
        self._on_settings_change()
        self._refresh_autoe_tab()

    def _refresh_autoe_tab(self) -> None:
        if not hasattr(self, "autoe_btn"):
            return
        on = bool(self.auto_precursor_var.get())
        if on:
            self.autoe_btn.configure(text="■  ON  (click to stop)", bg="#C026D3", fg="#FFFFFF",
                                     activebackground="#A21CAF", activeforeground="#FFFFFF")
        else:
            self.autoe_btn.configure(text="▶  OFF  (click to start)", bg="#3F3F46", fg="#FAFAFA",
                                     activebackground="#52525B", activeforeground="#FFFFFF")
        self.autoe_stat.configure(text=f"Pressed E: {self.precursor_presses}")

    # -----------------------------------------------------------------------
    # Diamond transfer: trunk already open -> drag every diamond stack bag -> trunk
    # -----------------------------------------------------------------------
    def _build_dtx_tab(self) -> None:
        card = "#27272A"
        self.dtx_running = False
        self.dtx_total = 0
        self.dtx_status = "Off"
        box = tk.Frame(self.dtx_tab, bg=card, padx=12, pady=10)
        box.pack(fill="x", padx=12, pady=(12, 4))
        top = tk.Frame(box, bg=card)
        top.pack(fill="x")
        tk.Label(top, text="💎 Move diamonds to trunk", bg=card, fg="#38BDF8",
                 font=("Segoe UI", 11, "bold")).pack(side="left")
        self.dtx_stat = tk.Label(top, text="", bg=card, fg="#A1A1AA", font=("Segoe UI", 9))
        self.dtx_stat.pack(side="right")
        self.dtx_btn = tk.Button(box, text="", command=self.start_diamond_transfer,
                                 relief="flat", cursor="hand2", font=("Segoe UI", 10, "bold"), pady=6)
        self.dtx_btn.pack(fill="x", pady=(8, 4))
        self.dtx_status_lbl = tk.Label(box, text="", bg=card, fg="#38BDF8", font=("Segoe UI", 9),
                                       anchor="w", justify="left", wraplength=420)
        self.dtx_status_lbl.pack(fill="x")
        tk.Label(box, text="ON: whenever the trunk is open and diamonds are in your bag, they are moved.\nF6 = ON / OFF. Does not run while ore farming.",
                 bg=card, fg="#71717A", font=("Segoe UI", 8), anchor="w", justify="left").pack(fill="x", pady=(6, 0))
        self._refresh_dtx_tab()

    def _refresh_dtx_tab(self) -> None:
        if not hasattr(self, "dtx_btn"):
            return
        self.dtx_stat.configure(text=f"Moved: {self.dtx_total}")
        self.dtx_status_lbl.configure(text=self.dtx_status)
        if self.dtx_running:
            self.dtx_btn.configure(text="■  ON  (F6 to stop)", bg="#0369A1", fg="#FFFFFF",
                                   activebackground="#075985", activeforeground="#FFFFFF")
            self.dtx_tab.after(300, self._refresh_dtx_tab)
        else:
            self.dtx_btn.configure(text="▶  OFF  (F6 to start)", bg="#3F3F46", fg="#FAFAFA",
                                   activebackground="#52525B", activeforeground="#FFFFFF")

    def start_diamond_transfer(self) -> None:
        """F6 / button: toggle the diamond mover ON / OFF."""
        if getattr(self, "dtx_running", False):
            self.dtx_running = False
            self.dtx_status = "Off"
            play_beep_off()
            self._ui_queue.put(self._refresh_dtx_tab)
            return
        self.dtx_running = True
        self.dtx_status = "Waiting for the trunk to open..."
        play_beep_on()
        self._ui_queue.put(self._refresh_dtx_tab)
        threading.Thread(target=self._dtx_worker, daemon=True).start()

    def _dtx_worker(self) -> None:
        logging.info("[DTX] Diamond mover ON")
        while self.running and self.dtx_running:
            if not self.farm_enabled:
                self._diamond_transfer_run()
            for _ in range(5):
                if not self.dtx_running:
                    break
                time.sleep(0.1)
        logging.info("[DTX] Diamond mover OFF")
        self._ui_queue.put(self._refresh_dtx_tab)

    def _diamond_transfer_run(self) -> None:
        """One pass: if the trunk is open, move every diamond stack in the bag."""
        def status(t: str) -> None:
            if t != self.dtx_status:
                logging.info(f"[DTX] {t}")
            self.dtx_status = t
        try:
            mss_cls = getattr(mss, "MSS", mss.mss)
            with mss_cls() as sct:
                mon_idx = min(max(1, int(self.monitor_var.get())), len(sct.monitors) - 1)
                mon = sct.monitors[mon_idx]
                am = "16:10" if bool(self.aspect_16_10_var.get()) else "16:9"
                vision = FarmVision(TEMPLATES_DIR, mon["width"], mon["height"], aspect_mode=am)
                use_dx = bool(self.dxgi_allowed_var.get())

                def grab() -> np.ndarray:
                    if use_dx:
                        fr = self.dxgi_capturer.get_frame(max(0, mon_idx - 1))
                        if fr is not None and fr.shape[1] == mon["width"] and fr.shape[0] == mon["height"]:
                            return fr
                    return np.ascontiguousarray(np.array(sct.grab(mon))[:, :, :3])

                def find_diamond(fr: np.ndarray) -> Optional[MatchResult]:
                    t = vision.templates["ore_diamond"]
                    x1, y1, x2, y2 = vision.scale_roi(950, 190, 1770, 850)
                    res = cv2.matchTemplate(fr[y1:y2, x1:x2], t, cv2.TM_CCOEFF_NORMED)
                    th, tw = t.shape[:2]
                    for _ in range(6):
                        _, mv, _, ml = cv2.minMaxLoc(res)
                        if mv < 0.85:
                            break
                        cx, cy = x1 + ml[0] + tw // 2, y1 + ml[1] + th // 2
                        lbl, dist = vision.ore_color_label(fr, cx, cy)
                        if mv >= 0.95 or (lbl == "diamond" and dist <= 25.0):
                            return MatchResult(True, float(mv), int(cx), int(cy))
                        res[max(0, ml[1] - th // 2):ml[1] + th // 2, max(0, ml[0] - tw // 2):ml[0] + tw // 2] = -1
                    return None

                def wait_modal(timeout: float = 3.0) -> Optional[MatchResult]:
                    end = time.perf_counter() + timeout
                    while time.perf_counter() < end:
                        m = vision.match(grab(), "modal_header", (700, 310, 1200, 480), threshold=0.68)
                        if m.found:
                            return m
                        time.sleep(0.05)
                    return None

                fh = get_fivem_hwnd()
                if fh and user32.GetForegroundWindow() != fh:
                    status("Waiting: FiveM must be in front")
                    return
                f = grab()
                if not vision.match(f, "inv_header", (850, 90, 1320, 260), threshold=0.65).found:
                    status("Waiting for the trunk to open...")
                    return
                if find_diamond(f) is None:
                    status("Trunk open: no diamonds in the bag")
                    return
                drop_x, drop_y = vision.scale_pt(480, 480)
                neutral_x, neutral_y = vision.scale_pt(500, 500)
                moved_total, fails = 0, 0
                for _ in range(30):
                    if not self.dtx_running:
                        return
                    user32.SetCursorPos(neutral_x, neutral_y)
                    time.sleep(0.12)
                    f = grab()
                    if not vision.match(f, "inv_header", (850, 90, 1320, 260), threshold=0.65).found:
                        status(f"Trunk closed. Moved {moved_total} diamonds.")
                        return
                    d = find_diamond(f)
                    if d is None:
                        status(f"Done. Moved {moved_total} diamonds. None left in the bag.")
                        return
                    wt = vision.read_trunk_weight_text(f)
                    status(f"Moving diamonds from ({d.center_x}, {d.center_y})...")
                    mouse_drag(d.center_x, d.center_y, drop_x, drop_y, steps=10, duration=0.15, settle=0.05, release_wait=0.05)
                    modal = wait_modal()
                    if not modal:
                        fails += 1
                        logging.warning("[DTX] Quantity box did not appear")
                        if fails >= 3:
                            status(f"Problem: quantity box did not appear. Moved {moved_total}. Trying again in 10 s.")
                            time.sleep(10.0)
                            return
                        continue
                    fm = grab()
                    mb = vision.match(fm, "modal_max_btn", (970, 530, 1170, 670), threshold=0.68)
                    ex, ey = modal.center_x + int(round(205 * vision.sx)), modal.center_y + int(round(211 * vision.sy))
                    ok = mb.found and abs(mb.center_x - ex) <= 20 * vision.sx and abs(mb.center_y - ey) <= 20 * vision.sy
                    mouse_click(mb.center_x if ok else ex, mb.center_y if ok else ey, hold_ms=35.0)
                    time.sleep(0.12)
                    mouse_click(modal.center_x + int(round(156 * vision.sx)), modal.center_y + int(round(276 * vision.sy)), hold_ms=35.0)
                    user32.SetCursorPos(neutral_x, neutral_y)
                    time.sleep(0.9)
                    f2 = grab()
                    wt2 = vision.read_trunk_weight_text(f2)
                    n = int(wt2[0] - wt[0]) if (wt and wt2) else None
                    d2 = find_diamond(f2)
                    still = d2 is not None and abs(d2.center_x - d.center_x) < 15 and abs(d2.center_y - d.center_y) < 15
                    if n is not None and n > 0:
                        moved_total += n
                        self.dtx_total += n
                        fails = 0
                        logging.info(f"[DTX] Trunk {wt[0]} -> {wt2[0]} kg: moved {n} diamonds")
                    elif not still:
                        fails = 0
                        logging.info("[DTX] Stack left the bag (weight unreadable)")
                    else:
                        fails += 1
                        if wt2 and wt2[0] >= wt2[1] - 1:
                            status(f"Trunk is FULL ({wt2[0]}/{wt2[1]} kg). Turned OFF.")
                            self.dtx_running = False
                            return
                        if fails >= 3:
                            status(f"Problem: diamonds did not move 3 times. Moved {moved_total}. Trying again in 10 s.")
                            time.sleep(10.0)
                            return
                status(f"Stopped after 30 tries. Moved {moved_total}.")
                time.sleep(10.0)
        except Exception as e:
            logging.exception("[DTX] error")
            self.dtx_status = f"Error: {e}"
            time.sleep(2.0)

    # -----------------------------------------------------------------------
    # Market prices: F4 -> เมืองและกิจกรรม -> ตลาดกลาง -> ตลาด -> read every page -> ESC
    # -----------------------------------------------------------------------
    def _build_mkt_tab(self) -> None:
        card = "#27272A"
        self.mkt_on_var = tk.BooleanVar(value=bool(self.cfg.get("market_on", False)))
        self.mkt_every = max(1, int(self.cfg.get("market_every_min", 15)))
        self.mkt_last_t = 0.0
        self.mkt_busy = False
        self.mkt_rows: List[dict] = []
        self.mkt_done_ts = 0
        self.mkt_dirty = False
        self.mkt_status = "Off"
        self._mkt_reader = MarketReader()
        box = tk.Frame(self.mkt_tab, bg=card, padx=12, pady=10)
        box.pack(fill="x", padx=12, pady=(12, 4))
        top = tk.Frame(box, bg=card)
        top.pack(fill="x")
        tk.Label(top, text="📈 Market prices", bg=card, fg="#38BDF8", font=("Segoe UI", 11, "bold")).pack(side="left")
        self.mkt_stat = tk.Label(top, text="", bg=card, fg="#A1A1AA", font=("Segoe UI", 9))
        self.mkt_stat.pack(side="right")
        self.mkt_btn = tk.Button(box, text="", command=self._toggle_mkt, relief="flat", cursor="hand2",
                                 font=("Segoe UI", 10, "bold"), pady=6)
        self.mkt_btn.pack(fill="x", pady=(8, 4))
        row = tk.Frame(box, bg=card)
        row.pack(fill="x", pady=(2, 2))
        tk.Label(row, text="Check every", bg=card, fg="#E4E4E7", font=("Segoe UI", 9)).pack(side="left")
        self.mkt_every_var = tk.StringVar(value=str(self.mkt_every))
        ent = tk.Entry(row, textvariable=self.mkt_every_var, width=5, justify="center", bg="#18181B", fg="#FAFAFA",
                       insertbackground="#FAFAFA", relief="flat")
        ent.pack(side="left", padx=6)
        tk.Label(row, text="minutes", bg=card, fg="#E4E4E7", font=("Segoe UI", 9)).pack(side="left")
        tk.Button(row, text="Save", command=self._mkt_save_every, relief="flat", bg="#3F3F46", fg="#FAFAFA",
                  cursor="hand2", font=("Segoe UI", 8)).pack(side="left", padx=6)
        tk.Button(box, text="🔎 Check now", command=self._mkt_check_now, relief="flat", bg="#0369A1", fg="#FFFFFF",
                  activebackground="#075985", cursor="hand2", font=("Segoe UI", 9, "bold"), pady=4).pack(fill="x", pady=(6, 2))
        self.mkt_status_lbl = tk.Label(box, text="", bg=card, fg="#38BDF8", font=("Segoe UI", 9), anchor="w",
                                       justify="left", wraplength=420)
        self.mkt_status_lbl.pack(fill="x")
        tk.Label(box, text="While farming it only checks between rounds (after the trunk, before E).\nPrices show on the phone page (Market tab).",
                 bg=card, fg="#71717A", font=("Segoe UI", 8), anchor="w", justify="left").pack(fill="x", pady=(6, 0))
        self._refresh_mkt_tab()
        threading.Thread(target=self._mkt_idle_worker, daemon=True).start()

    def _mkt_save_every(self) -> None:
        try:
            self.mkt_every = max(1, min(720, int(self.mkt_every_var.get().strip())))
        except ValueError:
            pass
        self.mkt_every_var.set(str(self.mkt_every))
        self._on_settings_change()
        self._refresh_mkt_tab()

    def _toggle_mkt(self) -> None:
        self.mkt_on_var.set(not bool(self.mkt_on_var.get()))
        self.mkt_status = "Waiting for the next check..." if self.mkt_on_var.get() else "Off"
        self._on_settings_change()
        self._refresh_mkt_tab()

    def _refresh_mkt_tab(self) -> None:
        if not hasattr(self, "mkt_btn"):
            return
        if bool(self.mkt_on_var.get()):
            self.mkt_btn.configure(text=f"■  ON  (every {self.mkt_every} min)  click to stop", bg="#0369A1", fg="#FFFFFF",
                                   activebackground="#075985", activeforeground="#FFFFFF")
        else:
            self.mkt_btn.configure(text="▶  OFF  (click to start)", bg="#3F3F46", fg="#FAFAFA",
                                   activebackground="#52525B", activeforeground="#FFFFFF")
        last = time.strftime("%H:%M", time.localtime(self.mkt_done_ts / 1000)) if self.mkt_done_ts else "never"
        self.mkt_stat.configure(text=f"{len(self.mkt_rows)} items · last {last}")
        self.mkt_status_lbl.configure(text=self.mkt_status)
        self.mkt_tab.after(1000, self._refresh_mkt_tab)

    def _market_due(self) -> bool:
        if not hasattr(self, "mkt_on_var") or self.mkt_busy:
            return False
        if getattr(self, "_mkt_force_once", False):
            self._mkt_force_once = False
            return True
        return bool(self.mkt_on_var.get()) and time.time() - self.mkt_last_t >= self.mkt_every * 60

    def _mkt_check_now(self) -> None:
        if self.farm_enabled:
            self.mkt_last_t = 0.0  # farm does it at the next round break
            self.mkt_status = "Will check at the next round break."
            self._mkt_force_once = True
            return
        if self.mkt_busy:
            return
        threading.Thread(target=self._mkt_scan_standalone, daemon=True).start()

    def _mkt_grabber(self):
        mss_cls = getattr(mss, "MSS", mss.mss)
        sct = mss_cls()
        mon_idx = min(max(1, int(self.monitor_var.get())), len(sct.monitors) - 1)
        mon = sct.monitors[mon_idx]
        use_dx = bool(self.dxgi_allowed_var.get())

        def grab() -> np.ndarray:
            if use_dx:
                fr = self.dxgi_capturer.get_frame(max(0, mon_idx - 1))
                if fr is not None and fr.shape[1] == mon["width"] and fr.shape[0] == mon["height"]:
                    return fr
            return np.ascontiguousarray(np.array(sct.grab(mon))[:, :, :3])
        return grab

    def _mkt_scan_standalone(self) -> None:
        fh = get_fivem_hwnd()
        if fh and user32.GetForegroundWindow() != fh:
            focus_window(fh)
            time.sleep(0.4)
        try:
            self._market_scan(self._mkt_grabber())
        except Exception:
            logging.exception("[MARKET] scan error")

    def _mkt_idle_worker(self) -> None:
        """Farm off: check on the timer while FiveM is in front."""
        while self.running:
            time.sleep(5.0)
            try:
                if self.farm_enabled or not self._market_due():
                    continue
                fh = get_fivem_hwnd()
                if not fh or user32.GetForegroundWindow() != fh:
                    self.mkt_status = "Waiting: FiveM must be in front"
                    continue
                self._market_scan(self._mkt_grabber())
            except Exception:
                logging.exception("[MARKET] idle worker error")

    def _market_scan(self, grab) -> bool:
        """Open the market, read every row on every page, close it. Never leaves a menu open."""
        if self.mkt_busy:
            return False
        self.mkt_busy = True
        self.mkt_last_t = time.time()
        reader = self._mkt_reader
        vision = FarmVision(TEMPLATES_DIR, 1920, 1080)
        t0 = time.time()

        def st(t: str) -> None:
            self.mkt_status = t
            logging.info(f"[MARKET] {t}")

        def frame() -> np.ndarray:
            return MarketReader.norm(grab())

        def wait(tpl: str, roi, timeout: float, th: float = 0.8):
            end = time.time() + timeout
            while time.time() < end:
                m = vision.match(frame(), tpl, roi, threshold=th)
                if m.found:
                    return m
                time.sleep(0.08)
            return None

        H = lambda f: vision.match(f, "mk_header", (320, 130, 560, 210), threshold=0.8).found
        sx, sy = user32.GetSystemMetrics(0) / 1920.0, user32.GetSystemMetrics(1) / 1080.0
        P = lambda x, y: (int(round(x * sx)), int(round(y * sy)))
        rows: List[dict] = []
        ok = False
        try:
            if not reader.ok:
                st("Market digit shapes missing (templates/mkt_glyphs.npz).")
                return False
            press_key_scancode(VK_F4, hold_ms=60.0)
            if not wait("mk_f4_home", (400, 130, 700, 230), 3.0):
                st("F4 menu did not open. Skipped this time.")
                return False
            time.sleep(0.25)
            mouse_click(*P(668, 178), hold_ms=40.0)
            dd = wait("mk_dd_market", (330, 215, 1600, 280), 2.5)
            if not dd:
                st("Could not find ตลาดกลาง in the menu. Skipped.")
                return False
            mouse_click(*P(dd.center_x, dd.center_y), hold_ms=40.0)
            if not wait("mk_header", (320, 130, 560, 210), 4.0):
                st("Market did not open. Skipped.")
                return False
            mouse_click(*P(410, 245), hold_ms=40.0)  # ตลาด
            time.sleep(0.8)
            park = P(410, 650)
            listpt = P(1060, 600)

            def add(fr: np.ndarray) -> int:
                n = 0
                for r in reader.read(fr):
                    if r["q"] is None and r["s"] is None and r["b"] is None:
                        continue
                    if any(MarketReader.same(r, o) for o in rows):
                        continue
                    rows.append(r)
                    n += 1
                return n

            for page in range(1, 6):
                user32.SetCursorPos(*park)
                time.sleep(0.35)
                add(frame())
                still = 0
                for _ in range(15):
                    mouse_wheel(listpt[0], listpt[1], -3)
                    user32.SetCursorPos(*park)
                    time.sleep(0.4)
                    if add(frame()) == 0:
                        still += 1
                        if still >= 2:
                            break
                    else:
                        still = 0
                st(f"Page {page}: {len(rows)} items so far")
                f = frame()
                nx = vision.match(f, "mk_next", (900, 880, 1300, 945), threshold=0.85)
                if not nx.found:
                    break
                before = len(rows)
                mouse_click(*P(nx.center_x, nx.center_y), hold_ms=40.0)
                time.sleep(0.7)
                mouse_wheel(listpt[0], listpt[1], 30)  # back to the top of the new page
                user32.SetCursorPos(*park)
                time.sleep(0.4)
                if add(frame()) == 0:
                    mouse_wheel(listpt[0], listpt[1], -3)
                    user32.SetCursorPos(*park)
                    time.sleep(0.4)
                    if add(frame()) == 0 and len(rows) == before:
                        break  # last page: ถัดไป changed nothing
            ok = len(rows) > 0
            if ok:
                self.mkt_rows = rows
                self.mkt_done_ts = int(time.time() * 1000)
                self.mkt_dirty = True
                st(f"✅ Read {len(rows)} items in {time.time() - t0:.0f} s ({time.strftime('%H:%M')})")
            else:
                st("Market open but no rows read.")
            return ok
        finally:
            for _ in range(4):  # ESC until the market and F4 menu are gone
                f = frame()
                if not H(f) and not vision.match(f, "mk_f4_home", (400, 130, 700, 230), threshold=0.8).found:
                    break
                press_key_scancode(VK_ESCAPE, hold_ms=60.0)
                time.sleep(0.6)
            self.mkt_busy = False

    def _mkt_payload(self) -> dict:
        import base64
        out = []
        for r in self.mkt_rows:
            ok1, b1 = cv2.imencode(".jpg", r["icon"], [cv2.IMWRITE_JPEG_QUALITY, 75])
            ok2, b2 = cv2.imencode(".jpg", r["name"], [cv2.IMWRITE_JPEG_QUALITY, 70])
            out.append({
                "i": base64.b64encode(b1.tobytes()).decode("ascii") if ok1 else "",
                "n": base64.b64encode(b2.tobytes()).decode("ascii") if ok2 else "",
                "q": r["q"], "s": r["s"], "b": r["b"],
            })
        return {"ts": self.mkt_done_ts, "rows": out}

    def _refresh_shop_tab(self) -> None:
        if not hasattr(self, "shop_lbls"):
            return
        for r in self._shop_rows():
            s, l = self.shop_lbls[r["key"]]
            if r["state"] == "wait":
                s.configure(text=f"ready {r['ready']}", fg="#F472B6")
                l.configure(text=self._fmt_left(r["left"]))
            elif r["state"] == "ready":
                s.configure(text=f"OPEN ({r['ready']})", fg="#38BDF8")
                l.configure(text="")
            else:
                s.configure(text="—", fg="#71717A")
                l.configure(text="")

    def _web_status(self) -> dict:
        wt = self.trunk_weight_val
        pct = lambda r: None if r is None else int(round(r * 100))
        hist: List[str] = []
        badge = timer = ""
        try:
            hist = list(self.safe_history_listbox.get(0, tk.END))[-12:]
            badge = str(self.safe_status_badge.cget("text"))
            timer = str(self.safe_timer_label.cget("text"))
        except Exception:
            pass
        return {
            "running": bool(self.farm_enabled),
            "paused": bool(self.farm_paused),
            "step": str(self.farm_status_text),
            "weight": None if wt is None else round(float(wt)),
            "cap": int(self.trunk_capacity),
            "mode": self.farm_mode_var.get(),
            "cycles": int(self.batches_completed),
            "copper": int(self.copper_count), "gold": int(self.gold_count), "iron": int(self.iron_count),
            "diamond": int(self.diamond_count),
            "trunkOre": dict(self.trunk_ore),
            "shops": self._shop_rows(),
            "food": pct(self.live_food_ratio), "stressPct": pct(self.live_stress_ratio),
            "vital": str(self.vital_action_text),
            "eatAt": round(self.vital_eat_thresh * 100), "stressAt": round(self.vital_stress_thresh * 100),
            "refillAt": self.vital_refill_at,
            "items": {k: self.vital_count.get(k) for k in ("food", "stress")},
            "fivem": bool(getattr(self, "fivem_detected", False)),
            "hidden": bool(self.window_hidden),
            "t": {k: bool(v.get()) for k, (v, _) in self._web_toggles().items()},
            "ether": bool(self.ether_enabled),
            "etherVisible": bool(self.minigame_visible),
            "hits": int(self.total_hits), "lastHit": str(self.last_hit_info), "fps": round(float(self.fps_val)),
            "lead": round(float(self.lead_ms_var.get())),
            "safe": bool(self.safe_enabled),
            "safeSolving": bool(self.safe_is_solving),
            "safePw": self.safe_correct_password or "",
            "safeGuess": self.safe_last_typed_guess or "",
            "safeBadge": badge, "safeTimer": timer, "safeHist": hist,
            "notifyTarget": self.notify_target_var.get(),
            "notifyEvery": self._notify_every_from(self.cfg.get("notify_every_cycles", 0)),
            "notifyOre": {k: self._notify_every_from(self.cfg.get(f"notify_every_{k}", 0)) for k in NOTIFY_ORE_KEYS},
            "monitor": int(self.monitor_var.get()),
            "keys": {
                "farm": vk_to_name(self.farm_toggle_vk), "ether": vk_to_name(self.ether_toggle_vk),
                "safe": vk_to_name(self.safe_toggle_vk), "safeType": vk_to_name(self.safe_type_vk),
                "window": vk_to_name(self.tray_toggle_vk),
            },
        }

    def _web_do(self, a: str, v: object) -> str:
        """Runs on the Tk thread. Returns a short reply for the phone."""
        toggles = self._web_toggles()
        if a in toggles:
            var, apply = toggles[a]
            var.set(bool(v))
            apply()
            return f"{a}: {'ON' if v else 'OFF'}"
        if a == "market_now":
            self._mkt_check_now()
            return "Market check: at the next round break" if self.farm_enabled else "Checking market now..."
        if a == "farm":
            if bool(v) != self.farm_enabled:
                self.toggle_farm()
            return "Farm started" if self.farm_enabled else "Farm stopped"
        if a == "pause":
            if not self.farm_enabled:
                return "Farm is stopped"
            self.farm_paused = bool(v)
            (play_beep_off if self.farm_paused else play_beep_on)()
            return "Paused" if self.farm_paused else "Resumed"
        if a == "mode":
            if v not in ("gold", "iron", "copper", "cycle", "ratio", "diamond"):
                return "Bad ore"
            self.farm_mode_var.set(str(v))
            self._on_farm_mode_change()
            return f"Ore: {v}"
        if a == "trunk":
            self.trunk_weight_input_var.set(str(v))
            self._on_trunk_weight_apply()
            return f"Trunk: {self.trunk_capacity} kg"
        if a == "reset":
            self.reset_ore_count()
            return "Counts reset"
        if a == "eat_at":
            return self.set_vital_pct(eat=v)
        if a == "stress_at":
            return self.set_vital_pct(stress=v)
        if a == "ore_reset":
            self.reset_trunk_ore()
            return "Ore count reset to 0"
        if a == "ether":
            if bool(v) != self.ether_enabled:
                self.toggle_ether()
            return "Ether ON" if self.ether_enabled else "Ether OFF"
        if a == "lead":
            self.lead_ms_var.set(max(0, min(40, int(float(v)))))
            self._on_settings_change()
            return f"Lead: {int(self.lead_ms_var.get())} ms"
        if a == "safe":
            if bool(v) != self.safe_enabled:
                self.toggle_safe_bot()
            return "Safe bot ON" if self.safe_enabled else "Safe bot OFF"
        if a == "safe_solve":
            self.trigger_safe_solve()
            return "Solving..."
        if a == "safe_type":
            if not (self.safe_correct_password or self.safe_last_typed_guess):
                return "No password yet"
            self.trigger_safe_type_password()
            return "Typing..."
        if a == "safe_reset":
            self.reset_safe_state()
            return "Safe reset"
        if a == "refill_at":
            return self.set_refill_at(v)
        if a == "notify_every":
            k = str(v.get("k", "")) if isinstance(v, dict) else "cycles"
            n = self._notify_every_from(v.get("n", 0) if isinstance(v, dict) else v)
            if k == "cycles":
                self.notify_every_var.set(str(n))
            elif k in self.notify_ore_vars:
                self.notify_ore_vars[k].set(str(n))
            else:
                return "Unknown alert"
            self._on_settings_change()
            return f"Alert every {n} {k}" if n else f"{k.capitalize()} alerts off"
        if a == "notify_target":
            self.notify_target_var.set(str(v).strip())
            self._on_settings_change()
            return "Saved"
        if a == "shop_set":
            d = v if isinstance(v, dict) else {}
            return self._shop_set(str(d.get("k", "")), str(d.get("t", "")))
        if a == "test_alert":
            self.test_phone_alert()
            return "Test alert sent"
        if a == "monitor":
            self.monitor_var.set(max(1, int(v)))
            self._on_settings_change()
            return f"Monitor {self.monitor_var.get()}"
        if a == "window":
            (self._show_window if v else self._hide_window)()
            return "Window shown" if v else "Window hidden"
        if a == "quit_game":
            return self.quit_game()
        if a == "restart":
            return self.restart_program()
        return f"Unknown: {a}"

    def quit_game(self) -> str:
        """Close FiveM: F8 -> type quit -> Enter. Run on the Tk thread."""
        hwnd = get_fivem_hwnd()
        if not hwnd:
            return "FiveM not found"
        if self.farm_enabled:
            self.toggle_farm()
        self._mute_hotkeys_until = time.time() + 6.0
        threading.Thread(target=self._quit_game_worker, args=(hwnd,), daemon=True).start()
        return "Closing FiveM..."

    def _quit_game_worker(self, hwnd: int) -> None:
        logging.info("[QUIT] Closing FiveM: F8 -> quit -> Enter")
        focus_window(hwnd)
        time.sleep(0.8)
        press_key_scancode(VK_F8, hold_ms=60.0)
        time.sleep(0.8)
        for ch in "QUIT":
            press_key_scancode(ord(ch), hold_ms=35.0)
            time.sleep(0.06)
        time.sleep(0.2)
        press_key_scancode(0x0D, hold_ms=50.0)
        for _ in range(20):
            time.sleep(1.0)
            if not get_fivem_hwnd():
                logging.info("[QUIT] FiveM closed")
                return
        logging.warning("[QUIT] FiveM still open after 20 s")

    # -----------------------------------------------------------------------
    # System Tray & Hide Window
    # -----------------------------------------------------------------------
    def _build_tray_row(self, parent: tk.Frame) -> None:
        """Window options card (Settings tab)."""
        cb = "#232329"
        body = self._farm_card("Window", pady=(12, 8), parent=parent)

        def _chk(text: str, var: tk.BooleanVar, cmd) -> None:
            tk.Checkbutton(
                body, text=text, variable=var, bg=cb, fg="#E4E4E7", selectcolor="#18181B",
                activebackground=cb, activeforeground="#FFFFFF", font=("Segoe UI", 9),
                cursor="hand2", command=cmd, anchor="w",
            ).pack(fill="x")

        _chk("Tray icon", self.tray_enabled_var, self._on_tray_settings_change)
        _chk("Start hidden", self.start_hidden_var, self._on_tray_settings_change)
        _chk("X button hides the window (keeps running)", self.close_to_tray_var, self._on_tray_settings_change)
        _chk("Always on top", self.topmost_var, self._on_topmost_change)

        row = tk.Frame(body, bg=cb)
        row.pack(fill="x", pady=(6, 0))
        tk.Label(row, text="Show/Hide key:", font=("Segoe UI", 9), fg="#A1A1AA", bg=cb).pack(side="left")
        self.tray_key_lbl = tk.Label(
            row, text=vk_to_name(self.tray_toggle_vk), font=("Segoe UI", 9, "bold"), fg="#38BDF8", bg=cb,
        )
        self.tray_key_lbl.pack(side="left", padx=(4, 8))
        btn = dict(font=("Segoe UI", 8), bg="#3F3F46", fg="#FAFAFA", activebackground="#52525B",
                   activeforeground="#FFFFFF", relief="flat", cursor="hand2", padx=8, pady=1)
        self.tray_bind_btn = tk.Button(row, text="Change", command=lambda: self.start_key_bind("tray"), **btn)
        self.tray_bind_btn.pack(side="left", padx=(0, 4))
        tk.Button(row, text="Off", command=self._clear_window_hotkey, **btn).pack(side="left")
        tk.Button(row, text="Hide now", command=self._hide_window, **btn).pack(side="right")

        if not PYSTRAY_OK:
            tk.Label(
                body, text="Tray icon needs:  pip install pystray   (hide key still works without it)",
                font=("Segoe UI", 8), fg="#FBBF24", bg=cb,
            ).pack(anchor="w", pady=(4, 0))

    def _clear_window_hotkey(self) -> None:
        self.tray_toggle_vk = 0
        self.tray_key_lbl.configure(text="None")
        self._on_tray_settings_change()

    def _on_tray_settings_change(self) -> None:
        self.cfg["tray_enabled"] = bool(self.tray_enabled_var.get())
        self.cfg["start_hidden"] = bool(self.start_hidden_var.get())
        self.cfg["close_to_tray"] = bool(self.close_to_tray_var.get())
        self.cfg["tray_toggle_vk"] = self.tray_toggle_vk
        save_config(self.cfg)
        if self.tray_enabled_var.get():
            self._start_tray()
        else:
            self._stop_tray()

    def _hide_window(self) -> None:
        self.root.withdraw()
        try:
            wrapper = ctypes.windll.user32.GetParent(self.root.winfo_id())
            if wrapper:
                ctypes.windll.user32.ShowWindow(wrapper, 0)
        except Exception:
            pass
        self.window_hidden = True
        logging.info("[TRAY] Window hidden. Show it from the phone%s%s.",
                     f", key {vk_to_name(self.tray_toggle_vk)}" if self.tray_toggle_vk else "",
                     " or the tray icon" if self.tray_icon else "")

    def _show_window(self) -> None:
        self.root.deiconify()
        self.root.lift()
        try:
            self.root.focus_force()
        except Exception:
            pass
        self.window_hidden = False

    def _toggle_window(self) -> None:
        if self.window_hidden:
            self._show_window()
        else:
            self._hide_window()

    def _on_window_close(self) -> None:
        if bool(self.close_to_tray_var.get()):
            self._hide_window()
        else:
            self.on_close()

    def _start_tray(self) -> None:
        if not PYSTRAY_OK or self.tray_icon is not None:
            return
        try:
            if os.path.exists(ICON_PATH):
                img = Image.open(ICON_PATH).convert("RGBA")
            else:
                img = Image.new("RGBA", (64, 64), (56, 189, 248, 255))
        except Exception:
            img = Image.new("RGBA", (64, 64), (56, 189, 248, 255))

        q = self._ui_queue.put
        menu = pystray.Menu(
            pystray.MenuItem(
                lambda item: "Hide window" if not self.window_hidden else "Show window",
                lambda icon, item: q(self._toggle_window), default=True,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                lambda item: "Stop farming" if self.farm_enabled else "Start farming",
                lambda icon, item: q(self.toggle_farm),
            ),
            pystray.MenuItem(
                lambda item: "Resume" if self.farm_paused else "Pause",
                lambda icon, item: q(self._tray_toggle_pause),
                enabled=lambda item: self.farm_enabled,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Restart bot", lambda icon, item: q(self.restart_program)),
            pystray.MenuItem("Exit", lambda icon, item: q(self.on_close)),
        )
        try:
            self.tray_icon = pystray.Icon("farm_tray", img, "Google Chrome", menu)
            threading.Thread(target=self.tray_icon.run, daemon=True).start()
        except Exception as e:
            logging.warning(f"[TRAY] Could not start tray icon: {e}")
            self.tray_icon = None

    def _stop_tray(self) -> None:
        icon = self.tray_icon
        self.tray_icon = None
        if icon is not None:
            try:
                icon.stop()
            except Exception:
                pass
        if self.window_hidden and not PYSTRAY_OK:
            pass

    def _tray_toggle_pause(self) -> None:
        if not self.farm_enabled:
            return
        self.farm_paused = not self.farm_paused
        (play_beep_off if self.farm_paused else play_beep_on)()

    def _update_tray_tooltip(self) -> None:
        icon = self.tray_icon
        if icon is None:
            return
        now = time.time()
        if now - self._tray_tip_t < 2.0:
            return
        self._tray_tip_t = now
        if self.farm_enabled:
            state = "Paused" if self.farm_paused else "Running"
        else:
            state = "Stopped"
        wt = self.trunk_weight_val
        wt_txt = f"{wt:.0f}/{self.trunk_capacity} kg" if wt is not None else f"?/{self.trunk_capacity} kg"
        try:
            icon.title = f"Farm: {state} · {wt_txt}"[:120]
            icon.update_menu()
        except Exception:
            pass

    def _build_global_footer(self) -> None:
        # Options live in the Settings tab; the footer only keeps the update button.
        self._build_tray_row(self.settings_tab)
        cb = "#232329"
        cap = self._farm_card("Screen capture", parent=self.settings_tab)
        for text, var, tip in (
            ("Live preview", self.preview_var, "Show what the bot sees (Ether tab)"),
            ("16:10 bars", self.aspect_16_10_var, "Game set to 16:10 with black bars"),
            ("DXGI fullscreen capture", self.dxgi_allowed_var, "On: needed for Fullscreen. Off: use with Borderless (less GPU load)"),
        ):
            r = tk.Frame(cap, bg=cb)
            r.pack(fill="x")
            tk.Checkbutton(
                r, text=text, variable=var, bg=cb, fg="#E4E4E7", selectcolor="#18181B",
                activebackground=cb, activeforeground="#FFFFFF", font=("Segoe UI", 9),
                cursor="hand2", command=self._on_settings_change,
            ).pack(side="left")
            tk.Label(r, text=tip, font=("Segoe UI", 8), fg="#71717A", bg=cb).pack(side="right")

        adm = self._farm_card("Permissions", parent=self.settings_tab)
        if is_admin():
            tk.Label(adm, text="✔ Running as Admin", font=("Segoe UI", 9, "bold"), fg="#4ADE80", bg=cb).pack(anchor="w")
        else:
            tk.Button(
                adm, text="🛡 Relaunch as Admin", font=("Segoe UI", 9), bg="#7C2D12", fg="#FFEDD5",
                activebackground="#9A3412", activeforeground="#FFFFFF", relief="flat", cursor="hand2",
                padx=8, pady=2, command=self._on_relaunch_admin,
            ).pack(anchor="w")

        footer = tk.Frame(self.root, bg="#18181B", padx=14, pady=6)
        footer.pack(fill="x", side="bottom")
        self.update_btn = tk.Button(
            footer, text="Check for updates", command=self._check_updates_clicked,
            bg="#27272A", fg="#E4E4E7", activebackground="#3F3F46", activeforeground="#FFFFFF",
            relief="flat", font=("Segoe UI", 8), padx=8, bd=0, cursor="hand2",
        )
        self.update_btn.pack(side="right")

    # -----------------------------------------------------------------------
    # Settings & UI Callbacks
    # -----------------------------------------------------------------------
    def _apply_topmost(self) -> None:
        self.root.attributes("-topmost", bool(self.topmost_var.get()))

    def _on_topmost_change(self) -> None:
        self._apply_topmost()
        self._on_settings_change()

    def _format_ratio_plan_text(self) -> str:
        c = self.ratio_counts
        return f"1:2:4 → 🟨{c['gold']*40}kg  ⬜{c['iron']*40}kg  🟫{c['copper']*40}kg"

    def _get_next_ratio_ore(self) -> Optional[str]:
        c = self.ratio_counts
        if self.gold_count < c["gold"] * 40:
            return "gold"
        if self.iron_count < c["iron"] * 40:
            return "iron"
        if self.copper_count < c["copper"] * 40:
            return "copper"
        return None

    def _on_trunk_weight_apply(self, _unused: object = None) -> None:
        raw = self.trunk_weight_input_var.get().strip()
        try:
            val = max(40, int(float(raw)))
        except ValueError:
            self.trunk_weight_input_var.set(str(self.trunk_capacity))
            return
        self.trunk_capacity = val
        self.trunk_weight_input_var.set(str(val))
        self.ratio_plan, self.ratio_counts = compute_ratio_plan(val)
        self.ratio_ore_idx = 0
        self.cfg["farm_trunk_capacity"] = val
        save_config(self.cfg)
        if hasattr(self, "ratio_plan_lbl"):
            self.ratio_plan_lbl.configure(text=self._format_ratio_plan_text())
        if hasattr(self, "trunk_progress"):
            self.trunk_progress.configure(maximum=val)
        if hasattr(self, "trunk_val_lbl"):
            cur_wt = self.trunk_weight_val if self.trunk_weight_val is not None else 0.0
            self.trunk_val_lbl.configure(text=f"{cur_wt:.0f} / {val} kg")
        if hasattr(self, "chk_notify_full"):
            self.chk_notify_full.configure(text=f"✅ แจ้งเตือนเมื่อท้ายรถเต็ม {val}/{val} kg (ฟาร์มเสร็จแล้ว)")
        if hasattr(self, "farm_hint_lbl"):
            self.farm_hint_lbl.configure(text="F10 pause  ·  F12 stop")

    def _snapshot_toggle_states(self) -> Dict[str, bool]:
        return {
            "auto_eat": bool(self.auto_eat_var.get()),
            "auto_stress": bool(self.auto_stress_var.get()),
            "auto_switch": bool(self.auto_switch_var.get()),
            "sound_alert": bool(self.sound_alert_var.get()),
            "notify_enabled": bool(self.notify_enabled_var.get()),
            "notify_on_error": bool(self.notify_on_error_var.get()),
            "notify_on_full": bool(self.notify_on_full_var.get()),
            "notify_on_process_done": bool(self.notify_on_process_done_var.get()),
            "notify_screenshot": bool(self.notify_screenshot_var.get()),
            "safe_press_enter": bool(self.safe_press_enter_var.get()),
            "preview": bool(self.preview_var.get()),
            "topmost": bool(self.topmost_var.get()),
            "aspect_16_10": bool(self.aspect_16_10_var.get()),
            "dxgi": bool(self.dxgi_var.get()),
            "auto_precursor": bool(self.auto_precursor_var.get()),
        }

    def _refresh_toggle_effects(self) -> None:
        if hasattr(self, "chk_eat"):
            on = bool(self.auto_eat_var.get())
            self.chk_eat.configure(
                text="Auto eat · key 6" if on else "Auto eat · OFF",
                fg="#38BDF8" if on else "#71717A",
            )
        if hasattr(self, "chk_stress"):
            on = bool(self.auto_stress_var.get())
            self.chk_stress.configure(
                text="Auto de-stress · key 7" if on else "Auto de-stress · OFF",
                fg="#C084FC" if on else "#71717A",
            )
        if hasattr(self, "chk_autoswitch"):
            on = bool(self.auto_switch_var.get())
            self.chk_autoswitch.configure(
                text="Auto Alt-Tab to FiveM to store ore" if on else "Auto Alt-Tab — OFF",
                fg="#4ADE80" if on else "#71717A",
            )
        if hasattr(self, "chk_soundalert"):
            on = bool(self.sound_alert_var.get())
            self.chk_soundalert.configure(
                text="Beep sounds" if on else "Beep sounds — OFF",
                fg="#4ADE80" if on else "#71717A",
            )
        if hasattr(self, "chk_notify"):
            on = bool(self.notify_enabled_var.get())
            self.chk_notify.configure(
                text="🟢 Phone Alert: ON (เปิดใช้งานแจ้งเตือนเข้ามือถือ)" if on else "🔴 Phone Alert: OFF (ปิดใช้งานแจ้งเตือน)",
                fg="#4ADE80" if on else "#FB7185",
            )

    def _on_farm_mode_change(self) -> None:
        self.cfg["farm_mode"] = self.farm_mode_var.get()
        save_config(self.cfg)
        self._sync_ratio_plan_visibility()
        play_beep_on()

    def _sync_ratio_plan_visibility(self) -> None:
        if not hasattr(self, "ratio_plan_lbl"):
            return
        if self.farm_mode_var.get() == "ratio":
            if not self.ratio_plan_lbl.winfo_ismapped():
                self.ratio_plan_lbl.pack(anchor="w", pady=(6, 0))
        else:
            self.ratio_plan_lbl.pack_forget()

    def set_vital_pct(self, eat: Optional[object] = None, stress: Optional[object] = None) -> str:
        """Set 'eat when food <= X%' / 'de-stress when stress >= Y%'. Tk thread only."""
        msg = []
        if eat is not None:
            v = max(1, min(99, int(float(eat))))
            self.vital_eat_thresh = v / 100.0
            self.cfg["eat_at_pct"] = v
            self.eat_pct_var.set(str(v))
            msg.append(f"Eat at food <= {v}%")
        if stress is not None:
            v = max(1, min(99, int(float(stress))))
            self.vital_stress_thresh = v / 100.0
            self.cfg["stress_at_pct"] = v
            self.stress_pct_var.set(str(v))
            msg.append(f"De-stress at stress >= {v}%")
        save_config(self.cfg)
        self._refresh_toggle_effects()
        return "  ·  ".join(msg) or "Nothing changed"

    def set_refill_at(self, n: object) -> str:
        """Refill food/stress from the trunk when <= n are left in the bag (0-9). Tk thread only."""
        try:
            v = max(0, min(9, int(float(str(n).strip()))))
        except ValueError:
            self.refill_at_var.set(str(self.vital_refill_at))
            return "Not a number"
        self.vital_refill_at = v
        self.refill_at_var.set(str(v))
        if self.cfg.get("vital_refill_at") != v:
            self.cfg["vital_refill_at"] = v
            save_config(self.cfg)
            logging.info(f"[ITEMS] Refill when <= {v} left")
        return f"Refill when {v} or less left"

    def _on_vital_pct_entry(self, _e: object = None) -> None:
        try:
            self.set_vital_pct(self.eat_pct_var.get(), self.stress_pct_var.get())
        except ValueError:
            self.eat_pct_var.set(str(round(self.vital_eat_thresh * 100)))
            self.stress_pct_var.set(str(round(self.vital_stress_thresh * 100)))

    def _on_settings_change(self, _unused: object = None) -> None:
        cur_toggles = self._snapshot_toggle_states()
        prev_toggles = getattr(self, "_prev_toggle_states", None)
        if prev_toggles is not None:
            for k, new_val in cur_toggles.items():
                if prev_toggles.get(k) != new_val:
                    if new_val:
                        play_beep_on()
                    else:
                        play_beep_off()
                    break
        self._prev_toggle_states = cur_toggles
        self._refresh_toggle_effects()

        lead = float(self.lead_ms_var.get())
        self.lead_val_lbl.configure(text=f"{lead:.0f} ms")
        self.cfg["ether_enabled"] = self.ether_enabled
        self.cfg["toggle_vk"] = self.ether_toggle_vk
        self.cfg["lead_ms"] = lead
        self.cfg["monitor"] = int(self.monitor_var.get())
        self.cfg["aspect_mode"] = "16:10" if bool(self.aspect_16_10_var.get()) else "16:9"
        self.cfg["fullscreen_dxgi"] = bool(self.dxgi_var.get())
        self.cfg["dxgi_allowed"] = bool(self.dxgi_allowed_var.get())
        self.cfg["auto_precursor"] = bool(self.auto_precursor_var.get())
        if hasattr(self, "mkt_on_var"):
            self.cfg["market_on"] = bool(self.mkt_on_var.get())
            self.cfg["market_every_min"] = int(self.mkt_every)
        if not bool(self.dxgi_var.get()) and hasattr(self, "dxgi_capturer"):
            self.dxgi_capturer.stop()
        self.cfg["show_preview"] = bool(self.preview_var.get())
        self.cfg["always_on_top"] = bool(self.topmost_var.get())
        self.cfg["farm_mode"] = self.farm_mode_var.get()
        self.cfg["farm_toggle_vk"] = self.farm_toggle_vk
        self.cfg["auto_eat_enabled"] = bool(self.auto_eat_var.get())
        self.cfg["auto_stress_enabled"] = bool(self.auto_stress_var.get())
        self.cfg["auto_switch_enabled"] = bool(self.auto_switch_var.get())
        self.cfg["sound_alert_enabled"] = bool(self.sound_alert_var.get())
        self.cfg["notify_enabled"] = bool(self.notify_enabled_var.get())
        self.cfg["notify_target"] = self.notify_target_var.get().strip()
        self.cfg["notify_on_error"] = bool(self.notify_on_error_var.get())
        self.cfg["notify_on_full"] = bool(self.notify_on_full_var.get())
        self.cfg["notify_on_process_done"] = bool(self.notify_on_process_done_var.get())
        self.cfg["notify_screenshot"] = bool(self.notify_screenshot_var.get())
        self.cfg["notify_every_cycles"] = self._notify_every_from(self.notify_every_var.get())
        self.notify_every_var.set(str(self.cfg["notify_every_cycles"]))
        for k, var in self.notify_ore_vars.items():
            self.cfg[f"notify_every_{k}"] = self._notify_every_from(var.get())
            var.set(str(self.cfg[f"notify_every_{k}"]))
        self.cfg["safe_enabled"] = self.safe_enabled
        self.cfg["safe_toggle_vk"] = self.safe_toggle_vk
        self.cfg["safe_type_vk"] = self.safe_type_vk
        self.cfg["safe_press_enter"] = bool(self.safe_press_enter_var.get())
        if hasattr(self, "tray_toggle_vk"):
            self.cfg["tray_toggle_vk"] = self.tray_toggle_vk
        if not self.auto_switch_var.get() and hasattr(self, "bg_capturer") and self.bg_capturer.running:
            self.bg_capturer.stop()
        save_config(self.cfg)

    def _on_relaunch_admin(self) -> None:
        if relaunch_as_admin():
            self.on_close()

    def toggle_ether(self) -> None:
        self.ether_enabled = not self.ether_enabled
        if self.ether_enabled:
            play_beep_on()
        else:
            play_beep_off()
        self._update_ether_status_banner()
        self._on_settings_change()

    def toggle_farm(self) -> None:
        self.farm_enabled = not self.farm_enabled
        self.farm_paused = False
        self.consecutive_failures = 0
        if self.farm_enabled:
            play_beep_on()
            self.farm_status_text = "Farming started! Initializing..."
        else:
            play_beep_off()
            self.farm_status_text = "Stopped by user."
            if hasattr(self, "bg_capturer"):
                self.bg_capturer.stop()

    def _ore_count_text(self) -> str:
        lines = [f"{ORE_ICONS[k]} {ORE_LABELS.get(k, k)}: **{self.trunk_ore[k]}**" for k in ORE_ICONS]
        wt = self.trunk_weight_val
        lines.append(f"⚖ Trunk: {'?' if wt is None else round(float(wt))} / {self.trunk_capacity} kg")
        return "\n".join(lines)

    def _post_ore_channel(self, text: str) -> None:
        token = self.discord_token_var.get().strip()
        ch = self.ore_channel_id
        if not (token and ch):
            return

        def _send() -> None:
            try:
                st, data = discord_api(token, "POST", f"/channels/{ch}/messages", {"content": text[:1900]})
                if st != 200:
                    logging.warning(f"[ORE] Post to #ore-count failed: {discord_error_hint(st, data)}")
            except Exception as e:
                logging.warning(f"[ORE] Post to #ore-count failed: {e}")

        threading.Thread(target=_send, daemon=True).start()

    def _ore_round_stored(self, round_ore: Dict[str, int]) -> None:
        """Called after the trunk closes. Adds this round to the trunk tally and posts it."""
        got = {k: v for k, v in round_ore.items() if v > 0}
        if not got:
            return
        with self._ore_lock:
            for k, v in got.items():
                self.trunk_ore[k] = self.trunk_ore.get(k, 0) + v
            snap = dict(self.trunk_ore)
        try:
            with open(ORE_COUNT_PATH, "w", encoding="utf-8") as fh:
                json.dump(snap, fh)
        except Exception as e:
            logging.warning(f"[ORE] Could not save ore_count.json: {e}")
        this = "  ".join(f"{ORE_ICONS.get(k, '')} +{v} {ORE_LABELS.get(k, k)}" for k, v in got.items())
        logging.info(f"[ORE] Stored this round: {got} -> trunk {snap}")
        self._post_ore_channel(f"📦 **Stored this round:** {this}\n\n🚚 **In trunk now:**\n{self._ore_count_text()}")

    def reset_trunk_ore(self, announce: bool = True) -> None:
        with self._ore_lock:
            self.trunk_ore = {k: 0 for k in ORE_ICONS}
        try:
            with open(ORE_COUNT_PATH, "w", encoding="utf-8") as fh:
                json.dump(self.trunk_ore, fh)
        except Exception:
            pass
        logging.info("[ORE] Trunk ore count reset")
        if announce:
            self._post_ore_channel("🔄 **Ore count reset to 0.**")

    def reset_ore_count(self) -> None:
        self.reset_trunk_ore()
        self.batches_completed = 0
        self.copper_count = 0
        self.gold_count = 0
        self.iron_count = 0
        self.diamond_count = 0
        self.trunk_weight_val = 0.0
        self.cycle_ore_idx = 0
        self.ratio_ore_idx = 0
        self.farm_batches_lbl.configure(text="Cycles: 0")
        self.trunk_val_lbl.configure(text=f"0 / {self.trunk_capacity} kg")
        self.trunk_progress.configure(value=0)
        self.ores_breakdown_lbl.configure(text="🟫 Copper: 0   🟨 Gold: 0   ⬜ Iron: 0   💎 Diamond: 0")
        self.farm_status_text = "Ore counts & trunk weight reset to 0."
        self.farm_sub_status_lbl.configure(text=self.farm_status_text)

    def start_key_bind(self, target: str) -> None:
        if self.binding_mode:
            return
        self.binding_mode = target
        if target == "ether":
            self.ether_bind_btn.configure(text="Press key...", bg="#0284C7")
            self.ether_key_lbl.configure(text="[Waiting...]", fg="#FBBF24")
        elif target == "farm":
            self.farm_bind_btn.configure(text="Press key...", bg="#0284C7")
            self.farm_key_lbl.configure(text="[Waiting...]", fg="#FBBF24")
        elif target == "safe_toggle":
            self.safe_bind_toggle_btn.configure(text="Press key...", fg="#FBBF24")
        elif target == "safe_type":
            self.safe_bind_type_btn.configure(text="...", fg="#FBBF24")
        elif target == "tray":
            self.tray_bind_btn.configure(text="Press key...", bg="#0284C7")
            self.tray_key_lbl.configure(text="[Waiting...]", fg="#FBBF24")

    def _update_ether_status_banner(self) -> None:
        if self.ether_enabled:
            self.ether_status_frame.configure(bg="#0F291E", highlightbackground="#22C55E")
            self.ether_status_dot.configure(
                text="🟢 MINIGAME MACRO ON — DETECTED!" if self.minigame_visible else "🟢 MINIGAME MACRO ON — LISTENING",
                fg="#4ADE80",
                bg="#0F291E",
            )
            self.ether_sub_status_lbl.configure(
                text=f"Press [{vk_to_name(self.ether_toggle_vk)}] anytime in-game to pause",
                bg="#0F291E",
            )
            self.ether_toggle_btn.configure(
                text="🟢 ETHER IS ON",
                bg="#16A34A",
                fg="#FFFFFF",
                activebackground="#22C55E",
            )
        else:
            self.ether_status_frame.configure(bg="#27171A", highlightbackground="#F43F5E")
            self.ether_status_dot.configure(text="🔴 MINIGAME MACRO OFF (PAUSED)", fg="#FB7185", bg="#27171A")
            self.ether_sub_status_lbl.configure(
                text=f"Press [{vk_to_name(self.ether_toggle_vk)}] anytime in-game to resume",
                bg="#27171A",
            )
            self.ether_toggle_btn.configure(
                text="🔴 ETHER IS OFF",
                bg="#DC2626",
                fg="#FFFFFF",
                activebackground="#EF4444",
            )

    def _update_farm_status_banner(self) -> None:
        if self.farm_enabled:
            if self.farm_paused:
                self.farm_status_frame.configure(bg="#2A2010", highlightbackground="#F59E0B")
                self.farm_status_dot.configure(text="⏸ PAUSED  —  press F10 to resume", fg="#FBBF24", bg="#2A2010")
                self.farm_sub_status_lbl.configure(bg="#2A2010")
                self.farm_toggle_btn.configure(
                    text="■  STOP FARMING",
                    bg="#D97706",
                    fg="#FFFFFF",
                    activebackground="#F59E0B",
                )
            else:
                self.farm_status_frame.configure(bg="#0F291E", highlightbackground="#22C55E")
                self.farm_status_dot.configure(text="● RUNNING", fg="#4ADE80", bg="#0F291E")
                self.farm_sub_status_lbl.configure(text=self.farm_status_text, bg="#0F291E")
                self.farm_toggle_btn.configure(
                    text="■  STOP FARMING",
                    bg="#DC2626",
                    fg="#FFFFFF",
                    activebackground="#EF4444",
                )
        else:
            self.farm_status_frame.configure(bg="#232329", highlightbackground="#3F3F46")
            self.farm_status_dot.configure(text="● STOPPED", fg="#A1A1AA", bg="#232329")
            self.farm_sub_status_lbl.configure(text=self.farm_status_text, bg="#232329")
            self.farm_toggle_btn.configure(
                text="▶  START FARMING",
                bg="#16A34A",
                fg="#FFFFFF",
                activebackground="#22C55E",
            )

    @staticmethod
    def _notify_every_from(raw: object) -> int:
        try:
            return max(0, min(999, int(str(raw).strip() or 0)))
        except (TypeError, ValueError):
            return 0

    def _count_of(self, k: str) -> int:
        if k == "cycles":
            return int(self.batches_completed)
        return int(getattr(self, f"{k}_count", 0) or 0)

    # ---- Food / stress item counts and refill ----
    VITAL_ITEM_NAMES = {"food": "ปิ่นโต (food, key 6)", "stress": "ชานมไข่มุก (stress, key 7)"}

    def _vital_on(self, k: str) -> bool:
        return bool((self.auto_eat_var if k == "food" else self.auto_stress_var).get())

    def _vital_set_count(self, k: str, n: Optional[int]) -> None:
        if n is None:
            return
        if n > 0:
            self.vital_fail[k] = 0
        if self.vital_count.get(k) != n:
            logging.info(f"[ITEMS] {self.VITAL_ITEM_NAMES[k]} in bag: {n}")
        self.vital_count[k] = n

    def _vital_read_counts(self, vision: "FarmVision", frame: np.ndarray, roi) -> None:
        """Reads both item counts from an open inventory (only items that are seen)."""
        for k in ("food", "stress"):
            m = vision.find_vital_item(frame, k, roi)
            if m is not None:
                self._vital_set_count(k, vision.read_slot_count(frame, m.center_x, m.center_y))

    def _vital_try_press(self, k: str) -> bool:
        """Call right before pressing 6/7. False = don't press (item is out)."""
        if self.vital_count.get(k) == 0:
            return False
        # Pressed twice and the ring did not change: maybe a menu was open or an animation was
        # playing. Don't guess "run out" (only a 0 read from the bag means that): wait 60 s, try again.
        wait_until = self.__dict__.setdefault("_vital_wait_until", {})
        now = time.time()
        if now < wait_until.get(k, 0.0):
            return False
        self.vital_fail[k] += 1
        if self.vital_fail[k] >= 3:
            logging.warning(f"[ITEMS] {self.VITAL_ITEM_NAMES[k]}: pressing did nothing twice -> waiting 60 s, then trying again")
            wait_until[k] = now + 60.0
            self.vital_fail[k] = 0
            return False
        if self.vital_count.get(k) is not None:
            self.vital_count[k] = max(0, int(self.vital_count[k]) - 1)
        return True

    def _vital_ok(self, k: str) -> None:
        """The ring is fine again: the last press worked."""
        self.vital_fail[k] = 0

    def _vital_need_refill(self) -> bool:
        return any(self._vital_on(k) and self.vital_count.get(k) is not None and self.vital_count[k] <= self.vital_refill_at
                   and not self.vital_no_spare[k] for k in ("food", "stress"))

    def _vital_alert_none(self, k: str) -> None:
        logging.warning(f"[ITEMS] No spare {self.VITAL_ITEM_NAMES[k]} in the trunk")
        now = time.time()
        if bool(self.notify_on_error_var.get()) and now - self.vital_alert_t[k] > 1800:
            self.vital_alert_t[k] = now
            left = self.vital_count.get(k)
            self.trigger_phone_alert(
                f"🍱 No spare {'food' if k == 'food' else 'stress item'} in trunk",
                f"{self.VITAL_ITEM_NAMES[k]}: {left if left is not None else '?'} left in the bag and none in the trunk.\n"
                "The bot keeps farming. Put more in the trunk.",
            )

    def _cycle_notify(self) -> None:
        """Phone alert each time cycles / an ore count passes a multiple of N (0 = off)."""
        last_all = getattr(self, "_cn_last", None)
        now_all = {k: self._count_of(k) for k in ("cycles",) + NOTIFY_ORE_KEYS}
        self._cn_last = now_all
        if last_all is None or not self.farm_enabled:
            return
        lines = []
        for k, done in now_all.items():
            last = last_all.get(k, 0)
            every = self._notify_every_from(self.cfg.get(f"notify_every_{k}", 0))
            if every <= 0 or done <= last or done // every == last // every:
                continue  # off, no change, counts reset, or no new multiple of N
            lines.append((k, done))
        if not lines:
            return
        icon = {"cycles": "🔁", **ORE_ICONS}
        title = " · ".join(f"{icon.get(k, '')} {n} {k if k == 'cycles' else k.capitalize()}" for k, n in lines)
        wt = self.trunk_weight_val
        msg = (f"Collected so far on this PC: {title}\n"
               f"Trunk: {'?' if wt is None else round(float(wt))}/{self.trunk_capacity} kg")
        logging.info(f"[NOTIFY] Count alert: {title}")
        self.trigger_phone_alert(title, msg, None)

    FARM_WATCHDOG_SECS = 20 * 60  # a round normally takes 3-5 min (slowest seen ~15 min)

    def _farm_watchdog(self) -> None:
        """Whatever step the farm hangs in: if no round finishes for 20 min while farming,
        stop the farm and send a phone alert with the last screen the bot saw."""
        now = time.time()
        key = (self.farm_enabled, self.farm_paused, self.batches_completed)
        if key != getattr(self, "_wd_key", None):
            self._wd_key = key
            self._wd_t = now
            return
        if not self.farm_enabled or self.farm_paused or now - self._wd_t < self.FARM_WATCHDOG_SECS:
            return
        mins = int((now - self._wd_t) // 60)
        step = self.farm_status_text
        logging.warning(f"[FARM] Watchdog: no round finished for {mins} min. Stopping farm. Last step: {step}")
        if bool(self.notify_on_error_var.get()):
          self.trigger_phone_alert(
            "⚠️ Farm stuck - stopped",
            f"No farm round finished for {mins} min, so the farm was stopped.\nLast step: {step}\n"
            f"Completed cycles: {self.batches_completed}",
            _DEBUG_LAST_FRAME[0],
        )
        self.toggle_farm()  # farm is on, so this turns it off
        self.farm_status_text = f"Stopped by watchdog: no round finished for {mins} min"

    def _schedule_ui_refresh(self) -> None:
        if not self.running:
            return

        self._drain_ui_queue()
        self._update_tray_tooltip()
        self._farm_watchdog()
        self._cycle_notify()
        # DXGI follows the automations: any on -> DXGI on, all off -> DXGI off.
        want_dxgi = bool(self.ether_enabled or self.farm_enabled or self.safe_enabled
                         or self.auto_precursor_var.get()) and bool(self.dxgi_allowed_var.get())
        if bool(self.dxgi_var.get()) != want_dxgi:
            self.dxgi_var.set(want_dxgi)
            if isinstance(getattr(self, "_prev_toggle_states", None), dict):
                self._prev_toggle_states["dxgi"] = want_dxgi  # no extra beep for the auto switch
            logging.info(f"[DXGI] Auto {'ON' if want_dxgi else 'OFF'} (automation {'on' if want_dxgi else 'off'})")
            self._on_settings_change()
        try:
            self._refresh_shop_tab()
            self._refresh_autoe_tab()
        except Exception:
            pass

        if not self.binding_mode:
            self.ether_key_lbl.configure(text=vk_to_name(self.ether_toggle_vk), fg="#38BDF8")
            self.ether_bind_btn.configure(text="Change Key...", bg="#3F3F46")
            self.farm_key_lbl.configure(text=vk_to_name(self.farm_toggle_vk), fg="#38BDF8")
            self.farm_bind_btn.configure(text="Change Key...", bg="#3F3F46")
            if hasattr(self, "tray_key_lbl"):
                self.tray_key_lbl.configure(text=vk_to_name(self.tray_toggle_vk), fg="#38BDF8")
                self.tray_bind_btn.configure(text="Change", bg="#3F3F46")
            if hasattr(self, "safe_bind_toggle_btn"):
                self.safe_bind_toggle_btn.configure(text="⚙ Set Key", fg="#38BDF8")
                self.safe_bind_type_btn.configure(text="⚙", fg="#38BDF8")
                self.safe_type_btn.configure(text=f"⌨ Type Safe ({vk_to_name(self.safe_type_vk)})")

        if self.safe_reset_deadline is not None and hasattr(self, "safe_timer_label"):
            remaining = int(self.safe_reset_deadline - time.time())
            if remaining <= 0:
                self.reset_safe_state()
            else:
                mins, secs = divmod(remaining, 60)
                self.safe_timer_label.configure(
                    text=f"⏱ Auto-reset in {mins:02d}:{secs:02d}",
                    fg="#ffa502" if remaining <= 60 else "#2ed573",
                )

        self._update_ether_status_banner()
        self._update_farm_status_banner()

        # Update stats
        self.hits_lbl.configure(text=f"Hits: {self.total_hits}")
        self.last_hit_lbl.configure(text=f"Last: {self.last_hit_info}")
        self.fps_lbl.configure(text=f"{self.fps_val:.0f} FPS" if self.ether_enabled else "Paused")

        self.farm_batches_lbl.configure(text=f"Cycles: {self.batches_completed}")
        self.ores_breakdown_lbl.configure(
            text=f"🟫 Copper: {self.copper_count}   🟨 Gold: {self.gold_count}   ⬜ Iron: {self.iron_count}   💎 Diamond: {self.diamond_count}"
        )
        cur_mode = self.farm_mode_var.get()
        if cur_mode == "cycle":
            self.farm_cur_ore_lbl.configure(text=f"Next: {ORE_LABELS[ORES[self.cycle_ore_idx % len(ORES)]]}")
        elif cur_mode == "ratio":
            nxt = self._get_next_ratio_ore()
            if nxt:
                cur_amt = {"gold": self.gold_count, "iron": self.iron_count, "copper": self.copper_count}[nxt]
                tgt_amt = self.ratio_counts[nxt] * 40
                self.farm_cur_ore_lbl.configure(text=f"Next: {ORE_LABELS[nxt]} {cur_amt}/{tgt_amt}")
            else:
                self.farm_cur_ore_lbl.configure(text="Ratio Plan Complete!")
        else:
            self.farm_cur_ore_lbl.configure(text=f"Target: {ORE_LABELS.get(cur_mode, cur_mode)}")

        deposited_kg = float(self.copper_count + self.gold_count + self.iron_count)
        # Real bar reading wins; fall back to session count only before the first read
        if self.trunk_weight_val is not None:
            display_wt = min(float(self.trunk_capacity), float(self.trunk_weight_val))
        else:
            display_wt = min(float(self.trunk_capacity), deposited_kg)
        self.trunk_val_lbl.configure(text=f"{display_wt:.0f} / {self.trunk_capacity} kg")
        self.trunk_progress.configure(value=display_wt)

        if self.preview_var.get() and self.latest_preview_pil is not None:
            self.preview_photo = ImageTk.PhotoImage(self.latest_preview_pil)
            self.preview_canvas.configure(image=self.preview_photo, text="")
        elif not self.preview_var.get():
            self.preview_canvas.configure(image="", text="Live Preview Disabled")

        # Update Vitals Card UI
        if self.live_food_ratio is not None:
            fpct = int(round(self.live_food_ratio * 100))
            if fpct <= 25:
                self.live_food_lbl.configure(text=f"🍔 {fpct}%  LOW", fg="#EF4444")
            else:
                self.live_food_lbl.configure(text=f"🍔 {fpct}%", fg="#38BDF8")
        else:
            self.live_food_lbl.configure(text="🍔 scanning...", fg="#71717A")

        if self.live_stress_ratio is not None:
            spct = int(round(self.live_stress_ratio * 100))
            if spct >= 75:
                self.live_stress_lbl.configure(text=f"🧠 {spct}%  HIGH", fg="#F43F5E")
            else:
                self.live_stress_lbl.configure(text=f"🧠 {spct}%", fg="#C084FC")
        else:
            self.live_stress_lbl.configure(text="🧠 scanning...", fg="#71717A")

        self.vital_action_lbl.configure(text=self.vital_action_text)

        # Update FiveM detection & background capturer target every ~1 sec (20 ticks of 50ms)
        self.fivem_poll_counter = getattr(self, "fivem_poll_counter", 0) + 1
        if self.fivem_poll_counter >= 20:
            self.fivem_poll_counter = 0
            fivem_hwnd = get_fivem_hwnd()
            if fivem_hwnd:
                self.fivem_detected = True
                if hasattr(self, "fivem_status_lbl"):
                    self.fivem_status_lbl.configure(text="● FiveM found", fg="#4ADE80")
                # Window recorder (yellow border on Win10) only while farming AND FiveM is behind another app.
                need_bg = (
                    self.auto_switch_var.get()
                    and self.farm_enabled
                    and user32.GetForegroundWindow() != fivem_hwnd
                )
                if need_bg:
                    if not self.bg_capturer.running or self.bg_capturer.target_hwnd != fivem_hwnd:
                        self.bg_capturer.update_target(fivem_hwnd)
                elif self.bg_capturer.running:
                    self.bg_capturer.stop()
            else:
                self.fivem_detected = False
                if hasattr(self, "fivem_status_lbl"):
                    self.fivem_status_lbl.configure(text="○ FiveM not found", fg="#A1A1AA")
                if self.bg_capturer.running:
                    self.bg_capturer.stop()

        self.root.after(50, self._schedule_ui_refresh)

    def _check_updates_clicked(self) -> None:
        if self.farm_enabled:
            self.update_btn.config(text="Stop the farm first")
            self.root.after(2500, lambda: self.update_btn.config(text="Check for updates"))
            return
        self.update_btn.config(text="Checking...", state="disabled")

        def work() -> None:
            try:
                import updater
                if not os.path.exists(updater.SETTINGS):
                    result = "no_cfg"
                else:
                    with open(updater.SETTINGS, "r", encoding="utf-8") as f:
                        has_repo = bool(str(json.load(f).get("repo", "")).strip())
                    if not has_repo:
                        result = "no_cfg"
                    else:
                        result = "updated" if updater.check_and_update(logging.info) else "latest"
            except Exception as e:
                logging.info("[UPDATE] Failed: %s", e)
                result = "error"
            self.root.after(0, lambda: self._update_done(result))

        threading.Thread(target=work, daemon=True).start()

    def _update_done(self, result: str) -> None:
        labels = {
            "updated": "Updated! Restarting...",
            "latest": "Already up to date",
            "no_cfg": "Set repo in update.json",
            "error": "Update failed (see farm.log)",
        }
        self.update_btn.config(text=labels.get(result, "Done"), state="normal")
        if result == "updated":
            self.restart_program()
        else:
            self.root.after(3000, lambda: self.update_btn.config(text="Check for updates"))

    def restart_program(self) -> str:
        """Start a fresh copy of the bot (loads code updates), then close this one. Tk thread."""
        import py_compile
        script = os.path.abspath(__file__)
        try:
            py_compile.compile(script, doraise=True)
        except Exception as e:
            logging.warning(f"[APP] Restart cancelled, code has an error: {e}")
            return "Restart cancelled: the new code has an error. Bot keeps running."
        logging.info("[APP] Restarting...")
        self.root.after(1500, self._do_restart)
        return "Restarting bot... back in about 10 s"

    def _do_restart(self) -> None:
        import subprocess
        script = os.path.abspath(__file__)
        exe = sys.executable
        if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
            exe = exe[:-10] + "pythonw.exe"
        try:
            subprocess.Popen([exe, script, "--restarted", "--no-elevate"], cwd=APP_DIR,
                             creationflags=0x00000008 | 0x00000200, close_fds=True)
        except Exception as e:
            logging.warning(f"[APP] Restart failed: {e}")
            return
        threading.Timer(3.0, lambda: os._exit(0)).start()  # make sure this copy really exits
        self.on_close()

    def on_close(self) -> None:
        self.running = False
        self.farm_enabled = False
        self._stop_tray()
        if hasattr(self, "bg_capturer"):
            self.bg_capturer.stop()
        if hasattr(self, "dxgi_capturer"):
            self.dxgi_capturer.stop()
        self.root.destroy()

    # -----------------------------------------------------------------------
    # Clip Simulation
    # -----------------------------------------------------------------------
    def start_clip_simulation(self) -> None:
        if self.simulating_clip:
            return
        clip_path = os.path.join(APP_DIR, "real clip.mp4")
        if not os.path.exists(clip_path):
            self.ether_sub_status_lbl.configure(text="real clip.mp4 not found in folder")
            return
        self.simulating_clip = True
        self.test_btn.configure(state="disabled", text="Simulating clip...")
        threading.Thread(target=self._run_clip_sim_thread, args=(clip_path,), daemon=True).start()

    def _run_clip_sim_thread(self, clip_path: str) -> None:
        try:
            cap = cv2.VideoCapture(clip_path)
            vid_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            vid_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = cap.get(cv2.CAP_PROP_FPS) or 100.0
            x1, y1, x2, y2 = get_scaled_roi(vid_w, vid_h)
            sim_bot = MinigameBot(x2 - x1, y2 - y1, lead_ms=float(self.lead_ms_var.get()), dry_run=True)

            idx = 0
            while self.running and self.simulating_clip:
                ret, frame = cap.read()
                if not ret:
                    break
                roi = frame[y1:y2, x1:x2]
                t = idx / fps
                det, triggered = sim_bot.step(roi, t)
                self.minigame_visible = det.active
                if triggered:
                    self.total_hits += 1
                    self.last_hit_info = f"vx={sim_bot.vx:+.0f}px/s (Clip)"
                if self.preview_var.get() and idx % 2 == 0:
                    self.latest_preview_pil = render_preview_image(roi, det, sim_bot, triggered)
                idx += 1
                time.sleep(1.0 / fps)
            cap.release()
        finally:
            self.simulating_clip = False
            self.minigame_visible = False
            if self.running:
                self.test_btn.configure(state="normal", text="▶ Test on 'real clip.mp4'")

    # -----------------------------------------------------------------------
    # Worker 1: Ether Minigame Capture Loop
    # -----------------------------------------------------------------------
    def _ether_capture_loop(self) -> None:
        mss_cls = getattr(mss, "MSS", mss.mss)
        toggle_was_down = False
        farm_toggle_was_down = False
        safe_toggle_was_down = False
        safe_type_was_down = False
        f10_was_down = False
        f12_was_down = False
        f6_was_down = False
        tray_was_down = False

        with mss_cls() as sct:
            mon_idx = min(max(1, int(self.monitor_var.get())), len(sct.monitors) - 1)
            mon = sct.monitors[mon_idx]
            cur_am = "16:10" if bool(self.aspect_16_10_var.get()) else "16:9"
            rx1, ry1, rx2, ry2 = get_scaled_roi(mon["width"], mon["height"], aspect_mode=cur_am)
            grab_box = {
                "left": mon["left"] + rx1,
                "top": mon["top"] + ry1,
                "width": rx2 - rx1,
                "height": ry2 - ry1,
            }
            bot = MinigameBot(grab_box["width"], grab_box["height"], lead_ms=float(self.lead_ms_var.get()), dry_run=False)

            fps_t0 = time.perf_counter()
            fps_frames = 0

            while self.running:
                new_am = "16:10" if bool(self.aspect_16_10_var.get()) else "16:9"
                if new_am != cur_am:
                    cur_am = new_am
                    rx1, ry1, rx2, ry2 = get_scaled_roi(mon["width"], mon["height"], aspect_mode=cur_am)
                    grab_box = {
                        "left": mon["left"] + rx1,
                        "top": mon["top"] + ry1,
                        "width": rx2 - rx1,
                        "height": ry2 - ry1,
                    }
                    bot = MinigameBot(grab_box["width"], grab_box["height"], lead_ms=float(self.lead_ms_var.get()), dry_run=False)
                # Keybinding handler
                if self.binding_mode:
                    time.sleep(0.03)
                    bound_vk = None
                    for vk in BINDABLE_VKS:
                        if user32.GetAsyncKeyState(vk) & 0x8000:
                            bound_vk = vk
                            break
                    if bound_vk is not None:
                        if bound_vk != VK_ESCAPE:
                            if self.binding_mode == "ether":
                                self.ether_toggle_vk = bound_vk
                            elif self.binding_mode == "farm":
                                self.farm_toggle_vk = bound_vk
                            elif self.binding_mode == "safe_toggle":
                                self.safe_toggle_vk = bound_vk
                                self.root.after(0, self._refresh_safe_toggle_ui)
                            elif self.binding_mode == "safe_type":
                                self.safe_type_vk = bound_vk
                                self.root.after(0, self._refresh_safe_toggle_ui)
                            elif self.binding_mode == "tray":
                                self.tray_toggle_vk = bound_vk
                                self.cfg["tray_toggle_vk"] = bound_vk
                            self._on_settings_change()
                        while self.running and (user32.GetAsyncKeyState(bound_vk) & 0x8000):
                            time.sleep(0.02)
                        self.binding_mode = None
                        toggle_was_down = False
                        farm_toggle_was_down = False
                        safe_toggle_was_down = False
                        safe_type_was_down = False
                        tray_was_down = True
                    continue

                # Hotkeys
                # 1. Emergency stop (F12)
                f12_down = bool(user32.GetAsyncKeyState(VK_F12) & 0x8000)
                if f12_down and not f12_was_down:
                    if self.farm_enabled:
                        play_beep_off()
                    self.farm_enabled = False
                    self.farm_paused = False
                    self.farm_status_text = "Emergency Stop (F12) pressed."
                f12_was_down = f12_down

                # Diamond transfer (F6): trunk must already be open
                f6_down = bool(user32.GetAsyncKeyState(VK_F6) & 0x8000)
                if f6_down and not f6_was_down:
                    self.start_diamond_transfer()
                f6_was_down = f6_down

                # 2. Pause / Resume Farm (F10)
                f10_down = bool(user32.GetAsyncKeyState(VK_F10) & 0x8000)
                if f10_down and not f10_was_down:
                    if self.farm_enabled:
                        self.farm_paused = not self.farm_paused
                        if self.farm_paused:
                            play_beep_off()
                        else:
                            play_beep_on()
                f10_was_down = f10_down

                # 3. Farm Start/Stop Hotkey (default F9)
                farm_down = bool(user32.GetAsyncKeyState(self.farm_toggle_vk) & 0x8000)
                if farm_down and not farm_toggle_was_down:
                    self.toggle_farm()
                farm_toggle_was_down = farm_down

                # 4. Ether Minigame Toggle Hotkey (default Right Shift)
                t_down = bool(user32.GetAsyncKeyState(self.ether_toggle_vk) & 0x8000)
                if t_down and not toggle_was_down:
                    bot.reset_state()
                    self.toggle_ether()
                toggle_was_down = t_down

                # 6. Show / Hide window hotkey (default Insert)
                tr_down = bool(self.tray_toggle_vk) and bool(user32.GetAsyncKeyState(self.tray_toggle_vk) & 0x8000)
                if tr_down and not tray_was_down:
                    self._ui_queue.put(self._toggle_window)
                tray_was_down = tr_down

                if self.simulating_clip:
                    time.sleep(0.03)
                    continue

                bot.set_lead_ms(float(self.lead_ms_var.get()))

                if not self.ether_enabled:
                    self.minigame_visible = False
                    self.fps_val = 0.0
                    if self._dxgi_ok():
                        self.dxgi_capturer.hold(max(0, mon_idx - 1))  # one open stream, no blink gaps
                    else:
                        self.dxgi_capturer.stop()  # no automation on: no capture at all
                    time.sleep(0.03)
                    continue

                now = time.perf_counter()
                roi_bgr = None
                if self._dxgi_ok():
                    dx_frame = self.dxgi_capturer.get_frame(max(0, mon_idx - 1), fast=True)
                    if dx_frame is not None and dx_frame.shape[0] >= ry2 and dx_frame.shape[1] >= rx2:
                        roi_bgr = dx_frame[ry1:ry2, rx1:rx2]
                if roi_bgr is None:
                    try:
                        raw = np.asarray(sct.grab(grab_box))
                        roi_bgr = raw[:, :, :3]
                    except mss.exception.ScreenShotError:
                        time.sleep(0.05)
                        continue
                det, triggered = bot.step(roi_bgr, now)
                self.minigame_visible = det.active

                if triggered:
                    self.total_hits += 1
                    self.last_hit_info = f"vx={bot.vx:+.0f}px/s"

                if self.preview_var.get() and (det.active or fps_frames % 10 == 0):
                    self.latest_preview_pil = render_preview_image(roi_bgr, det, bot, triggered)

                fps_frames += 1
                if now - fps_t0 >= 0.5:
                    self.fps_val = fps_frames / (now - fps_t0)
                    fps_frames = 0
                    fps_t0 = now

                if not det.active:
                    time.sleep(0.003)

    # -----------------------------------------------------------------------
    # Worker 2: Auto Ore Farm Worker Loop
    # -----------------------------------------------------------------------
    def _auto_farm_worker(self) -> None:
        """Crash guard: if the farm loop dies on an unexpected error, log it, alert the phone and restart it."""
        crashes: List[float] = []
        while self.running:
            try:
                self._auto_farm_worker_inner()
                return  # normal exit (app closing)
            except Exception as e:
                import traceback
                logging.error(f"[FARM] Farm loop crashed: {e}\n{traceback.format_exc()}")
                now = time.time()
                crashes = [t for t in crashes if now - t < 600] + [now]
                if len(crashes) > 5:
                    self.farm_status_text = "❌ Farm crashed repeatedly - stopped"
                    try:
                        if bool(self.notify_on_error_var.get()):
                            self.trigger_phone_alert("⚠️ Farm stopped", f"Farm crashed {len(crashes)} times in 10 min and was stopped. Last error: {e}")
                    except Exception:
                        pass
                    self.farm_enabled = False
                    return
                self.farm_status_text = "⚠️ Farm error - restarting..."
                try:
                    if bool(self.notify_on_error_var.get()):
                        self.trigger_phone_alert("⚠️ Farm error", f"Farm loop crashed ({e}). Restarting automatically.\nLast step: {self.farm_status_text}")
                except Exception:
                    pass
                time.sleep(3.0)

    def _auto_farm_worker_inner(self) -> None:
        mss_cls = getattr(mss, "MSS", mss.mss)
        with mss_cls() as sct:
            mon_idx = min(max(1, int(self.monitor_var.get())), len(sct.monitors) - 1)
            mon = sct.monitors[mon_idx]
            cur_am = "16:10" if bool(self.aspect_16_10_var.get()) else "16:9"
            vision = FarmVision(TEMPLATES_DIR, mon["width"], mon["height"], aspect_mode=cur_am)

            last_fivem_frame: List[Optional[np.ndarray]] = [None]

            map_check_t = [0.0]

            def grab_fullscreen() -> np.ndarray:
                f = grab_raw()
                if time.perf_counter() < map_check_t[0] or not vision.is_pause_map_visible(f):
                    return f
                # Pause menu / map popped up: ESC until it is gone, then the step goes on
                for i in range(8):
                    if not self.running or not self.farm_enabled:
                        break
                    time.sleep(0.3)
                    f = grab_raw()
                    if not vision.is_pause_map_visible(f):
                        break
                    if i == 0:
                        logging.warning("[FARM] Map / pause menu is open. Pressing ESC to close it...")
                        self.farm_status_text = "🗺️ Map open by mistake, closing with ESC..."
                    press_key_scancode(VK_ESCAPE, hold_ms=80.0)
                    time.sleep(0.9)
                    f = grab_raw()
                    if not vision.is_pause_map_visible(f):
                        logging.info(f"[FARM] Map closed after {i + 1} ESC. Going on from the last step.")
                        break
                else:
                    map_check_t[0] = time.perf_counter() + 30.0  # still there: stop spamming ESC for a bit
                return f

            def grab_raw() -> np.ndarray:
                f = _grab_raw0()
                _DEBUG_LAST_FRAME[0] = f
                return f

            def _grab_raw0() -> np.ndarray:
                fh = get_fivem_hwnd()
                is_fg = (not fh) or (user32.GetForegroundWindow() == fh)
                if not is_fg and self.auto_switch_var.get():
                    # FiveM is behind another app: the desktop shows that app, so only trust the FiveM window capture.
                    if not self.bg_capturer.running or self.bg_capturer.target_hwnd != fh:
                        self.bg_capturer.update_target(fh)
                    deadline = time.perf_counter() + 2.0
                    while True:
                        bg_frame = self.bg_capturer.get_frame()
                        if bg_frame is not None:
                            if bg_frame.shape[1] != mon["width"] or bg_frame.shape[0] != mon["height"]:
                                bg_frame = cv2.resize(bg_frame, (mon["width"], mon["height"]), interpolation=cv2.INTER_LINEAR)
                            last_fivem_frame[0] = bg_frame
                            return bg_frame
                        if time.perf_counter() > deadline or user32.GetForegroundWindow() == fh:
                            break
                        time.sleep(0.05)
                    if user32.GetForegroundWindow() != fh and last_fivem_frame[0] is not None:
                        return last_fivem_frame[0]
                if self._dxgi_ok():
                    # Ore farm: 30 FPS is plenty and keeps GPU load low (100 FPS + ReShade hung the GPU)
                    dx_frame = self.dxgi_capturer.get_frame(max(0, mon_idx - 1), fast=True, fast_fps=30)
                    if dx_frame is not None:
                        if dx_frame.shape[1] != mon["width"] or dx_frame.shape[0] != mon["height"]:
                            dx_frame = cv2.resize(dx_frame, (mon["width"], mon["height"]), interpolation=cv2.INTER_LINEAR)
                        if is_fg:
                            last_fivem_frame[0] = dx_frame
                        return dx_frame
                if self.auto_switch_var.get():
                    bg_frame = self.bg_capturer.get_frame()
                    if bg_frame is not None:
                        if bg_frame.shape[1] != mon["width"] or bg_frame.shape[0] != mon["height"]:
                            bg_frame = cv2.resize(bg_frame, (mon["width"], mon["height"]), interpolation=cv2.INTER_LINEAR)
                        return bg_frame
                return np.asarray(sct.grab(mon))[:, :, :3]

            def sleep_safe(secs: float) -> bool:
                end = time.perf_counter() + secs
                while time.perf_counter() < end:
                    if not self.running or not self.farm_enabled:
                        return False
                    while self.farm_paused and self.farm_enabled and self.running:
                        time.sleep(0.1)
                    time.sleep(min(0.05, end - time.perf_counter()))
                return True

            def wait_for_tpl(tpl_name: str, roi: Tuple[int, int, int, int], timeout: float, thresh: float = 0.85) -> Optional[MatchResult]:
                deadline = time.perf_counter() + timeout
                while time.perf_counter() < deadline:
                    if not self.running or not self.farm_enabled:
                        return None
                    while self.farm_paused and self.farm_enabled and self.running:
                        time.sleep(0.1)
                    frame = grab_fullscreen()
                    res = vision.match(frame, tpl_name, roi, threshold=thresh)
                    if res.found:
                        return res
                    time.sleep(0.05)  # poll fast: react as soon as the UI shows up
                return None

            last_error_alert_time = 0.0

            def read_weight_stable(first_frame: Optional[np.ndarray] = None) -> Optional[float]:
                """Read 'X/Y kg' text by OCR; fall back to the bar (3 frames must agree)."""
                fr0 = first_frame if first_frame is not None else grab_fullscreen()
                frac = vision.read_trunk_weight_text(fr0)
                if frac is not None:
                    cur, mx = frac
                    if mx != self.trunk_capacity:
                        logging.info(f"[FARM] Trunk size read from screen: {mx} kg (was {self.trunk_capacity})")

                        def _apply_cap(v: int = mx) -> None:
                            self.trunk_weight_input_var.set(str(v))
                            self._on_trunk_weight_apply()

                        self._ui_queue.put(_apply_cap)
                    return float(cur)
                first_frame = fr0
                cap = float(self.trunk_capacity)
                vals: List[float] = []
                for i in range(3):
                    fr = first_frame if (i == 0 and first_frame is not None) else grab_fullscreen()
                    w = vision.read_trunk_weight(fr, max_kg=cap)
                    if w is None:
                        return None
                    vals.append(w)
                    if i < 2:
                        time.sleep(0.12)
                vals.sort()
                if vals[-1] - vals[0] > 6.0:
                    logging.info(f"[FARM] Trunk weight unstable {vals}, ignoring this read")
                    return None
                return vals[1]

            def record_failure(reason: str) -> None:
                nonlocal last_error_alert_time
                self.consecutive_failures += 1
                if self.consecutive_failures >= 3 and bool(self.notify_on_error_var.get()):
                    now_err = time.perf_counter()
                    if last_error_alert_time == 0.0 or (now_err - last_error_alert_time) >= 300.0:
                        last_error_alert_time = now_err
                        snap = grab_fullscreen()
                        self.trigger_phone_alert(
                            "⚠️ FiveM Auto Farm Stopped / Stuck!",
                            f"Cannot farm ore anymore!\nReason: {reason}\nStuck at: {self.farm_status_text}\nFailed attempts: {self.consecutive_failures}\nCompleted cycles: {self.batches_completed}",
                            snap,
                        )

            # ---- Inventory-full toast: must be steady, and old toasts are ignored ----
            toast_ignore = [0.0]  # time.time() until which toasts are ignored

            def toast_steady(first: Optional[np.ndarray] = None) -> bool:
                if time.time() < toast_ignore[0]:
                    return False
                if first is not None and not vision.is_inventory_full_toast_visible(first):
                    return False
                hits = 1 if first is not None else 0
                for _ in range(4 if first is not None else 5):
                    time.sleep(0.2)
                    if vision.is_inventory_full_toast_visible(grab_fullscreen()):
                        hits += 1
                return hits >= 4

            def mute_toasts(sec: float) -> None:
                toast_ignore[0] = max(toast_ignore[0], time.time() + sec)

            # ---- Diamond mode helpers ----
            INV_HDR_ROI = (560, 120, 900, 240)    # "INVENTORY" title of the T inventory
            INV_ITEMS_ROI = (630, 230, 1410, 880)  # item grid of the T inventory

            def find_item(frame: np.ndarray, tpl: str, want: str, roi, thresh: float) -> Optional[MatchResult]:
                """Best slot whose shape matches AND whose color is `want` (checks up to 8 spots)."""
                t = vision.templates[tpl]
                x1, y1, x2, y2 = vision.scale_roi(*roi)
                crop = frame[y1:y2, x1:x2]
                if crop.shape[0] < t.shape[0] or crop.shape[1] < t.shape[1]:
                    return None
                res = cv2.matchTemplate(crop, t, cv2.TM_CCOEFF_NORMED)
                th, tw = t.shape[:2]
                for _ in range(8):
                    _, mv, _, ml = cv2.minMaxLoc(res)
                    if mv < thresh:
                        break
                    cx, cy = x1 + ml[0] + tw // 2, y1 + ml[1] + th // 2
                    lbl, dist = vision.ore_color_label(frame, cx, cy)
                    # A near-perfect diamond shape match is the diamond, whatever the color says
                    # (slot light/shade can push its color toward iron).
                    if (lbl == want and dist <= 25.0) or (tpl == "ore_diamond" and mv >= 0.95):
                        return MatchResult(True, float(mv), int(cx), int(cy))
                    # Diamond mode only: ReShade can tint gold toward copper for a moment. Accept it as
                    # gold only if the gold shape clearly beats the copper shape here AND the colour is
                    # still close to gold, so real copper is never destroyed.
                    if tpl == "ore_gold" and lbl == "copper" and mv >= 0.90:
                        dd = getattr(vision, "last_ore_dists", {})
                        g_d, c_d = dd.get("gold", 999.0), dd.get("copper", 999.0)
                        ct = vision.templates.get("ore_copper")
                        c_mv = 1.0
                        if ct is not None:
                            pad = 6
                            ax1, ay1 = max(0, cx - tw // 2 - pad), max(0, cy - th // 2 - pad)
                            sub = frame[ay1:cy + th // 2 + pad, ax1:cx + tw // 2 + pad]
                            if sub.shape[0] >= ct.shape[0] and sub.shape[1] >= ct.shape[1]:
                                c_mv = float(cv2.matchTemplate(sub, ct, cv2.TM_CCOEFF_NORMED).max())
                        if c_mv <= mv - 0.03 and g_d <= c_d + 12.0 and g_d <= 25.0:
                            logging.info(f"[DIAMOND] ore_gold at ({cx}, {cy}) conf={mv:.2f} looks copper by color, but gold shape {mv:.2f} > copper {c_mv:.2f} and gold color dist {g_d:.1f} (copper {c_d:.1f}) -> gold")
                            return MatchResult(True, float(mv), int(cx), int(cy))
                        logging.info(f"[DIAMOND] gold check: shape gold {mv:.2f} / copper {c_mv:.2f}, color dist gold {g_d:.1f} / copper {c_d:.1f}")
                    logging.info(f"[DIAMOND] {tpl} at ({cx}, {cy}) conf={mv:.2f} is {lbl} by color, skip")
                    res[max(0, ml[1] - th // 2):ml[1] + th // 2, max(0, ml[0] - tw // 2):ml[0] + tw // 2] = -1
                return None

            def destroy_bar_active(frame: np.ndarray) -> bool:
                # Blue/pink progress bar next to the player while 'ทำลายไอเทม' runs.
                x1, y1, x2, y2 = vision.scale_roi(830, 870, 1100, 895)
                strip = frame[y1:y2, x1:x2].astype(np.int32)
                if strip.size == 0:
                    return False
                b, r = strip[:, :, 0], strip[:, :, 2]
                return int(((b > 180) & (r < 140) & ((b - r) > 70)).sum()) > 8

            def close_inventory() -> None:
                for _ in range(3):
                    if not vision.match(grab_fullscreen(), "inv_header", INV_HDR_ROI, threshold=0.8).found:
                        return
                    press_key_scancode(VK_ESCAPE, hold_ms=80.0)
                    sleep_safe(0.5)

            def destroy_gold_check_diamond() -> Tuple[bool, bool]:
                # The open T inventory can look like the pause map: the map check would press ESC
                # and close the inventory. Turn the map check off while we work in it.
                map_check_t[0] = time.perf_counter() + 3600.0
                try:
                    return _destroy_gold_check_diamond()
                finally:
                    map_check_t[0] = 0.0

            def _destroy_gold_check_diamond() -> Tuple[bool, bool]:
                """T inventory -> click gold -> ทำลายไอเทม -> max -> ดำเนินการ -> wait bar.
                Returns (ok, has_diamond)."""
                opened = False
                for attempt in range(1, 4):
                    if not self.farm_enabled:
                        return False, False
                    if vision.match(grab_fullscreen(), "inv_header", INV_HDR_ROI, threshold=0.8).found:
                        opened = True
                        break
                    self.farm_status_text = f"💎 Pressing T to open inventory ({attempt}/3)..."
                    press_key_scancode(VK_T, hold_ms=100.0)
                    if wait_for_tpl("inv_header", INV_HDR_ROI, timeout=1.5, thresh=0.8):
                        opened = True
                        break
                    sleep_safe(0.6)
                if not opened:
                    logging.warning("[DIAMOND] Inventory (T) did not open")
                    return False, False

                # Park the mouse off the items so no tooltip covers them
                px, py = vision.scale_pt(300, 540)
                user32.SetCursorPos(px, py)
                sleep_safe(0.5)
                has_dia, gold = False, None
                for look in range(4):  # items can still be fading in: look a few times
                    f = grab_fullscreen()
                    has_dia = has_dia or find_item(f, "ore_diamond", "diamond", INV_ITEMS_ROI, 0.80) is not None
                    gold = find_item(f, "ore_gold", "gold", INV_ITEMS_ROI, 0.85)
                    if gold is not None:
                        break
                    sleep_safe(0.4)
                logging.info(f"[DIAMOND] Inventory: diamond={'yes' if has_dia else 'no'}, gold={'yes' if gold else 'no'}")
                try:
                    self._vital_read_counts(vision, f, (500, 160, 1420, 900))  # bag grid + slots 6/7
                except Exception:
                    logging.exception("[ITEMS] count read failed")
                if gold is None:
                    gm = vision.match(f, "ore_gold", INV_ITEMS_ROI, threshold=0.0)
                    logging.warning(f"[DIAMOND] Gold not found (best gold-shape {gm.confidence:.2f} at {gm.center_x},{gm.center_y}); saved debug_no_gold.png")
                    try:
                        cv2.imwrite(os.path.join(APP_DIR, "debug_no_gold.png"), f)
                    except Exception:
                        pass
                    mute_toasts(15.0)  # no gold in bag: a 'full' toast now is false or stale
                    close_inventory()
                    return True, has_dia

                self.farm_status_text = "💎 Right-clicking gold (เศษทอง)..."
                mouse_click(gold.center_x, gold.center_y, right=True)
                ctx = wait_for_tpl("ctx_destroy", (500, 150, 1500, 1000), timeout=2.5, thresh=0.75)
                if not ctx:
                    logging.warning("[DIAMOND] 'ทำลายไอเทม' menu did not show")
                    close_inventory()
                    return False, has_dia
                self.farm_status_text = "💎 Clicking 'ทำลายไอเทม'..."
                mouse_click(ctx.center_x, ctx.center_y)

                hdr = wait_for_tpl("destroy_header", (550, 250, 1350, 600), timeout=3.0, thresh=0.85)
                if not hdr:
                    logging.warning("[DIAMOND] Destroy window did not show")
                    close_inventory()
                    return False, has_dia
                sleep_safe(0.25)
                f = grab_fullscreen()
                mb = vision.match(f, "modal_max_btn", (900, 480, 1350, 760), threshold=0.75)
                mx = mb.center_x if mb.found else hdr.center_x + int(round(212 * vision.sx))
                my = mb.center_y if mb.found else hdr.center_y + int(round(210 * vision.sy))
                self.farm_status_text = "💎 Clicking MAX..."
                mouse_click(mx, my)
                sleep_safe(0.35)
                f = grab_fullscreen()
                pb = vision.match(f, "btn_proceed", (800, 580, 1300, 780), threshold=0.70)
                cx = pb.center_x if pb.found else hdr.center_x + int(round(166 * vision.sx))
                cy = pb.center_y if pb.found else hdr.center_y + int(round(279 * vision.sy))
                logging.info(f"[DIAMOND] Destroy gold: max=({mx},{my}) matched={mb.found}, proceed=({cx},{cy}) matched={pb.found}")
                self.farm_status_text = "💎 Clicking 'ดำเนินการ' (destroy gold)..."
                mouse_click(cx, cy)

                # Wait for the destroy bar: show up (<=6 s), then gone for 1 s (<=60 s)
                user32.SetCursorPos(px, py)
                self.farm_status_text = "💎 Destroying gold... waiting for bar"
                seen = False
                gone = 0
                t0 = time.perf_counter()
                while self.farm_enabled and self.running:
                    active = destroy_bar_active(grab_fullscreen())
                    el = time.perf_counter() - t0
                    if active:
                        seen = True
                        gone = 0
                    elif seen:
                        gone += 1
                        if gone >= 4:
                            break
                    elif el > 6.0:
                        logging.warning("[DIAMOND] Destroy bar never showed")
                        break
                    if el > 60.0:
                        logging.warning("[DIAMOND] Destroy bar wait timed out")
                        break
                    time.sleep(0.25)
                logging.info(f"[DIAMOND] Destroy done (bar seen={seen}) after {time.perf_counter() - t0:.1f}s")
                mute_toasts(10.0)
                close_inventory()
                sleep_safe(0.4)
                return True, has_dia

            while self.running:
                new_am = "16:10" if bool(self.aspect_16_10_var.get()) else "16:9"
                if new_am != cur_am:
                    cur_am = new_am
                    vision = FarmVision(TEMPLATES_DIR, mon["width"], mon["height"], aspect_mode=cur_am)
                if not self.farm_enabled:
                    last_error_alert_time = 0.0
                    time.sleep(0.15)
                    continue

                while self.farm_paused and self.farm_enabled and self.running:
                    time.sleep(0.15)

                if not self.farm_enabled:
                    continue

                # Determine target ore for this cycle based on user selection:
                mode = self.farm_mode_var.get()
                if mode in ("copper", "gold", "iron"):
                    target_ore = mode
                elif mode == "diamond":
                    target_ore = "gold"  # mine gold; diamonds drop by luck
                elif mode == "ratio":
                    nxt = self._get_next_ratio_ore()
                    if nxt is None:
                        self.farm_enabled = False
                        self.farm_status_text = f"Ratio plan complete ({self.trunk_capacity} kg)!"
                        continue
                    target_ore = nxt
                else:
                    target_ore = ORES[self.cycle_ore_idx % len(ORES)]

                self.farm_status_text = f"Cycle #{self.batches_completed + 1}: Starting {ORE_LABELS[target_ore]}..."

                # Check if mining is ALREADY visible on screen (e.g. user manually started or resumed)
                cur_frame = grab_fullscreen()
                already_mining = vision.is_mining_box_visible(cur_frame)
                inv_full_detected = (not already_mining) and toast_steady(cur_frame)
                if inv_full_detected:
                    logging.info("[FARM] Inventory full toast detected on screen! Opening trunk to store items...")
                    self.farm_status_text = "Inventory full ('เต็มแล้ว')! Opening trunk to store item..."
                elif already_mining:
                    self.farm_status_text = f"Mining {ORE_LABELS[target_ore]} active. Waiting for x40..."
                else:
                    # Focus FiveM to send inputs if auto_switch is enabled
                    fivem_h = get_fivem_hwnd()
                    if self.auto_switch_var.get() and fivem_h:
                        cur_fore = user32.GetForegroundWindow()
                        if cur_fore != fivem_h:
                            fore_pid = wintypes.DWORD(0)
                            user32.GetWindowThreadProcessId(cur_fore, ctypes.byref(fore_pid))
                            if self.saved_user_hwnd is None and fore_pid.value != os.getpid():
                                self.saved_user_hwnd = cur_fore
                            if self.sound_alert_var.get():
                                try:
                                    winsound.Beep(1200, 120)
                                except Exception:
                                    pass
                            focus_window(fivem_h)
                            sleep_safe(0.35)

                    # Market prices: only here, between rounds (trunk closed, not mining yet)
                    if self._market_due():
                        self.farm_status_text = "📈 Checking market prices..."
                        self._market_scan(grab_fullscreen)
                        if not self.farm_enabled:
                            continue

                    # 1. Open Mine Selector with E
                    menu_hdr = None
                    for attempt in range(1, 4):
                        if not self.farm_enabled:
                            break
                        f = grab_fullscreen()
                        menu_hdr = vision.match(f, "menu_select_header", (720, 280, 1200, 430), threshold=0.75)
                        if menu_hdr.found:
                            logging.info(f"[FARM] menu_select_header found (conf={menu_hdr.confidence:.3f}) at ({menu_hdr.center_x}, {menu_hdr.center_y})")
                            break
                        self.farm_status_text = f"Pressing E to open mine selection menu ({attempt}/3)..."
                        press_key_scancode(VK_E, hold_ms=100.0)
                        menu_hdr = wait_for_tpl("menu_select_header", (720, 280, 1200, 430), timeout=3.5, thresh=0.75)
                        if menu_hdr:
                            logging.info(f"[FARM] menu_select_header appeared (conf={menu_hdr.confidence:.3f}) at ({menu_hdr.center_x}, {menu_hdr.center_y})")
                            break
                        sleep_safe(1.0)

                    if not menu_hdr or not menu_hdr.found:
                        logging.warning(f"[FARM] menu_select_header NOT found (last conf={menu_hdr.confidence if menu_hdr else 0.0:.3f})")
                        self.farm_status_text = "Could not open mine menu with E. Retrying..."
                        record_failure("Could not open mine selection menu with [E] (player moved/died/disconnected or spot unavailable)")
                        sleep_safe(4.0)
                        continue

                    # 2. Select target ore
                    f = grab_fullscreen()
                    row_match = vision.match(f, f"sel_{target_ore}", (720, 360, 1200, 700), threshold=0.75)
                    if not row_match.found:
                        row_offsets = {"copper": (7, 87), "gold": (-10, 177), "iron": (-10, 267)}
                        dx, dy = row_offsets[target_ore]
                        rx = menu_hdr.center_x + int(round(dx * vision.sx))
                        ry = menu_hdr.center_y + int(round(dy * vision.sy))
                    else:
                        rx, ry = row_match.center_x, row_match.center_y

                    logging.info(f"[FARM] Selecting {target_ore} at ({rx}, {ry}) (row_match={row_match.found}, conf={row_match.confidence:.3f})")
                    self.farm_status_text = f"Selecting {ORE_LABELS[target_ore]}..."
                    mouse_click(rx, ry)
                    sleep_safe(0.30)

                    # Click Confirm 'ดำเนินการ'
                    confirm_x = menu_hdr.center_x + int(round(137 * vision.sx))
                    confirm_y = menu_hdr.center_y + int(round(351 * vision.sy))
                    logging.info(f"[FARM] Clicking Confirm at ({confirm_x}, {confirm_y})")
                    self.farm_status_text = "Clicking Confirm 'ดำเนินการ'..."
                    mouse_click(confirm_x, confirm_y)

                    # Wait for mining HUD to appear (or inventory-full toast)
                    box_appeared = False
                    for _ in range(32):
                        if not self.farm_enabled:
                            break
                        sleep_safe(0.25)
                        chk_f = grab_fullscreen()
                        if vision.is_mining_box_visible(chk_f):
                            box_appeared = True
                            logging.info(f"[FARM] Mining HUD appeared for {target_ore}. Waiting for completion...")
                            break
                        if toast_steady(chk_f):
                            inv_full_detected = True
                            logging.info("[FARM] Inventory full toast detected after Confirm! Opening trunk...")
                            self.farm_status_text = "Inventory full ('เต็มแล้ว' / 'เกินจำนวน')! Opening trunk..."
                            break
                        if vision.is_mining_box_visible(chk_f):
                            box_appeared = True
                            logging.info(f"[FARM] Mining HUD appeared for {target_ore}. Waiting for completion...")
                            break
                    if not box_appeared and not inv_full_detected and mode == "diamond":
                        # Gold may still be full (not destroyed last round): destroy it now.
                        logging.warning("[DIAMOND] Mining did not start; destroying leftover gold first")
                        self.farm_status_text = "💎 Mining did not start. Destroying leftover gold..."
                        sleep_safe(0.6)
                        destroy_gold_check_diamond()
                        sleep_safe(1.0)
                        continue
                    if not box_appeared and not inv_full_detected:
                        logging.warning("[FARM] Mining HUD did not appear after clicking Confirm.")
                        self.farm_status_text = "Mining HUD did not appear. Retrying in 1.5s..."
                        record_failure("Mining HUD did not start after clicking Confirm (inventory full / pickaxe broke / died)")
                        sleep_safe(1.5)
                        continue

                    if not inv_full_detected:
                        # Only switch focus away during mining if NOT in DXGI Fullscreen mode
                        if (
                            self.auto_switch_var.get()
                            and not bool(self.dxgi_var.get())
                            and self.saved_user_hwnd
                            and user32.IsWindow(self.saved_user_hwnd)
                        ):
                            self.farm_status_text = "Mining started! Switching focus back to your previous app..."
                            sleep_safe(0.4)
                            focus_window(self.saved_user_hwnd)
                            self.saved_user_hwnd = None

                if inv_full_detected:
                    saw_x40 = True
                else:
                    # 3. Wait until ore count reaches x40 OR a full mining batch finishes (HUD disappears after >=8s)
                    self.farm_status_text = f"Mining {ORE_LABELS[target_ore]} in progress... waiting for x40."
                    saw_x40 = False
                    saw_box_open = False
                    box_first_seen_t = None
                    box_gone_streak = 0
                    start_mine_t = time.perf_counter()
                    toast_streak = 0
                    x40_streak = 0
                    x40_seen_t = None

                    while self.running and self.farm_enabled:
                        while self.farm_paused and self.farm_enabled and self.running:
                            time.sleep(0.1)
                        if not self.farm_enabled:
                            break

                        f = grab_fullscreen()
                        # After x40 the "full" toast is expected (the bag just filled up): keep
                        # waiting for the mining box to close instead of leaving early.
                        toast_ok = (not saw_x40) and time.time() >= toast_ignore[0] and (
                            mode != "diamond" or time.perf_counter() - start_mine_t >= 90.0)
                        toast_streak = toast_streak + 1 if toast_ok and vision.is_inventory_full_toast_visible(f) else 0
                        if toast_streak >= 6:
                            saw_x40 = True
                            logging.info("[FARM] Full-inventory toast detected mid-mining! Opening trunk to store items...")
                            self.farm_status_text = "Inventory full toast detected! Opening trunk..."
                            break
                        is_box_open = vision.is_mining_box_visible(f)

                        # After x40 the box normally closes in ~130 s (seen up to ~690 s). If it never does,
                        # don't wait forever: go on to the trunk / gold step anyway.
                        if saw_x40 and x40_seen_t and time.perf_counter() - x40_seen_t > 900.0:
                            logging.warning("[FARM] Mining box still showing 900s after x40. Going on anyway.")
                            self.farm_status_text = "Box did not close 15 min after x40. Going on anyway..."
                            break

                        if is_box_open:
                            if not saw_box_open:
                                box_first_seen_t = time.perf_counter()
                            saw_box_open = True
                            box_gone_streak = 0
                            # Check for x40 only while the box is open
                            if not saw_x40:
                                x40_streak = x40_streak + 1 if vision.check_mining_reached_x40(f) else 0
                                if x40_streak >= 2:
                                    saw_x40 = True
                                    x40_seen_t = time.perf_counter()
                                    logging.info(f"[FARM] {target_ore} reached x40! Waiting for mining box to disappear...")
                                    self.farm_status_text = f"{ORE_LABELS[target_ore]} reached x40! Waiting for box to disappear..."
                        else:
                            # Box is NOT visible on screen
                            if saw_x40:
                                box_gone_streak += 1
                                # Confirm box remains gone for ~0.75s (3 consecutive checks at 0.25s)
                                if box_gone_streak >= 3:
                                    _lag = (time.perf_counter() - x40_seen_t) if x40_seen_t else 0.0
                                    logging.info(f"[FARM] Mining box disappeared {_lag:.1f}s after x40. Proceeding to open trunk.")
                                    self.farm_status_text = f"Mining complete (x40 reached & box disappeared). Opening trunk..."
                                    break
                            else:
                                if saw_box_open:
                                    box_gone_streak += 1
                                    if box_gone_streak >= 12:  # gone 3 s, not just a blink
                                        mine_elapsed = (time.perf_counter() - box_first_seen_t) if box_first_seen_t else 0.0
                                        if mine_elapsed >= 110.0:  # 40 ore takes ~2 min
                                            saw_x40 = True
                                            logging.info(f"[FARM] Mining box closed after {mine_elapsed:.1f}s (batch complete). Proceeding to open trunk.")
                                            self.farm_status_text = "Mining batch complete. Opening trunk..."
                                            break
                                        logging.warning(f"[FARM] Mining box disappeared early ({mine_elapsed:.1f}s) before x40.")
                                        if mode == "diamond":
                                            # x40 may have been missed while gold is already full: check the bag
                                            # now instead of trying to mine (which fails while gold is full).
                                            saw_x40 = True
                                            logging.info("[DIAMOND] Checking the bag for gold now (x40 may have been missed)")
                                            self.farm_status_text = "💎 Box closed early. Checking gold in bag..."
                                            break
                                        self.farm_status_text = "Mining box disappeared early before x40. Retrying..."
                                        break
                                if time.perf_counter() - start_mine_t > 300.0:
                                    logging.warning("[FARM] Mining wait timed out (300s).")
                                    self.farm_status_text = "Mining wait timed out (300s). Retrying cycle..."
                                    break

                        time.sleep(0.25)

                if not self.farm_enabled:
                    continue

                if not saw_x40:
                    # STRICT GUARD: Never open trunk if x40 was not reached!
                    self.farm_status_text = "Mining ended without reaching x40. Not opening trunk."
                    record_failure("Mining ended or timed out before reaching x40")
                    sleep_safe(1.5)
                    continue

                # Mining batch reached x40! Focus FiveM to open trunk and deposit items
                fivem_h = get_fivem_hwnd()
                if self.auto_switch_var.get() and fivem_h:
                    cur_fore = user32.GetForegroundWindow()
                    if cur_fore != fivem_h:
                        self.saved_user_hwnd = cur_fore
                        self.farm_status_text = "Ore reached x40! Switching focus to FiveM to deposit trunk..."
                        if self.sound_alert_var.get():
                            try:
                                winsound.Beep(1400, 150)
                                time.sleep(0.04)
                                winsound.Beep(1800, 180)
                            except Exception:
                                pass
                        focus_window(fivem_h)
                        sleep_safe(0.2)

                sleep_safe(0.3)

                diamond_mode = (mode == "diamond")
                if diamond_mode:
                    ok, has_dia = destroy_gold_check_diamond()
                    if not self.farm_enabled:
                        continue
                    if not ok:
                        self.farm_status_text = "💎 Destroy gold failed. Retrying..."
                        record_failure("Could not destroy gold (T inventory / ทำลายไอเทม step)")
                        sleep_safe(1.5)
                        continue
                    if not has_dia and self._vital_need_refill():
                        logging.info("[ITEMS] Food/stress low: opening trunk to refill")
                    if not has_dia and not self._vital_need_refill():
                        self.batches_completed += 1
                        self.consecutive_failures = 0
                        last_error_alert_time = 0.0
                        self.farm_status_text = "💎 No diamond this round. Mining gold again..."
                        logging.info("[DIAMOND] No diamond: skip trunk, mine again")
                        sleep_safe(0.6)
                        continue
                    self.farm_status_text = "💎 Diamond found! Opening trunk to store it..."

                # 4. Open Vehicle Menu with H and click 'เปิดท้ายรถ'
                def _is_trunk_open(frame):
                    inv_m = vision.match(frame, "inv_header", (850, 90, 1320, 260), threshold=0.65)
                    if inv_m.found:
                        return True, f"inv_header conf={inv_m.confidence:.3f}"
                    if vision.match(frame, "btn_open_trunk", (1140, 740, 1640, 900), threshold=0.72).found:
                        return False, ""
                    # Only trust the 'X/Y kg' text here: the bar alone gave false 800/800 reads
                    # (ReShade) before the trunk window had even drawn.
                    wtxt = vision.read_trunk_weight_text(frame)
                    if wtxt is not None:
                        return True, f"trunk_weight_text={wtxt[0]}/{wtxt[1]}"
                    # Diamond mode: gold in your hand/world fooled this check, so trust only the trunk UI.
                    for ore_name in (() if diamond_mode else ("copper", "gold", "iron")):
                        om = vision.match(frame, f"ore_{ore_name}", (950, 190, 1770, 850), threshold=0.70)
                        if om.found:
                            return True, f"ore_{ore_name} conf={om.confidence:.3f}"
                    return False, f"inv_header conf={inv_m.confidence:.3f}"

                opened_trunk = False
                _t4 = time.perf_counter()
                for attempt in range(1, 6):
                    if not self.farm_enabled:
                        break
                    f = grab_fullscreen()
                    is_open, open_reason = _is_trunk_open(f)
                    if is_open:
                        logging.info(f"[FARM] Trunk already open ({open_reason})")
                        opened_trunk = True
                        break

                    open_btn = vision.match(f, "btn_open_trunk", (1140, 740, 1640, 900), threshold=0.72)
                    if not open_btn.found:
                        logging.info(f"[FARM] Pressing H to open vehicle menu ({attempt}/5)...")
                        self.farm_status_text = f"Pressing H to open vehicle menu ({attempt}/5)..."
                        press_key_scancode(VK_H, hold_ms=100.0)
                        _th = time.perf_counter()
                        open_btn = wait_for_tpl("btn_open_trunk", (1140, 740, 1640, 900), timeout=4.0, thresh=0.72)
                        logging.info(f"[TIME] H pressed -> 'open trunk' button seen: {time.perf_counter() - _th:.2f}s")

                    if open_btn and open_btn.found:
                        logging.info(f"[FARM] Clicking 'เปิดท้ายรถ' at ({open_btn.center_x}, {open_btn.center_y}) conf={open_btn.confidence:.3f}")
                        self.farm_status_text = f"Clicking 'เปิดท้ายรถ' at ({open_btn.center_x}, {open_btn.center_y})..."
                        mouse_click(open_btn.center_x, open_btn.center_y)
                        _tc = time.perf_counter()
                        deadline = time.perf_counter() + 5.0
                        last_reason = ""
                        while self.farm_enabled and time.perf_counter() < deadline:
                            f_chk = grab_fullscreen()
                            is_open, open_reason = _is_trunk_open(f_chk)
                            if open_reason:
                                last_reason = open_reason
                            if is_open:
                                logging.info(f"[FARM] Trunk confirmed open ({open_reason})")
                                logging.info(f"[TIME] click -> trunk open: {time.perf_counter() - _tc:.2f}s, total to open trunk: {time.perf_counter() - _t4:.2f}s")
                                nx, ny = vision.scale_pt(500, 500)
                                user32.SetCursorPos(nx, ny)
                                sleep_safe(0.15)
                                opened_trunk = True
                                break
                            sleep_safe(0.05)
                        if opened_trunk:
                            break
                        logging.warning(f"[FARM] Trunk did not confirm open after clicking 'เปิดท้ายรถ' ({last_reason})")

                    sleep_safe(0.4)

                if not opened_trunk:
                    self.farm_status_text = "Could not open trunk. Closing menus..."
                    record_failure("Could not open vehicle trunk with [H]")
                    press_key_scancode(VK_ESCAPE, hold_ms=80.0)
                    sleep_safe(1.5)
                    continue

                # 5. Deposit Ores into Trunk at Max Quantity
                trunk_drop_x, trunk_drop_y = vision.scale_pt(480, 480)
                neutral_x, neutral_y = vision.scale_pt(500, 500)
                trunk_full = False
                stuck_count = 0
                last_failed_sig = None
                round_ore: Dict[str, int] = {}
                # Trunk weight after the last deposit. Only this bot changes the trunk while the
                # UI is open, so reuse it instead of a second slow OCR read per stack.
                known_wt: Optional[float] = None

                while self.running and self.farm_enabled:
                    while self.farm_paused and self.farm_enabled and self.running:
                        time.sleep(0.1)
                    if not self.farm_enabled:
                        break

                    user32.SetCursorPos(neutral_x, neutral_y)
                    sleep_safe(0.10)  # let the item tooltip clear before reading the grid
                    f = grab_fullscreen()

                    wt = known_wt if known_wt is not None else read_weight_stable(f)
                    known_wt = None
                    if wt is not None:
                        self.trunk_weight_val = wt
                        if wt >= self.trunk_capacity - 2:
                            trunk_full = True
                            break

                    # Search for any of the 3 ores in right-side INVENTORY
                    best_ore = None
                    best_tpl = None
                    best_match = None
                    ore_scores = []
                    if diamond_mode:
                        dm = find_item(f, "ore_diamond", "diamond", (950, 190, 1770, 850), 0.72)
                        if dm is not None:
                            best_ore, best_tpl, best_match = "diamond", "diamond", dm
                        ore_scores.append(f"diamond={'yes' if dm else 'no'}")
                    for ore_key in (() if diamond_mode else ORES):
                        m = vision.match(f, f"ore_{ore_key}", (950, 190, 1770, 850), threshold=0.85)  # real ore ~0.95, other items ~0.70
                        ore_scores.append(f"{ore_key}={m.confidence:.3f}")
                        if not m.found:
                            continue
                        color_ore, color_dist = vision.ore_color_label(f, m.center_x, m.center_y)
                        if color_ore == "diamond":
                            logging.info(f"[FARM] Skip diamond at ({m.center_x}, {m.center_y}), keeping it in inventory")
                            continue
                        if color_ore is None or color_dist > 20.0:
                            logging.info(f"[FARM] Skip {ore_key}-shaped item at ({m.center_x}, {m.center_y}): color not ore (dist={color_dist:.1f})")
                            continue
                        if color_ore != ore_key:
                            logging.info(f"[FARM] {ore_key} match at ({m.center_x}, {m.center_y}) is really {color_ore} by color")
                        if best_match is None or m.confidence > best_match.confidence:
                            best_ore = color_ore
                            best_tpl = ore_key
                            best_match = m

                    if not best_match or not best_ore:
                        logging.info(f"[FARM] No ores left in inventory ({', '.join(ore_scores)})")
                        self.farm_status_text = "All ores deposited into trunk!"
                        break

                    logging.info(
                        f"[FARM] Dragging {best_ore} from ({best_match.center_x}, {best_match.center_y}) "
                        f"to trunk ({trunk_drop_x}, {trunk_drop_y}) conf={best_match.confidence:.3f}"
                    )
                    self.farm_status_text = f"Found {ORE_LABELS[best_ore]}. Dragging to trunk..."
                    mouse_drag(best_match.center_x, best_match.center_y, trunk_drop_x, trunk_drop_y,
                               steps=10, duration=0.15, settle=0.05, release_wait=0.05)

                    modal = wait_for_tpl("modal_header", (700, 310, 1200, 480), timeout=3.0, thresh=0.68)
                    if not modal:
                        logging.warning(f"[FARM] Quantity modal ('modal_header') did not appear after dragging {best_ore}")
                        stuck_count += 1
                        if stuck_count >= 3:
                            break
                        continue

                    # Click Max ('^^') button
                    f_modal = grab_fullscreen()
                    max_btn = vision.match(f_modal, "modal_max_btn", (970, 530, 1170, 670), threshold=0.68)
                    ex, ey = modal.center_x + int(round(205 * vision.sx)), modal.center_y + int(round(211 * vision.sy))
                    if max_btn.found and (abs(max_btn.center_x - ex) > 20 * vision.sx or abs(max_btn.center_y - ey) > 20 * vision.sy):
                        logging.info(f"[FARM] MAX match at ({max_btn.center_x}, {max_btn.center_y}) is not where MAX sits; using ({ex}, {ey})")
                        max_btn.found = False
                    mx = max_btn.center_x if max_btn.found else ex
                    my = max_btn.center_y if max_btn.found else ey

                    logging.info(
                        f"[FARM] Clicking MAX ('^^') at ({mx}, {my}) "
                        f"matched={max_btn.found} conf={max_btn.confidence:.3f} modal_conf={modal.confidence:.3f}"
                    )
                    self.farm_status_text = "Clicking MAX ('^^') button..."
                    mouse_click(mx, my, hold_ms=35.0)
                    sleep_safe(0.12)  # let the quantity field fill to max

                    # Click Confirm ('ดำเนินการ')
                    cx = modal.center_x + int(round(156 * vision.sx))
                    cy = modal.center_y + int(round(276 * vision.sy))
                    logging.info(f"[FARM] Clicking Confirm 'ดำเนินการ' at ({cx}, {cy})")
                    self.farm_status_text = "Clicking Confirm 'ดำเนินการ'..."
                    mouse_click(cx, cy, hold_ms=35.0)
                    user32.SetCursorPos(neutral_x, neutral_y)

                    # Wait until the screen PROVES the move happened (modal closed AND the stack left
                    # its slot or the weight bar grew) instead of a fixed 1 s sleep. Max 2.5 s.
                    def _stack_still_there(fr: np.ndarray) -> bool:
                        s = vision.match(fr, f"ore_{best_tpl}", (950, 190, 1770, 850), threshold=0.74)
                        return s.found and abs(s.center_x - best_match.center_x) < 15 and abs(s.center_y - best_match.center_y) < 15

                    after_f = None
                    settle_deadline = time.perf_counter() + 2.5
                    sleep_safe(0.10)
                    while self.farm_enabled and time.perf_counter() < settle_deadline:
                        fr = grab_fullscreen()
                        if not vision.match(fr, "modal_header", (700, 310, 1200, 480), threshold=0.68).found:
                            bar_wt = vision.read_trunk_weight(fr, max_kg=float(self.trunk_capacity))
                            grew = wt is not None and bar_wt is not None and bar_wt > wt + 3.0
                            if grew or not _stack_still_there(fr):
                                sleep_safe(0.08)  # one more frame so the number has finished updating
                                after_f = grab_fullscreen()
                                break
                        sleep_safe(0.05)
                    if after_f is None:
                        after_f = grab_fullscreen()
                    after_wt = read_weight_stable(after_f)
                    known_wt = after_wt
                    stack_stayed = _stack_still_there(after_f)

                    # 1 ore = 1 kg, so the trunk weight change is the real amount moved.
                    moved: Optional[int] = None
                    if wt is not None and after_wt is not None:
                        moved = int(round(after_wt - wt))
                    if moved is not None and moved > 0:
                        added = moved
                        if not stack_stayed and moved != 40:
                            logging.info(f"[FARM] Cross-check: trunk went {wt:.0f} -> {after_wt:.0f} kg, counting {moved} {best_ore} (not 40)")
                    elif moved is None and not stack_stayed:
                        added = 40
                        logging.info(f"[FARM] Cross-check: trunk weight unreadable, assuming 40 {best_ore}")
                    else:
                        added = 0
                    if added:
                        round_ore[best_ore] = round_ore.get(best_ore, 0) + added
                        if best_ore == "copper":
                            self.copper_count += added
                        elif best_ore == "gold":
                            self.gold_count += added
                        elif best_ore == "iron":
                            self.iron_count += added
                    if after_wt is not None:
                        self.trunk_weight_val = after_wt
                        if after_wt >= self.trunk_capacity - 2:
                            trunk_full = True
                            break

                    if stack_stayed:
                        sig = (best_ore, best_match.center_x, best_match.center_y)
                        stuck_count = stuck_count + 1 if last_failed_sig == sig else 1
                        last_failed_sig = sig
                        if stuck_count >= 2:
                            if after_wt is not None and after_wt >= self.trunk_capacity - 45:
                                trunk_full = True
                            break
                    else:
                        stuck_count = 0
                        last_failed_sig = None

                # 5b. Refill food / stress from the trunk (left) into the bag (right) when 1 or less is left
                for vk_kind in ("food", "stress"):
                    if not (self.farm_enabled and self._vital_on(vk_kind)):
                        continue
                    user32.SetCursorPos(neutral_x, neutral_y)
                    sleep_safe(0.10)
                    f = grab_fullscreen()
                    bag_m = vision.find_vital_item(f, vk_kind, "bag")
                    have = vision.read_slot_count(f, bag_m.center_x, bag_m.center_y) if bag_m else 0
                    self._vital_set_count(vk_kind, have)
                    left = self.vital_count.get(vk_kind)
                    if left is None or left > self.vital_refill_at:
                        continue
                    tr_m = vision.find_vital_item(f, vk_kind, "trunk")
                    if tr_m is None:
                        self.vital_no_spare[vk_kind] = True
                        self._vital_alert_none(vk_kind)
                        continue
                    self.vital_no_spare[vk_kind] = False
                    if bag_m is not None:
                        drop_x, drop_y = bag_m.center_x, bag_m.center_y  # stack onto the same item
                    else:
                        drop_x, drop_y = vision.scale_pt(1360, 500)
                    logging.info(f"[ITEMS] Refill {self.VITAL_ITEM_NAMES[vk_kind]}: {left} in bag, dragging from trunk "
                                 f"({tr_m.center_x}, {tr_m.center_y}) -> bag ({drop_x}, {drop_y})")
                    self.farm_status_text = f"Refilling {'food' if vk_kind == 'food' else 'stress item'} from trunk..."
                    mouse_drag(tr_m.center_x, tr_m.center_y, drop_x, drop_y,
                               steps=10, duration=0.15, settle=0.05, release_wait=0.05)
                    modal = wait_for_tpl("modal_header", (700, 310, 1200, 480), timeout=3.0, thresh=0.68)
                    if not modal:
                        logging.warning(f"[ITEMS] Quantity box did not appear for {vk_kind} refill")
                        continue
                    f_modal = grab_fullscreen()
                    max_btn = vision.match(f_modal, "modal_max_btn", (970, 530, 1170, 670), threshold=0.68)
                    ex, ey = modal.center_x + int(round(205 * vision.sx)), modal.center_y + int(round(211 * vision.sy))
                    if max_btn.found and (abs(max_btn.center_x - ex) > 20 * vision.sx or abs(max_btn.center_y - ey) > 20 * vision.sy):
                        logging.info(f"[FARM] MAX match at ({max_btn.center_x}, {max_btn.center_y}) is not where MAX sits; using ({ex}, {ey})")
                        max_btn.found = False
                    mx = max_btn.center_x if max_btn.found else ex
                    my = max_btn.center_y if max_btn.found else ey
                    mouse_click(mx, my, hold_ms=35.0)
                    sleep_safe(0.12)
                    mouse_click(modal.center_x + int(round(156 * vision.sx)), modal.center_y + int(round(276 * vision.sy)), hold_ms=35.0)
                    user32.SetCursorPos(neutral_x, neutral_y)
                    sleep_safe(0.8)
                    f2 = grab_fullscreen()
                    bag2 = vision.find_vital_item(f2, vk_kind, "bag")
                    now_have = vision.read_slot_count(f2, bag2.center_x, bag2.center_y) if bag2 else None
                    logging.info(f"[ITEMS] After refill: {self.VITAL_ITEM_NAMES[vk_kind]} in bag = {now_have}")
                    if now_have is not None:
                        self._vital_set_count(vk_kind, now_have)
                    else:
                        self.vital_count[vk_kind] = None  # read again next time
                    self.vital_fail[vk_kind] = 0

                # Close trunk UI with ESC
                self.farm_status_text = "Closing trunk UI..."
                for esc_i in range(4):
                    f_check = grab_fullscreen()
                    is_open, _ = _is_trunk_open(f_check)
                    if esc_i > 0 and not is_open:
                        break
                    logging.info(f"[FARM] Pressing ESC to close trunk ({esc_i + 1}/4)...")
                    press_key_scancode(VK_ESCAPE, hold_ms=50.0)
                    # Poll until the trunk UI is gone (max 0.7 s, same cap as before)
                    # Wait up to 1.5 s: a 2nd ESC after the trunk already closed opens the pause map
                    close_deadline = time.perf_counter() + 1.50
                    sleep_safe(0.15)
                    while self.farm_enabled and time.perf_counter() < close_deadline:
                        if not _is_trunk_open(grab_fullscreen())[0]:
                            break
                        sleep_safe(0.05)

                if inv_full_detected and not diamond_mode and sum(round_ore.values()) == 0:
                    self._full_nostore = getattr(self, "_full_nostore", 0) + 1
                    logging.warning(f"[FARM] 'Full, can't work' toast but nothing stored ({self._full_nostore}x)")
                    if self._full_nostore >= 2:
                        self._full_nostore = 0
                        self.farm_enabled = False
                        self.farm_status_text = "Stopped: ore full ('เต็มแล้ว ไม่สามารถทำงานได้') and nothing could be stored"
                        logging.warning("[FARM] Stopping: inventory full and trunk store failed twice")
                        if bool(self.notify_on_error_var.get()):
                            self.trigger_phone_alert(
                                "⚠️ Ore full - can't mine",
                                "Game says: 'เต็มแล้ว ไม่สามารถทำงานได้' (full, can't work).\nThe bot tried to store it in the trunk twice but nothing moved.\nFarm stopped. Empty/sell the ore, then press F9.",
                                grab_fullscreen(),
                            )
                        continue
                else:
                    self._full_nostore = 0
                self.batches_completed += 1
                self.consecutive_failures = 0
                last_error_alert_time = 0.0
                self._ore_round_stored(round_ore)
                mute_toasts(8.0)

                # Check vitals while FiveM is focused right after deposit
                if bool(self.auto_eat_var.get()) or bool(self.auto_stress_var.get()):
                    v_frame = grab_fullscreen()
                    f_ratio, s_ratio = vision.read_vitals(v_frame)
                    now_v = time.perf_counter()
                    if bool(self.auto_stress_var.get()) and s_ratio is not None and s_ratio >= self.vital_stress_thresh:
                        if (now_v - self.last_stress_time) >= self.vital_cooldown_s and self._vital_try_press("stress"):
                            press_key_scancode(self.vital_stress_vk, hold_ms=80.0)
                            self.last_stress_time = now_v
                            logging.info(f"[VITALS] Post-deposit stress check: {s_ratio*100:.0f}% >= {self.vital_stress_thresh*100:.0f}%. Pressed '7'.")
                            sleep_safe(0.3)
                    if bool(self.auto_eat_var.get()) and f_ratio is not None and f_ratio <= self.vital_eat_thresh:
                        if (now_v - self.last_eat_time) >= self.vital_cooldown_s and self._vital_try_press("food"):
                            press_key_scancode(self.vital_eat_vk, hold_ms=80.0)
                            self.last_eat_time = now_v
                            logging.info(f"[VITALS] Post-deposit hunger check: {f_ratio*100:.0f}% <= {self.vital_eat_thresh*100:.0f}%. Pressed '6'.")
                            sleep_safe(0.3)

                if trunk_full:
                    self.farm_enabled = False
                    self.farm_status_text = f"Trunk is FULL ({self.trunk_capacity}/{self.trunk_capacity} kg)! Farming complete."
                    if bool(self.notify_on_full_var.get()):
                        self.trigger_phone_alert(
                            f"✅ FiveM Trunk FULL ({self.trunk_capacity}/{self.trunk_capacity} kg)!",
                            f"Farming complete! Trunk is full.\nCycles: {self.batches_completed} | Copper: {self.copper_count} | Gold: {self.gold_count} | Iron: {self.iron_count} | Diamond: {self.diamond_count}",
                            grab_fullscreen(),
                        )
                    continue

                # If cycling or ratio mode, move to next ore index
                cur_mode = self.farm_mode_var.get()
                if cur_mode == "cycle":
                    self.cycle_ore_idx = (self.cycle_ore_idx + 1) % len(ORES)
                elif cur_mode == "ratio":
                    if self._get_next_ratio_ore() is None:
                        self.farm_enabled = False
                        self.farm_status_text = f"Ratio plan complete! ({self.trunk_capacity} kg target reached)"
                        if bool(self.notify_on_full_var.get()):
                            self.trigger_phone_alert(
                                f"✅ FiveM Ratio Plan Complete ({self.trunk_capacity} kg)!",
                                f"Finished 1:2:4 sequential farm.\nCycles: {self.batches_completed} | Copper: {self.copper_count} | Gold: {self.gold_count} | Iron: {self.iron_count}",
                                grab_fullscreen(),
                            )
                        continue

                sleep_safe(0.6)

    # -----------------------------------------------------------------------
    # Worker 3: Vitals Monitor Loop (Hunger & Stress Auto Monitor)
    # -----------------------------------------------------------------------
    def _vital_monitor_worker(self) -> None:
        mss_cls = getattr(mss, "MSS", mss.mss)
        with mss_cls() as sct:
            mon_idx = min(max(1, int(self.monitor_var.get())), len(sct.monitors) - 1)
            mon = sct.monitors[mon_idx]
            cur_am = "16:10" if bool(self.aspect_16_10_var.get()) else "16:9"
            vision = FarmVision(TEMPLATES_DIR, mon["width"], mon["height"], aspect_mode=cur_am)

            def grab_vital_frame() -> Optional[np.ndarray]:
                if bool(self.dxgi_var.get()) and not self._dxgi_ok():
                    return None  # exclusive fullscreen: only grab while an automation holds DXGI
                fh = get_fivem_hwnd()
                if fh and user32.GetForegroundWindow() != fh:
                    # Desktop shows another app; only the FiveM window capture is safe to read.
                    bg_frame = self.bg_capturer.get_frame() if self.auto_switch_var.get() else None
                    if bg_frame is not None and (bg_frame.shape[1] != mon["width"] or bg_frame.shape[0] != mon["height"]):
                        bg_frame = cv2.resize(bg_frame, (mon["width"], mon["height"]), interpolation=cv2.INTER_LINEAR)
                    return bg_frame
                if self._dxgi_ok():
                    dx_frame = self.dxgi_capturer.get_frame(max(0, mon_idx - 1))
                    if dx_frame is not None:
                        if dx_frame.shape[1] != mon["width"] or dx_frame.shape[0] != mon["height"]:
                            dx_frame = cv2.resize(dx_frame, (mon["width"], mon["height"]), interpolation=cv2.INTER_LINEAR)
                        return dx_frame
                if self.auto_switch_var.get():
                    bg_frame = self.bg_capturer.get_frame()
                    if bg_frame is not None:
                        if bg_frame.shape[1] != mon["width"] or bg_frame.shape[0] != mon["height"]:
                            bg_frame = cv2.resize(bg_frame, (mon["width"], mon["height"]), interpolation=cv2.INTER_LINEAR)
                        return bg_frame
                try:
                    return np.asarray(sct.grab(mon))[:, :, :3]
                except Exception:
                    return None

            process_active_streak = 0
            process_is_running = False
            process_done_streak = 0
            diamond_was_visible = False
            last_diamond_t = 0.0

            while self.running:
                new_am = "16:10" if bool(self.aspect_16_10_var.get()) else "16:9"
                if new_am != cur_am:
                    cur_am = new_am
                    vision = FarmVision(TEMPLATES_DIR, mon["width"], mon["height"], aspect_mode=cur_am)
                eat_on = bool(self.auto_eat_var.get())
                stress_on = bool(self.auto_stress_var.get())
                proc_watch_on = bool(self.notify_enabled_var.get()) and bool(self.notify_on_process_done_var.get())
                diamond_watch_on = bool(self.farm_enabled)
                if not (eat_on or stress_on or proc_watch_on or diamond_watch_on):
                    process_active_streak = 0
                    process_is_running = False
                    process_done_streak = 0
                    time.sleep(0.5)
                    continue

                frame = grab_vital_frame()
                if frame is None:
                    time.sleep(0.5)
                    continue

                if diamond_watch_on:
                    seen = vision.diamond_toast_visible(frame)
                    if seen and not diamond_was_visible and time.perf_counter() - last_diamond_t > 6.0:
                        self.diamond_count += 1
                        last_diamond_t = time.perf_counter()
                        logging.info(f"[FARM] Diamond shard found! Total: {self.diamond_count}")
                    diamond_was_visible = seen

                if proc_watch_on:
                    p_state = vision.detect_ore_process_state(frame)
                    if p_state == "PROCESSING":
                        process_active_streak += 1
                        process_done_streak = 0
                        if process_active_streak >= 2:
                            process_is_running = True
                    elif p_state == "FINISHED" and process_is_running:
                        process_done_streak += 1
                        if process_done_streak >= 3:
                            process_is_running = False
                            process_active_streak = 0
                            process_done_streak = 0
                            logging.info("[PROCESS] Trunk ore reached 0 and processing finished ([E] prompt visible). Sending alert.")
                            self.trigger_phone_alert(
                                "🔥 FiveM Ore Processing Complete!",
                                "Trunk ore (`ในท้ายรถ`) reached 0 and processing is finished (ready at [E]).",
                                frame,
                            )
                    else:
                        process_done_streak = 0

                if not (eat_on or stress_on):
                    time.sleep(0.4 if diamond_watch_on else 0.5)
                    continue

                food_ratio, stress_ratio = vision.read_vitals(frame)
                self.live_food_ratio = food_ratio
                self.live_stress_ratio = stress_ratio

                now = time.perf_counter()

                def trigger_vital_key(vk: int, desc: str) -> None:
                    fivem_h = get_fivem_hwnd()
                    cur_fore = user32.GetForegroundWindow()
                    if (not bool(self.dxgi_var.get())) and fivem_h and cur_fore != fivem_h and self.auto_switch_var.get():
                        focus_window(fivem_h)
                        time.sleep(0.06)
                        press_key_scancode(vk, hold_ms=70.0)
                        time.sleep(0.06)
                        if cur_fore and user32.IsWindow(cur_fore):
                            focus_window(cur_fore)
                    else:
                        press_key_scancode(vk, hold_ms=80.0)

                # 1. Stress check: Purple reaches 3/4 (>= 75%) -> Auto press '7' once
                if stress_on and stress_ratio is not None:
                    if stress_ratio < self.vital_stress_thresh:
                        self._vital_ok("stress")
                    if stress_ratio >= self.vital_stress_thresh:
                        if (now - self.last_stress_time) >= self.vital_cooldown_s:
                            self.last_stress_time = now
                            if not self._vital_try_press("stress"):
                                self.vital_action_text = "Stress item ran out: waiting for refill"
                                time.sleep(0.5)
                                continue
                            trigger_vital_key(self.vital_stress_vk, "Stress")
                            pct = int(round(stress_ratio * 100))
                            lim = round(self.vital_stress_thresh * 100)
                            self.vital_action_text = f"Stress {pct}% >= {lim}%: Pressed '7'!"
                            logging.info(f"[VITALS] Purple stress reached {pct}% (>= {lim}%). Auto pressed '7' once.")

                # 2. Food check: Blue drops below 1/4 (<= 25%) -> Auto press '6' once
                if eat_on and food_ratio is not None:
                    if food_ratio > self.vital_eat_thresh:
                        self._vital_ok("food")
                    if food_ratio <= self.vital_eat_thresh:
                        if (now - self.last_eat_time) >= self.vital_cooldown_s:
                            self.last_eat_time = now
                            if not self._vital_try_press("food"):
                                self.vital_action_text = "Food ran out: waiting for refill"
                                time.sleep(0.5)
                                continue
                            trigger_vital_key(self.vital_eat_vk, "Food")
                            pct = int(round(food_ratio * 100))
                            lim = round(self.vital_eat_thresh * 100)
                            self.vital_action_text = f"Food {pct}% <= {lim}%: Pressed '6'!"
                            logging.info(f"[VITALS] Blue food dropped to {pct}% (<= {lim}%). Auto pressed '6' once.")

                time.sleep(0.5)


# ---------------------------------------------------------------------------
# CLI Offline Video Testing
# ---------------------------------------------------------------------------
def run_video_test(video_path: str, lead_ms: float) -> None:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise FileNotFoundError(f"Could not open video: {video_path}")
    vid_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    vid_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    x1, y1, x2, y2 = get_scaled_roi(vid_w, vid_h)
    bot = MinigameBot(x2 - x1, y2 - y1, lead_ms=lead_ms, dry_run=True)
    frame_idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        t = frame_idx / fps
        roi = frame[y1:y2, x1:x2]
        det, triggered = bot.step(roi, t)
        if triggered:
            sc1, sc2 = bot.stage_cyan or (det.cyan_x1, det.cyan_x2)
            print(f"  [HIT #{bot.press_count:02d}] frame={frame_idx:04d} t={t:5.3f}s | white={det.white_x:.1f} vx={bot.vx:+.1f}px/s | cyan=[{sc1}, {sc2}]")
        frame_idx += 1
    cap.release()
    print(f"[Video Test Complete] Total simulated SPACE presses: {bot.press_count}")


DEBUG_SHOTS_DIR = os.path.join(APP_DIR, "debug_shots")
DEBUG_SHOTS_KEEP = 50
_DEBUG_LAST_FRAME: List[Optional[np.ndarray]] = [None]  # last frame the farm loop looked at


class _DebugShotHandler(logging.Handler):
    """On every farm WARNING/ERROR, save the last frame the bot looked at to debug_shots/,
    named with the same time as the log line, so each failure has a picture."""

    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self._last: Dict[str, float] = {}

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = record.getMessage()
            if not (msg.startswith("[FARM]") or msg.startswith("[DIAMOND]")):
                return
            frame = _DEBUG_LAST_FRAME[0]
            if frame is None:
                return
            key = msg[:40]
            now = time.time()
            if now - self._last.get(key, 0.0) < 20.0:  # same warning again soon: one picture is enough
                return
            self._last[key] = now
            os.makedirs(DEBUG_SHOTS_DIR, exist_ok=True)
            tag = re.sub(r"[^A-Za-z0-9]+", "_", msg.split("]", 1)[-1])[:40].strip("_") or "warn"
            stamp = time.strftime("%Y%m%d_%H%M%S", time.localtime(record.created))
            name = f"{stamp}_{int(record.msecs):03d}_{tag}.jpg"
            cv2.imwrite(os.path.join(DEBUG_SHOTS_DIR, name), frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            files = sorted(f for f in os.listdir(DEBUG_SHOTS_DIR) if f.endswith(".jpg"))
            for old in files[:-DEBUG_SHOTS_KEEP]:
                try:
                    os.remove(os.path.join(DEBUG_SHOTS_DIR, old))
                except OSError:
                    pass
        except Exception:
            pass  # never let a debug picture break the bot


def main() -> None:
    parser = argparse.ArgumentParser(description="Google Chrome (Ether Minigame & Auto Ore Farm 2-in-1)")
    parser.add_argument("--lead-ms", type=float, default=15.0, help="Lead compensation in ms")
    parser.add_argument("--test-video", type=str, default=None, help="Run dry-run test against a minigame video")
    args, _unknown = parser.parse_known_args()

    if args.test_video:
        run_video_test(args.test_video, lead_ms=args.lead_ms)
    else:
        if not is_admin() and "--no-elevate" not in sys.argv:
            if relaunch_as_admin():
                return
        logging.basicConfig(
            filename=os.path.join(APP_DIR, "farm.log"),
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(message)s",
        )
        logging.getLogger().addHandler(_DebugShotHandler())
        set_app_identity()
        restarted = "--restarted" in sys.argv
        busy = True
        for _try in range(80):  # after a restart, wait up to 20 s for the old copy to close
            _mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\FarmBotSingleInstance")
            busy = ctypes.windll.kernel32.GetLastError() == 183
            if not busy or not restarted:
                break
            ctypes.windll.kernel32.CloseHandle(_mutex)
            time.sleep(0.25)
        if busy:
            logging.info("[APP] Already running, second copy exits.")
            if restarted:
                return
            ctypes.windll.user32.MessageBoxW(None, "Bot is already running.\nPress Insert or use the tray icon to show it.", "Farm bot", 0x40)
            return
        if restarted:
            logging.info("[APP] Restarted")
        elif "--no-update" not in sys.argv:
            try:
                import subprocess
                import updater
                if updater.check_and_update(logging.info):
                    subprocess.Popen([sys.executable, os.path.join(APP_DIR, "ether_macro.py"),
                                      "--restarted", "--no-elevate", "--no-update"], cwd=APP_DIR)
                    return
            except Exception as e:
                logging.info("[UPDATE] Failed: %s", e)
        root = tk.Tk()
        UnifiedApp(root)
        root.mainloop()


if __name__ == "__main__":
    main()
