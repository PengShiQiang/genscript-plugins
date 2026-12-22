# -*- coding: utf-8 -*-
"""在 Genesis 里取点：读坐标显示 + 判断鼠标是不是点在 Genesis 上

坐标从哪来（按顺序试，哪条通就用哪条）：
    1. app.enhance.GenesisEnhance.read_xy_now()   主程序自己的读法（先问内存助手，再自己 OpenProcess）
    2. <安装目录>\mem_helper.json 里的端口 + token，直接问内存助手（插件跟主程序不同权限时）
    3. 都不行 → 返回 None，界面上提示「先在主程序里把 XY 读完/校准」

为什么坐标要读内存：Genesis 没有「取点后回传坐标」的脚本指令，
唯一稳的办法是读它状态栏那串 "X = 75.656970mm.Y = 77.835345mm"，
鼠标停在哪它就显示哪——点下去的那一刻读一次，就是点中的世界坐标（mm）。
"""
import ctypes
import json
import os
import socket
from ctypes import wintypes

VK_LBUTTON = 0x01
VK_ESCAPE = 0x1B

USER32 = ctypes.windll.user32
KERNEL32 = ctypes.windll.kernel32
try:
    USER32.SetProcessDPIAware()
except Exception:
    pass


# ---------------------------------------------------------------- 鼠标 / 窗口
class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def cursor_pos():
    pt = _POINT()
    if USER32.GetCursorPos(ctypes.byref(pt)):
        return (int(pt.x), int(pt.y))
    return None


def _proc_name(hwnd):
    """窗口属于哪个进程（返回小写 exe 名）"""
    pid = wintypes.DWORD()
    USER32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
    if not pid.value:
        return ""
    h = KERNEL32.OpenProcess(0x1000, False, pid.value)      # QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        if KERNEL32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value).lower()
        return ""
    finally:
        KERNEL32.CloseHandle(h)


def window_under_cursor():
    pos = cursor_pos()
    if not pos:
        return None
    hwnd = USER32.WindowFromPoint(_POINT(pos[0], pos[1]))
    if not hwnd:
        return None
    root = USER32.GetAncestor(hwnd, 2) or hwnd               # GA_ROOT
    return root


def cursor_over_genesis():
    """鼠标底下那个窗口是不是 get.exe（Genesis）"""
    hwnd = window_under_cursor()
    if not hwnd:
        return False
    return _proc_name(hwnd) == "get.exe"


def left_down():
    return bool(USER32.GetAsyncKeyState(VK_LBUTTON) & 0x8000)


def esc_down():
    return bool(USER32.GetAsyncKeyState(VK_ESCAPE) & 0x8000)


# ---------------------------------------------------------------- 读坐标
_ENH = None
_ENH_TRIED = False


def _enhance_reader():
    """主程序那套读法（GraphEnv 里已经有 xy_base 就直接能用）"""
    global _ENH, _ENH_TRIED
    if _ENH is not None:
        return _ENH
    if _ENH_TRIED:
        return None
    _ENH_TRIED = True
    try:
        from app.config import Config
        from app.enhance import GenesisEnhance
        cfg = Config()
        try:
            cfg.load()
        except Exception:
            pass
        _ENH = GenesisEnhance(cfg)
    except Exception:
        _ENH = None
    return _ENH


def _helper_reader(base_dir):
    """直接问内存助手（mem_helper.json 里有端口和 token）"""
    if not base_dir:
        return None
    path = os.path.join(str(base_dir), "mem_helper.json")
    try:
        with open(path, "r", encoding="utf-8") as fp:
            info = json.load(fp)
        port = int(info.get("port") or 0)
        token = str(info.get("token") or "")
        if not port or not token:
            return None
        sock = socket.create_connection(("127.0.0.1", port), timeout=1.2)
        try:
            sock.sendall((json.dumps({"op": "xy", "token": token}) + "\n").encode("utf-8"))
            data = b""
            while b"\n" not in data:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                data += chunk
        finally:
            sock.close()
        res = json.loads(data.split(b"\n")[0].decode("utf-8", "replace"))
    except Exception:
        return None
    if res.get("ok") and res.get("x") is not None:
        return (float(res["x"]), float(res["y"]))
    return None


def read_xy(base_dir=None):
    """当前鼠标位置的 Genesis 坐标 (x, y) mm；读不到返回 None

    取点时要 25~30 次/秒地读，所以这里只走「不弹窗、不拉起进程」的路径：
    自己 OpenProcess 直接读内存 → 不行再问已经在跑的助手（不会去启动助手）。
    """
    enh = _enhance_reader()
    if enh is not None and getattr(enh, "xy_base", None):
        try:
            x, y = enh._read_xy()
            if x is not None:
                return (float(x), float(y))
        except Exception:
            pass
    return _helper_reader(base_dir)


def can_read(base_dir=None):
    """有没有配好读坐标的路子（不看当前鼠标在哪）：返回 (ok, 说明)"""
    enh = _enhance_reader()
    if enh is not None and getattr(enh, "xy_base", None):
        return True, "走主程序读法（xy_base 已配）"
    if _helper_reader_available(base_dir):
        return True, "走内存助手"
    return False, ("没配好读坐标：主程序 设置 → 增强 里开「鼠标坐标」并校准 XY，"
                   "或把主程序以管理员身份启动（会自带内存助手）")


def _helper_reader_available(base_dir):
    if not base_dir:
        return False
    try:
        with open(os.path.join(str(base_dir), "mem_helper.json"), "r", encoding="utf-8") as fp:
            info = json.load(fp)
        return bool(int(info.get("port") or 0) and str(info.get("token") or ""))
    except Exception:
        return False


def probe(base_dir=None):
    """自检：返回 (ok, 说明)。给界面启动时提示用"""
    if read_xy(base_dir) is not None:
        return True, "能读 Genesis 坐标（鼠标停在 Genesis 里就能取点）"
    if _enhance_reader() is None and _helper_reader(base_dir) is None:
        return False, "读不到坐标：主程序要勾上「增强」并校准过 XY（设置 → 增强 / XY 校准）"
    return False, "读不到坐标：鼠标先移到 Genesis 视图里停一下再取点"