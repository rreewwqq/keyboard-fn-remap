# -*- coding: utf-8 -*-
"""键盘 Fn 层改写工具

把公模蓝牙键盘"裸按 F1-F12 / Esc"发出的媒体键码，改写成真正的 F1-F12 / Esc。
Fn + 按键原本就发真键，原样放行。

不修改键盘、不写注册表、不装驱动。进程退出即恢复原样。
"""

import ctypes
import ctypes.wintypes as wt
import json
import os
import sys
import time

if getattr(sys, "frozen", False):
    BASE = os.path.dirname(sys.executable)
else:
    BASE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE, "config.json")
LOG_DIR = os.path.join(BASE, "logs")
LOG_PATH = os.path.join(LOG_DIR, "remap.log")
PAUSE_FLAG = os.path.join(BASE, "paused.flag")

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_HOTKEY = 0x0312
HOTKEY_BASE = 0x7000
LLKHF_INJECTED = 0x10
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002

CONTROL_VKS = {0x11, 0xA2, 0xA3}
VK_CONTROL = 0x11

DEFAULT_CONFIG = {
    "debug": False,
    "macro_window_ms": 15,
    "enable_media_remap": True,
    "enable_ctrl_macro": True,
    "media_map": {
        "0xAA": "0x70",
        "0xAC": "0x1B",
        "0xB1": "0x75",
        "0xB3": "0x76",
        "0xB0": "0x77",
        "0xAE": "0x78",
        "0xAF": "0x79",
    },
    "ctrl_map": {
        "0x41": "0x71",
        "0x43": "0x72",
        "0x56": "0x73",
        "0x58": "0x74",
    },
}


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wt.DWORD),
        ("scanCode", wt.DWORD),
        ("flags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wt.LONG),
        ("dy", wt.LONG),
        ("mouseData", wt.DWORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wt.WORD),
        ("wScan", wt.WORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wt.DWORD),
        ("wParamL", wt.WORD),
        ("wParamH", wt.WORD),
    ]


class INPUTUNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wt.DWORD),
        ("u", INPUTUNION),
    ]


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wt.HWND),
        ("message", wt.UINT),
        ("wParam", ctypes.c_size_t),
        ("lParam", ctypes.c_ssize_t),
        ("time", wt.DWORD),
        ("pt_x", wt.LONG),
        ("pt_y", wt.LONG),
    ]


user32.SetWindowsHookExW.argtypes = [ctypes.c_int, ctypes.c_void_p, wt.HINSTANCE, wt.DWORD]
user32.SetWindowsHookExW.restype = ctypes.c_void_p
user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t]
user32.CallNextHookEx.restype = ctypes.c_ssize_t
user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
user32.UnhookWindowsHookEx.restype = wt.BOOL
user32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wt.UINT
user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
user32.RegisterHotKey.restype = wt.BOOL
user32.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wt.BOOL
user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), wt.HWND, wt.UINT, wt.UINT]
user32.GetMessageW.restype = ctypes.c_int
user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]

kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
kernel32.CreateMutexW.restype = wt.HANDLE
kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
kernel32.GetModuleHandleW.restype = wt.HINSTANCE


def send_key(vk, up=False):
    inp = INPUT()
    inp.type = INPUT_KEYBOARD
    inp.u.ki.wVk = vk
    inp.u.ki.wScan = 0
    inp.u.ki.dwFlags = KEYEVENTF_KEYUP if up else 0
    inp.u.ki.time = 0
    inp.u.ki.dwExtraInfo = 0
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


class Logger:
    def __init__(self, debug):
        self.debug = debug
        self.console = debug
        try:
            os.makedirs(LOG_DIR, exist_ok=True)
        except OSError:
            pass

    def write(self, tag, text):
        line = "%s [%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), tag, text)
        try:
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write(line)
        except OSError:
            pass
        if self.console:
            try:
                print(line, end="", flush=True)
            except OSError:
                pass

    def info(self, text):
        self.write("INFO", text)

    def remap(self, text):
        self.write("REMAP", text)

    def debug_line(self, text):
        if self.debug:
            self.write("DEBUG", text)


class Remapper:
    def __init__(self, cfg, log):
        self.media_map = {int(k, 16): int(v, 16) for k, v in cfg["media_map"].items()}
        self.ctrl_map = {int(k, 16): int(v, 16) for k, v in cfg["ctrl_map"].items()}
        self.window_ms = float(cfg["macro_window_ms"])
        self.enable_media = bool(cfg["enable_media_remap"])
        self.enable_ctrl = bool(cfg["enable_ctrl_macro"])
        self.hotkey_vks = set()
        self.log = log

        self.active = {}
        self.suppress_ups = set()
        self.ctrl_ts = None
        self.ctrl_is_down = False
        self.macro_mode = False

    def handle(self, vk, is_up):
        now = time.perf_counter() * 1000.0

        if is_up:
            if vk in self.suppress_ups:
                self.suppress_ups.discard(vk)
                self.log.debug_line("keyup 0x%02X 吞掉（宏的抬起）" % vk)
                return True
            if vk in self.active:
                target = self.active.pop(vk)
                send_key(target, up=True)
                self.log.debug_line("keyup 0x%02X -> 抬起 0x%02X" % (vk, target))
                return True
            if vk in CONTROL_VKS:
                self.ctrl_ts = None
                self.ctrl_is_down = False
                self.macro_mode = False
            return False

        if self.enable_media and vk in self.media_map and vk not in self.hotkey_vks:
            target = self.media_map[vk]
            if vk not in self.active:
                self.active[vk] = target
                self.log.remap("按下 0x%02X -> 发送 0x%02X" % (vk, target))
            else:
                self.log.debug_line("重复 0x%02X -> 0x%02X" % (vk, target))
            send_key(target, up=False)
            return True

        if self.enable_ctrl and vk in self.ctrl_map:
            if self.macro_mode and (now - getattr(self, "macro_ts", now)) > 2000:
                self.macro_mode = False
            recent = self.ctrl_ts is not None and (now - self.ctrl_ts) <= self.window_ms
            if recent or self.macro_mode:
                target = self.ctrl_map[vk]
                self.suppress_ups.add(vk)
                delta = "" if self.ctrl_ts is None else " (%.1fms)" % (now - self.ctrl_ts)
                self.log.remap("宏 Ctrl+0x%02X%s -> 发送 0x%02X" % (vk, delta, target))
                send_key(VK_CONTROL, up=True)
                send_key(target, up=False)
                send_key(target, up=True)
                send_key(VK_CONTROL, up=False)
                self.macro_mode = True
                self.macro_ts = now
                self.ctrl_ts = None
                return True
            return False

        if vk in CONTROL_VKS:
            if self.ctrl_is_down:
                return False
            self.ctrl_is_down = True
            self.ctrl_ts = now
            self.macro_mode = False
            self.log.debug_line("Ctrl 按下 0x%02X" % vk)
            return False

        self.log.debug_line("按键 0x%02X 放行" % vk)
        return False


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            user_cfg = json.load(f)
        cfg.update(user_cfg)
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as exc:
        print("配置文件读取失败，使用默认配置：%s" % exc)
    return cfg


def main():
    args = set(sys.argv[1:])
    cfg = load_config()
    if "--debug" in args:
        cfg["debug"] = True

    logger = Logger(cfg["debug"])

    if "--autostart" in args and os.path.exists(PAUSE_FLAG):
        logger.info("检测到暂停标记，开机自启跳过")
        return 0

    mutex = kernel32.CreateMutexW(None, False, "Local\\KeyboardFnRemap")
    last_err = ctypes.get_last_error()
    if not mutex:
        logger.info("无法访问单实例锁（多半是已有管理员实例在跑），本次退出，错误码 %s" % last_err)
        print("已经有一个在运行了。")
        return 1
    if last_err == 183:
        logger.info("已有实例在运行，本次启动退出")
        print("已经有一个在运行了。")
        return 1

    remapper = Remapper(cfg, logger)
    logger.info("启动，媒体键 %d 个，Ctrl 宏 %d 个，窗口 %.0fms"
                % (len(remapper.media_map), len(remapper.ctrl_map), remapper.window_ms))

    hook_proc = None

    def low_level_handler(n_code, w_param, l_param):
        if n_code == 0:
            kb = ctypes.cast(ctypes.c_void_p(l_param), ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            is_up = w_param in (WM_KEYUP, WM_SYSKEYUP)
            injected = bool(kb.flags & LLKHF_INJECTED)
            if not injected:
                try:
                    if remapper.handle(kb.vkCode, is_up):
                        return 1
                except Exception as exc:
                    logger.write("ERROR", "处理按键出错：%r" % exc)
        return user32.CallNextHookEx(None, n_code, w_param, l_param)

    hook_proc = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int,
                                   ctypes.c_size_t, ctypes.c_ssize_t)(low_level_handler)
    h_mod = kernel32.GetModuleHandleW(None)
    hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, hook_proc, h_mod, 0)
    if not hook:
        err = ctypes.get_last_error()
        logger.write("ERROR", "安装键盘钩子失败，错误码 %s" % err)
        print("安装键盘钩子失败，错误码 %s" % err)
        return 1

    registered = {}
    if remapper.enable_media:
        for vk, target in remapper.media_map.items():
            hid = HOTKEY_BASE + vk
            if user32.RegisterHotKey(None, hid, 0, vk):
                registered[hid] = (vk, target)
                remapper.hotkey_vks.add(vk)
                logger.debug_line("热键注册成功 0x%02X -> 0x%02X" % (vk, target))
            else:
                err = ctypes.get_last_error()
                logger.write("ERROR", "热键注册失败 0x%02X，错误码 %s（改用钩子，可能无效）" % (vk, err))
    logger.info("热键生效 %d 个" % len(registered))

    print("已启动。按 Ctrl+C 退出。" if cfg["debug"] else "已启动。", flush=True)
    msg = MSG()
    try:
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                hit = registered.get(int(msg.wParam))
                if hit:
                    vk, target = hit
                    logger.remap("热键 0x%02X -> 发送 0x%02X" % (vk, target))
                    send_key(target, up=False)
                    send_key(target, up=True)
                continue
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
    except KeyboardInterrupt:
        pass
    finally:
        for hid in registered:
            user32.UnregisterHotKey(None, hid)
        user32.UnhookWindowsHookEx(hook)
        logger.info("退出")
        print("已退出，按键恢复原样。", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
