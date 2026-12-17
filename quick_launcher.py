# -*- coding: utf-8 -*-
"""
一键启动器 Quick Launcher  v3.5

功能（与旧版保持一致）：
- 分组管理启动项，首次运行不预置任何分组，由用户自行新建
- 启动项支持：程序 / 文件 / 文件夹 / 网址
- 一键启动：按顺序逐个打开当前分组内全部项目
- 双击打开单项、右键菜单、上移下移排序、编辑、失效路径提示
- 配置本地持久化 %APPDATA%/QuickLauncher/config.json，支持导入导出

视觉：按 LIVERMORE TERMINAL 页面 getComputedStyle 实测规范重做
- 羊皮纸底 #EFE6D4，卡片 #FFFCF5（顶部渐变 #F7F0E2 -> #FFFCF5）
- 卡片圆角 14、1px 细线 rgba(21,24,29,.13)、内高光 + 极轻投影
- 金色主色 #9A7B2D，主按钮 #7C5F1C -> #6B5216、描边 #5C4713、文字 #FFF8E6
- 顶栏 60px 渐变 + 双层字标 + 状态胶囊 + 时钟 + 刷新按钮（v3.4 移除日/夜分段）
- 底栏 34px 渐变 + 状态点
- 三栏 320 / 1fr / 300，gap 14，外层 padding 10 16
- 1px 细线分区容器（gap:1px 风格）用于指标网格与入口网格

v3.5（图标统一）：
- 顶栏左侧 28×28 品牌徽标改为与 exe 文件图标同源视觉：深黑圆角底 + 细金描边 +
  金色电源环（顶部留开口）+ 环内蓝色竖槽，24–28px 内仍可辨认，与右侧双层字标排版不变
- 徽标绘制抽成 draw_power_badge(cv, x, y, size)，顶栏 28px 与放大预览共用同一套几何
- 新增窗口正式图标：优先读取随包携带的 icon.ico（PyInstaller --add-data 解包到
  sys._MEIPASS），找不到时回退内嵌 64px PNG，标题栏与任务栏一致，不依赖外部绝对路径

v3.4（顶栏精简）：
- 删除「日 / 夜」主题分段控件，同步移除命中区域 _r_seg、点击分支与 hand2 悬停分支
- 顶栏右侧重排：刷新按钮贴右缘，两行时钟右对齐紧靠其左，间距统一、无空洞无重叠
- 状态胶囊右边界随时钟左移，1024×700 与 1360×950 两档均无重叠；其余 v3.3 视觉与功能不变

v3.3（字体分层）：
- 恢复「雅黑正文 + Georgia 衬线标题 + Consolas 等宽数值」三层字体层级
- 正文/按钮/列表项：Microsoft YaHei UI 9.5pt 粗体（保持 v3.2 基准）
- 标题层：Georgia（回退 Times New Roman / Songti / SimSun）15 / 17 / 20px、600 字重
- 数值层：Consolas 20–26px 粗体；表头 11px 大写 + 1.6px 字距；路径 12px 常规
- 微标签 overline：Consolas 10px 大写 + 1.9px 字距（Tk 无 letter-spacing，按字逐位绘制）

v3.2（可用性整改）：
- 全站字体统一「微软雅黑 9.5pt 粗体」，进程启用 DPI 感知，125%/150% 不模糊
- 修复入口按钮网格被压成 1~2px 导致标签不可见的问题：按钮最小命中 32px
- 按钮增加 hover / pressed 状态反馈，点击反馈不再依赖临时图元
- 三栏改为独立滚动容器，超高各自滚动，滚轮按光标位置路由
- 窗口最小尺寸降到 1024×700，窄窗口自动切换紧凑列宽，禁止溢出与裁切
"""
import base64
import datetime
import json
import math
import os
import subprocess
import sys
import webbrowser

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, filedialog, messagebox

APP_NAME = "一键启动器"
APP_SUB = "QUICK LAUNCHER"
APP_VERSION = "3.6.1"
BODY_PT = 9.5          # 正文基准字号（pt），粗体
BODY_PX = 13           # 9.5pt @96dpi ≈ 13px，全部字体尺寸以 px 设计值表示
MIN_HIT = 32           # 可点击控件最小命中高度（px）

# ---- 三层字体层级（px 为 96dpi 设计值，运行时按 DPI 比例缩放） ----
SERIF_FAMILIES = ["Georgia", "Times New Roman", "Songti SC", "STSong",
                  "SimSun", "Songti"]
MONO_FAMILIES = ["Consolas", "Cascadia Mono", "Liberation Mono",
                 "Courier New"]
SANS_FAMILIES = ["Microsoft YaHei UI", "Microsoft YaHei", "微软雅黑",
                 "Segoe UI"]

TITLE_PX = 15          # 卡片标题
TITLE_LG_PX = 17       # 分组名 / 区块大标题
BRAND_PX = 20          # 品牌字标 / 强调标题
ITEM_TITLE_PX = 15     # 列表项程序名（标题层）
MONO_PATH_PX = 12      # 路径 / 配置值
MONO_HEAD_PX = 11      # 表头
MONO_OVER_PX = 10      # overline 微标签
MONO_VAL_PX = 20       # 指标数值
MONO_BIG_PX = 24       # 计数大数值
MONO_CLOCK_PX = 17     # 时钟

TRACK_OVER = 1.9       # overline 字距（px）
TRACK_HEAD = 1.6       # 表头字距（px）
TRACK_BRAND = 1.9      # 品牌小字标字距（px）
CONFIG_DIR_NAME = "QuickLauncher"
CONFIG_FILE_NAME = "config.json"

TYPE_LABELS = {"app": "程序", "file": "文件", "folder": "文件夹", "url": "网址"}
LABEL_TYPES = {v: k for k, v in TYPE_LABELS.items()}
URL_PREFIXES = ("http://", "https://", "ftp://", "file://")

# ------------------------------------------------ 设计令牌（页面实测色值）
PAGE = "#EFE6D4"
CARD = "#FFFCF5"
CARD_TOP = "#FAF3E5"
BLOCK = "#FBF5E8"
INPUT_FILL = "#EEE6D5"

# 顶栏两段式渐变：rgba(251,245,232,.82) 叠在页面上约为 #F9F2E4，
# 中段 #F4EBD9 让分段转折可见，末端 #E1D5BC 收深
TOP_A = "#FCF7EC"
TOP_MID = "#FAF3E4"
TOP_B = "#DCCFB4"
BOT_A = "#E9DFCB"
BOT_B = "#E2D6BE"

INK = "#15181D"
INK2 = "#423D35"
INK3 = "#5A5347"
HAIR_PAGE = "#D2CBBC"
HAIR_CARD = "#E0DED9"
HAIR_DEEP = "#C9BEA6"      # 顶栏/底栏下缘 1px 细线
HAIR_SOFT = "#E8E5DF"      # 表格行内极细分割
CELL_LINE = "#E1DFD9"      # 1px 细线分区容器底色（rgba(21,24,29,.13) 叠白）

GOLD = "#9A7B2D"
GOLD_D1 = "#7C5F1C"
GOLD_D2 = "#6B5216"
GOLD_EDGE = "#5C4713"
GOLD_ON = "#FFF8E6"

RED = "#B23A32"
GREEN = "#1E7A58"
BLUE = "#2E5E8C"

GOLD_T11 = "#F4EEDD"
GOLD_RING = "#D3C4A0"
SHADOW_INK = "#3C2D14"


# ------------------------------------------------ 颜色工具
def _hx(c):
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def mix(c1, c2, t):
    r1, g1, b1 = _hx(c1)
    r2, g2, b2 = _hx(c2)
    return "#%02X%02X%02X" % (
        int(round(r1 + (r2 - r1) * t)),
        int(round(g1 + (g2 - g1) * t)),
        int(round(b1 + (b2 - b1) * t)),
    )


def rrect(x1, y1, x2, y2, r):
    r = max(0.0, min(float(r), (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    return [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]


def row_span(y, x1, y1, x2, y2, r):
    r = max(0.0, min(float(r), (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    if y <= y1 or y >= y2:
        return x1, x1
    if r <= 0:
        return x1, x2
    if y < y1 + r:
        dy = (y1 + r) - y
    elif y > y2 - r:
        dy = y - (y2 - r)
    else:
        return x1, x2
    dx = r - math.sqrt(max(0.0, r * r - dy * dy))
    return x1 + dx, x2 - dx


def grad_fill(cv, x1, y1, x2, y2, r, c_top, c_bot, tags=()):
    y1i, y2i = int(round(y1)), int(round(y2))
    hh = max(1, y2i - y1i)
    for y in range(y1i, y2i):
        t = (y - y1i) / float(hh)
        sx1, sx2 = row_span(y + 0.5, x1, y1, x2, y2, r)
        if sx2 - sx1 < 1:
            continue
        cv.create_line(sx1, y, sx2, y, fill=mix(c_top, c_bot, t), tags=tags)


def grad2_fill(cv, x1, y1, x2, y2, r, c_top, c_mid, c_bot, split=0.52, tags=()):
    """两段式竖向渐变：上段 c_top→c_mid，下段 c_mid→c_bot，转折可见。"""
    y1i, y2i = int(round(y1)), int(round(y2))
    hh = max(1, y2i - y1i)
    mid_y = y1i + hh * split
    for y in range(y1i, y2i):
        if y < mid_y:
            t = (y - y1i) / float(max(1.0, mid_y - y1i))
            col = mix(c_top, c_mid, t)
        else:
            t = (y - mid_y) / float(max(1.0, y2i - mid_y))
            col = mix(c_mid, c_bot, t)
        sx1, sx2 = row_span(y + 0.5, x1, y1, x2, y2, r)
        if sx2 - sx1 < 1:
            continue
        cv.create_line(sx1, y, sx2, y, fill=col, tags=tags)


# ------------------------------------------------ 图标资源（与 exe 文件图标同源）
ICON_FILE = "icon.ico"
# 兜底图标：仅当 icon.ico 缺失（例如脱离打包目录单独运行源码）时使用，
# 内嵌 64px PNG 与 ico 同一张图，避免窗口退回 Tk 默认羽毛图标。
ICON_PNG_B64 = (
    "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"
    "BcB1BCo2ptEwAAAAAElFTkSuQmCC"
)

# ---- 徽标配色（取自 exe 图标 256px 版实测色值）
ICON_BG = "#171614"        # 深黑底
ICON_GLOW1 = "#1D1B16"     # 径向柔光·外圈
ICON_GLOW2 = "#242019"     # 径向柔光·中圈
ICON_GLOW3 = "#2C2719"     # 径向柔光·内圈
ICON_EDGE = "#D8B96F"      # 细金描边
ICON_GOLD_A = "#A88A2A"    # 电源环金色·左段（略暗）
ICON_GOLD_B = "#C3A038"    # 电源环金色·基准
ICON_GOLD_C = "#E5C55F"    # 电源环金色·右段（高光）
ICON_BLUE = "#4192E3"      # 环内竖槽蓝
ICON_BLUE_DK = "#366C9B"   # 竖槽描边蓝


def icon_candidates():
    """按“解包目录 -> 源码同级目录”顺序列出候选 ico 路径。"""
    cands = []
    base = getattr(sys, "_MEIPASS", None)      # PyInstaller 单文件解包目录
    if base:
        cands.append(os.path.join(base, ICON_FILE))
    try:
        here = os.path.dirname(os.path.abspath(__file__))
    except Exception:
        here = os.getcwd()
    cands.append(os.path.join(here, ICON_FILE))
    cands.append(os.path.join(here, APP_NAME + ".ico"))
    return cands


def resolve_icon_path():
    for path in icon_candidates():
        try:
            if os.path.isfile(path) and os.path.getsize(path) > 0:
                return path
        except Exception:
            continue
    return None


def apply_window_icon(root):
    """设置窗口图标：优先随包 ico（多尺寸，标题栏/任务栏都清晰），缺失时用内嵌 PNG。

    返回实际使用的图标路径（回退时为 None），便于自检与日志。
    """
    path = resolve_icon_path()
    if path:
        try:
            root.iconbitmap(default=path)       # 同时作用于后续 Toplevel
            return path
        except Exception:
            try:
                root.wm_iconbitmap(path)
                return path
            except Exception:
                pass
    try:
        img = tk.PhotoImage(master=root, data=ICON_PNG_B64)
        root.iconphoto(True, img)
        root._icon_photo = img                  # 保住引用，否则会被回收成空白图标
    except Exception:
        pass
    return None


# ------------------------------------------------ 拖拽接收（ctypes + WM_DROPFILES）
WM_DROPFILES = 0x0233
WM_COPYGLOBALDATA = 0x0049
MSGFLT_ALLOW = 1
GWLP_WNDPROC = -4
GA_ROOT = 2
POLL_MS = 90          # 拖放落点轮询间隔：只查内存队列，不介入消息过程


class DropReceiver(object):
    """纯标准库实现的资源管理器拖放接收器（Windows WM_DROPFILES）。

    Tk 自身不处理 WM_DROPFILES，这里用 ctypes 走原生通道：
      1) DragAcceptFiles 声明本窗口可接收拖放（拖到窗口上会出现“复制”光标）；
      2) SetWindowLongPtrW 子类化窗口过程，截获 WM_DROPFILES；
      3) DragQueryFileW 枚举被拖入的路径，DragFinish 释放句柄；
      4) 交回 Tk 主循环（after）再改界面，避免在窗口过程里重入 Tk。
    全部走标准库 ctypes，不引入任何第三方拖拽库。
    """

    def __init__(self, toplevel, on_drop):
        self.tk = toplevel
        self.on_drop = on_drop
        self.hwnds = []
        self._olds = {}
        self._proc = None
        self._pending = []
        self._poll_job = None
        self.enabled = False
        self.last_error = ""
        self._ctypes = None
        if os.name == "nt":
            try:
                self._install()
            except Exception as exc:      # 拖拽是增强能力，失败不阻断启动
                self.last_error = "%s: %s" % (type(exc).__name__, exc)

    # ---- 安装
    def _install(self):
        import ctypes
        from ctypes import wintypes

        self._ctypes = ctypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        self._user32 = user32
        self._shell32 = shell32

        self._WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND,
                                          ctypes.c_uint, ctypes.c_size_t,
                                          ctypes.c_ssize_t)
        ptr_size = ctypes.sizeof(ctypes.c_void_p)
        if ptr_size == 8 and hasattr(user32, "SetWindowLongPtrW"):
            self._set_ptr = user32.SetWindowLongPtrW
            self._get_ptr = user32.GetWindowLongPtrW
        else:
            self._set_ptr = user32.SetWindowLongW
            self._get_ptr = user32.GetWindowLongW
        self._set_ptr.restype = ctypes.c_ssize_t
        self._set_ptr.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        self._get_ptr.restype = ctypes.c_ssize_t
        self._get_ptr.argtypes = [wintypes.HWND, ctypes.c_int]

        user32.CallWindowProcW.restype = ctypes.c_ssize_t
        user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND,
                                           ctypes.c_uint, ctypes.c_size_t,
                                           ctypes.c_ssize_t]
        user32.DefWindowProcW.restype = ctypes.c_ssize_t
        user32.DefWindowProcW.argtypes = [wintypes.HWND, ctypes.c_uint,
                                          ctypes.c_size_t, ctypes.c_ssize_t]
        user32.GetAncestor.restype = wintypes.HWND
        user32.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]

        shell32.DragAcceptFiles.restype = None
        shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
        shell32.DragQueryFileW.restype = ctypes.c_uint
        shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, ctypes.c_uint,
                                          ctypes.c_wchar_p, ctypes.c_uint]
        shell32.DragFinish.restype = None
        shell32.DragFinish.argtypes = [ctypes.c_void_p]

        self._proc = self._WNDPROC(self._wnd_proc)

        targets = []
        child = int(self.tk.winfo_id())
        targets.append(child)
        try:
            root = int(user32.GetAncestor(wintypes.HWND(child), GA_ROOT) or 0)
        except Exception:
            root = 0
        if root and root != child:        # 包装窗口（含标题栏）也接住拖放
            targets.append(root)

        for hwnd in targets:
            try:
                shell32.DragAcceptFiles(wintypes.HWND(hwnd), True)
            except Exception:
                pass
            try:
                self._allow(hwnd)
            except Exception:
                pass
            try:
                old = self._set_ptr(wintypes.HWND(hwnd), GWLP_WNDPROC,
                                    ctypes.cast(self._proc, ctypes.c_void_p))
            except Exception as exc:
                self.last_error = "子类化窗口过程失败：%s" % exc
                old = 0
            if old:
                self._olds[hwnd] = int(old)
                if hwnd not in self.hwnds:
                    self.hwnds.append(hwnd)

        self.enabled = bool(self._olds)
        if not self.enabled and not self.last_error:
            self.last_error = "窗口过程子类化未生效"
        if self.enabled:
            self._start_poll()

    def _allow(self, hwnd):
        """放行 WM_DROPFILES（提权场景下资源管理器为低权限进程时必需）。"""
        ctypes = self._ctypes

        class _ChangeFilterStruct(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("ExtStatus", ctypes.c_uint)]

        api = self._user32.ChangeWindowMessageFilterEx
        api.restype = ctypes.c_int
        api.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint,
                        ctypes.c_void_p]
        for msg in (WM_DROPFILES, WM_COPYGLOBALDATA):
            info = _ChangeFilterStruct()
            info.cbSize = ctypes.sizeof(_ChangeFilterStruct)
            api(ctypes.c_void_p(hwnd), msg, MSGFLT_ALLOW, ctypes.byref(info))

    # ---- 消息处理
    def _wnd_proc(self, hwnd, msg, wparam, lparam):
        ctypes = self._ctypes
        if msg == WM_DROPFILES:
            paths = []
            try:
                paths = self._drop_paths(wparam)
            except Exception as exc:
                self.last_error = "解析拖入路径失败：%s" % exc
            finally:
                try:
                    self._shell32.DragFinish(ctypes.c_void_p(wparam))
                except Exception:
                    pass
            if paths:
                try:
                    self._enqueue(paths)
                except Exception as exc:
                    self.last_error = "处理拖入失败：%s" % exc
            return 0
        old = self._olds.get(int(hwnd or 0))
        try:
            if old:
                return self._user32.CallWindowProcW(ctypes.c_void_p(old), hwnd,
                                                    msg, wparam, lparam)
            return self._user32.DefWindowProcW(hwnd, msg, wparam, lparam)
        except Exception:
            return 0

    def _drop_paths(self, hdrop):
        ctypes = self._ctypes
        hp = ctypes.c_void_p(hdrop)
        total = int(self._shell32.DragQueryFileW(hp, 0xFFFFFFFF, None, 0) or 0)
        out = []
        for idx in range(total):
            ln = int(self._shell32.DragQueryFileW(hp, idx, None, 0) or 0)
            if ln <= 0:
                continue
            buf = ctypes.create_unicode_buffer(ln + 1)
            if self._shell32.DragQueryFileW(hp, idx, buf, ln + 1) and buf.value:
                out.append(buf.value)
        return out

    def _enqueue(self, paths):
        # 窗口过程运行在 Tk 的消息派发内部，此处只入队、绝不触碰 Tk，
        # 由 after 轮询在主循环安全上下文里更新界面（避免重入 Tcl 崩溃）。
        self._pending.append(list(paths))

    def _start_poll(self):
        if self._poll_job is None:
            try:
                self._poll_job = self.tk.after(POLL_MS, self._poll)
            except Exception:
                self._poll_job = None

    def _poll(self):
        self._poll_job = None
        while self._pending:
            batch = self._pending.pop(0)
            try:
                self.on_drop(batch)
            except Exception as exc:
                self.last_error = "拖入回调失败：%s" % exc
        self._start_poll()


def draw_power_badge(cv, x, y, size, tags=()):
    """黑底金色电源环徽标（几何按 exe 图标 256px 版等比缩放）。

    size 为方块边长（设计像素）：顶栏用 28，放大对照图可传 56 / 112。
    """
    s = float(size)
    x = float(x)
    y = float(y)
    tg = tuple(tags)
    # 深黑圆角方块 + 细金描边
    cv.create_polygon(rrect(x, y, x + s, y + s, max(2.0, 0.29 * s)), smooth=True,
                      fill=ICON_BG, outline=ICON_EDGE,
                      width=max(1, int(round(s / 28.0))), tags=tg)
    # 径向柔光：三层同心椭圆近似；小尺寸省略，避免糊成一片
    if s >= 22:
        gx, gy = x + s / 2.0, y + s / 2.0
        for ratio, col in ((0.40, ICON_GLOW1), (0.27, ICON_GLOW2),
                           (0.15, ICON_GLOW3)):
            gr = ratio * s
            cv.create_oval(gx - gr, gy - gr, gx + gr, gy + gr,
                           fill=col, outline="", tags=tg)
    # 金色电源环：顶部留 34° 开口，三段金色模拟图标左右渐变
    cx, cy = x + s / 2.0, y + s * 0.545
    ro = max(3.0, 0.25 * s)                 # 环外半径
    tw = max(1.7, 0.108 * s)                # 环线宽
    rm = ro - tw / 2.0                      # 环中线半径
    gap = 34.0
    start = 90.0 + gap / 2.0                # 开口居中朝上
    box = (cx - rm, cy - rm, cx + rm, cy + rm)
    cv.create_arc(box[0], box[1], box[2], box[3], start=start,
                  extent=-(360.0 - gap), style="arc",
                  outline=ICON_GOLD_B, width=tw, tags=tg)
    cv.create_arc(box[0], box[1], box[2], box[3], start=start, extent=140.0,
                  style="arc", outline=ICON_GOLD_A, width=tw, tags=tg)
    cv.create_arc(box[0], box[1], box[2], box[3], start=start + 140.0,
                  extent=180.0, style="arc", outline=ICON_GOLD_C, width=tw,
                  tags=tg)
    # 环内竖槽：蓝色胶囊，穿过顶部开口
    sw = max(1.9, 0.09 * s)
    top = cy - 1.22 * ro
    bot = cy - 0.50 * ro
    cv.create_polygon(rrect(cx - sw / 2.0, top, cx + sw / 2.0, bot, sw / 2.0),
                      smooth=True, fill=ICON_BLUE, outline=ICON_BLUE_DK,
                      tags=tg)


# ------------------------------------------------ 配置层
def config_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, CONFIG_DIR_NAME)
    try:
        os.makedirs(path, exist_ok=True)
    except Exception:
        pass
    return path


def config_path():
    return os.path.join(config_dir(), CONFIG_FILE_NAME)


def default_config():
    """首次运行不预置任何分组"""
    return {
        "version": 3,
        "current_group": "",
        "groups": [],
        "settings": {"delay_ms": 400, "minimize_on_launch": True},
    }


def is_url(path):
    p = (path or "").strip().lower()
    return p.startswith(URL_PREFIXES) or p.startswith("www.")


def guess_type(path):
    p = (path or "").strip()
    if is_url(p):
        return "url"
    try:
        if os.path.isdir(p):
            return "folder"
    except Exception:
        pass
    if p.lower().endswith((".exe", ".bat", ".cmd", ".com", ".msc", ".lnk", ".ps1")):
        return "app"
    return "file"


def normalize_config(data):
    cfg = default_config()
    if not isinstance(data, dict):
        return cfg

    groups = []
    seen = set()
    raw_groups = data.get("groups")
    if isinstance(raw_groups, list):
        for g in raw_groups:
            if not isinstance(g, dict):
                continue
            name = str(g.get("name") or "").strip() or "未命名分组"
            base_name, idx = name, 2
            while name in seen:
                name = "%s(%d)" % (base_name, idx)
                idx += 1
            seen.add(name)

            items = []
            for it in g.get("items") or []:
                if isinstance(it, str):
                    it = {"path": it}
                if not isinstance(it, dict):
                    continue
                p = str(it.get("path") or "").strip()
                if not p:
                    continue
                t = it.get("type")
                if t not in TYPE_LABELS:
                    t = guess_type(p)
                nm = str(it.get("name") or "").strip()
                if not nm:
                    nm = os.path.basename(p.rstrip("\\/")) or p
                items.append({"name": nm, "path": p, "type": t})
            groups.append({"name": name, "items": items})

    cfg["groups"] = groups
    names = [g["name"] for g in groups]
    cur = str(data.get("current_group") or "").strip()
    cfg["current_group"] = cur if cur in names else (names[0] if names else "")

    st = data.get("settings")
    if isinstance(st, dict):
        try:
            cfg["settings"]["delay_ms"] = max(0, min(10000, int(st.get("delay_ms", 400))))
        except Exception:
            pass
        if isinstance(st.get("minimize_on_launch"), bool):
            cfg["settings"]["minimize_on_launch"] = st["minimize_on_launch"]
    return cfg


def save_config(cfg, path=None):
    path = path or config_path()
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def load_config(path=None):
    path = path or config_path()
    if not os.path.exists(path):
        cfg = default_config()
        save_config(cfg, path)
        return cfg
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        cfg = default_config()
        save_config(cfg, path)
        return cfg
    return normalize_config(data)


# ------------------------------------------------ 启动层
def open_item(item):
    path = str(item.get("path") or "").strip()
    if not path:
        return False, "路径为空"
    typ = item.get("type") or guess_type(path)

    if typ == "url" or is_url(path):
        url = path
        if not url.lower().startswith(URL_PREFIXES):
            url = "https://" + url
        try:
            webbrowser.open(url)
            return True, "已打开网址"
        except Exception as e:
            return False, "打开网址失败：%s" % e

    if not os.path.exists(path):
        return False, "路径不存在"
    try:
        os.startfile(path)
        return True, "已打开"
    except Exception:
        try:
            subprocess.Popen('start "" "%s"' % path, shell=True)
            return True, "已打开"
        except Exception as e:
            return False, "打开失败：%s" % e


def reveal_item(item):
    path = str(item.get("path") or "").strip()
    if not path or is_url(path):
        return False
    try:
        if os.path.isdir(path):
            os.startfile(path)
            return True
    except Exception:
        pass
    try:
        subprocess.Popen('explorer /select,"%s"' % path)
        return True
    except Exception:
        return False


# ------------------------------------------------ 字距绘制（等宽标签）
def tracked_width(font, text, track):
    """逐字宽度 + 字距的总宽，用于对齐与省略判断"""
    if not text:
        return 0
    w = 0
    for ch in text:
        w += font.measure(ch)
    return w + track * max(0, len(text) - 1)


def draw_tracked(cv, x, y, text, font, fill, anchor="w", track=1.6):
    """Tk 不支持 letter-spacing：按字逐位绘制，等价模拟字距。

    只用于英文大写短标签 / 表头，中文overlrine 同样逐字微间距（视觉上接近原页面）。
    """
    w = tracked_width(font, text, track)
    if anchor == "e":
        cx = x - w
    elif anchor == "center":
        cx = x - w / 2.0
    else:
        cx = x
    for ch in text:
        cw = font.measure(ch)
        if ch.strip():
            cv.create_text(cx + cw / 2.0, y, text=ch, font=font, fill=fill,
                           anchor="center")
        cx += cw + track
    return w


class TrackText(tk.Canvas):
    """带字距的单行文本标签（替代原来无字距的 tk.Label 小标签）"""

    def __init__(self, master, text="", font="FMonoOv", fg=INK3, bg=CARD,
                 track=TRACK_OVER, anchor="w"):
        self._fname = font
        self._fg = fg
        self._bg = bg
        self._track = track
        self._anchor = anchor
        self._text = text
        _f = tkfont.Font(root=master, font=font)
        lh = _f.metrics("linespace")
        need = tracked_width(_f, text, track) + 2
        tk.Canvas.__init__(self, master, bg=bg, bd=0, highlightthickness=0,
                           height=lh, width=need)
        self.bind("<Configure>", self._paint)

    def _paint(self, _e=None):
        self.delete("all")
        f = tkfont.Font(root=self, font=self._fname)
        w = self.winfo_width()
        h = self.winfo_height() or f.metrics("linespace")
        if w <= 1:
            w = tracked_width(f, self._text, self._track) + 2
        ax = 0 if self._anchor == "w" else w
        draw_tracked(self, ax, h / 2.0, self._text, f, self._fg,
                     anchor=self._anchor, track=self._track)

    def set_text(self, text):
        self._text = text or ""
        self._paint()


# ------------------------------------------------ 纸面卡片
class Card(tk.Frame):
    """圆角 14 + 1px 细线 + 顶部渐变内高光 + 极轻投影"""

    def __init__(self, master, radius=14, pad_l=15, pad_r=15, pad_t=14, pad_b=15,
                 parent_bg=PAGE):
        tk.Frame.__init__(self, master, bg=parent_bg, bd=0, highlightthickness=0)
        self._pb = parent_bg
        self._geo = (radius, pad_l, pad_r, pad_t, pad_b)
        self.cv = tk.Canvas(self, bg=parent_bg, bd=0, highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.body = tk.Frame(self.cv, bg=CARD, bd=0, highlightthickness=0)
        self._win = self.cv.create_window(pad_l, pad_t, window=self.body, anchor="nw")
        self._pend = None
        self.cv.bind("<Configure>", self._on_conf)
        self.body.bind("<Configure>", self._on_body)

    def _on_body(self, _e=None):
        """卡片高度跟随内容自然高度，避免出现空白大下摆"""
        self._resync()

    def _resync(self):
        """v3.3：字体重构后行高会变化，这里强制把内容窗高与卡片高度拉齐，
        避免「内容自然高度」晚于 <Configure> 增长时把末行文字压扁。"""
        r, pl, pr, pt, pb = self._geo
        req_h = self.body.winfo_reqheight()
        if self.cv.winfo_width() > 1:
            self.cv.itemconfigure(
                self._win, width=max(1, self.cv.winfo_width() - pl - pr),
                height=max(req_h, self.cv.winfo_height() - pt - pb))
        want = max(self.s_min(), req_h + pt + pb)
        cur = int(float(self.cv.cget("height")))
        if abs(cur - want) > 1:
            self.cv.config(height=want)

    def s_min(self):
        return 1

    def _on_conf(self, event):
        r, pl, pr, pt, pb = self._geo
        # v3.2：高度取「可用高度」与「内容自然高度」的较大者。
        # 只按 available 设定会把超出卡片的内容压扁（曾导致快捷键等文字被裁成 10px）。
        self.cv.itemconfigure(self._win, width=max(1, event.width - pl - pr),
                              height=max(self.body.winfo_reqheight(),
                                         event.height - pt - pb))
        if self._pend:
            try:
                self.after_cancel(self._pend)
            except Exception:
                pass
        self._pend = self.after(14, lambda: self._draw(event.width, event.height))

    def _draw(self, w, h):
        self._pend = None
        cv = self.cv
        r, pl, pr, pt, pb = self._geo
        cv.delete("card")
        if w < 10 or h < 10:
            return
        x1, y1, x2, y2 = 0.5, 1.5, w - 0.5, h - 1.5
        # 参考页阴影：inset 0 1px 0 rgba(255,255,255,.95), 0 2px 10px rgba(60,45,20,.07)
        for dy, alpha in ((5, 0.038), (3, 0.030), (1.5, 0.022)):
            cv.create_polygon(rrect(x1, y1 + dy, x2, y2 + dy, r), smooth=True,
                              fill=mix(self._pb, SHADOW_INK, alpha), outline="",
                              tags="card")
        cv.create_polygon(rrect(x1, y1, x2, y2, r), smooth=True, fill=CARD,
                          outline="", tags="card")
        # 卡片主体自 44% 起回落到纯 #FFFCF5，形成纸面渐变
        band = max(int(pt) + 2, int((y2 - y1) * 0.44))
        for i in range(band):
            y = y1 + i
            t = i / float(max(1, band - 1))
            sx1, sx2 = row_span(y + 0.5, x1, y1, x2, y2, r)
            if sx2 - sx1 < 1:
                continue
            cv.create_line(sx1, y, sx2, y, fill=mix(CARD_TOP, CARD, t), tags="card")
        cv.create_polygon(rrect(x1, y1, x2, y2, r), smooth=True, fill="",
                          outline=HAIR_CARD, width=1, tags="card")
        cv.create_line(x1 + r, y1 + 0.5, x2 - r, y1 + 0.5, fill="#FFFDF8",
                       tags="card")
        cv.tag_lower("card")


# ------------------------------------------------ 纸面按钮
class Btn(tk.Canvas):
    """主按钮走金色渐变；次级为细线块按钮"""

    def __init__(self, master, text, command=None, kind="ghost", font="FBody",
                 height=None, width=None, radius=8, parent_bg=CARD, padx=None):
        tk.Canvas.__init__(self, master, bg=parent_bg, bd=0, highlightthickness=0,
                           cursor="hand2")
        self._pb = parent_bg
        self._kind = kind
        self._font = font
        self._radius = radius
        self._text = text
        self._cmd = command
        self._state = "normal"
        self._hover = False
        self._pressed = False
        f = self.fnt()
        padx = 14 if padx is None else padx
        # 最小命中区域 32px：避免被网格/容器压缩后文字与箭头无法绘制
        self._rw = max(MIN_HIT, width or (f.measure(text) + padx * 2))
        self._rh = max(MIN_HIT, height or (f.metrics("linespace") + 13))
        self.config(width=self._rw, height=self._rh)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Configure>", lambda e: self._paint())

    def fnt(self):
        try:
            return tkfont.Font(font=self._font)
        except Exception:
            return tkfont.nametofont("TkDefaultFont")

    def _colors(self):
        k = self._kind
        if self._state == "disabled":
            return dict(fill=mix(CARD, INK, 0.030), line=HAIR_CARD,
                        fg=mix(CARD, INK, 0.30), grad=False)
        if k == "primary":
            top = mix(GOLD_D1, "#FFFFFF", 0.12) if self._hover else GOLD_D1
            return dict(fill=None, line=GOLD_EDGE, fg=GOLD_ON, grad=True, top=top,
                        bot=GOLD_D2)
        if k == "danger":
            return dict(fill=mix(BLOCK, RED, 0.07) if self._hover else BLOCK,
                        line=HAIR_CARD, fg=RED, grad=False)
        if k == "green":
            return dict(fill=mix(BLOCK, GREEN, 0.07) if self._hover else BLOCK,
                        line=HAIR_CARD, fg=GREEN, grad=False)
        if k == "secondary":
            return dict(fill=mix(BLOCK, "#FFFFFF", 0.50) if self._hover else BLOCK,
                        line=HAIR_CARD, fg=INK2, grad=False)
        # 次级/常规按钮：参考页 .icon-btn / .action-pill —— #FBF5E8 底 + 1px hairline
        return dict(fill=mix(BLOCK, "#FFFFFF", 0.50) if self._hover else BLOCK,
                    line=HAIR_CARD, fg=INK2, grad=False)

    def _paint(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 1:
            w = self._rw
        if h <= 1:
            h = self._rh
        c = self._colors()
        x1, y1, x2, y2 = 0.5, 0.5, w - 0.5, h - 0.5
        if c["grad"] and self._state == "normal":
            # 金色外投影 0 8px 22px -14px rgba(212,175,55,.9)：多层低透明度叠加
            for dy, alpha in ((5, 0.34), (3, 0.26), (1.5, 0.18)):
                self.create_polygon(
                    rrect(x1 + 1, y1 + dy, x2 - 1, y2 + dy, self._radius),
                    smooth=True, fill=mix(self._pb, "#D4AF37", alpha), outline="")
            grad_fill(self, x1, y1, x2, y2, self._radius, c["top"], c["bot"])
            self.create_polygon(rrect(x1, y1, x2, y2, self._radius), smooth=True,
                                fill="", outline=c["line"], width=1)
            # inset 0 1px 0 rgba(255,255,255,.35) 顶部高光
            self.create_line(x1 + self._radius, y1 + 1, x2 - self._radius, y1 + 1,
                             fill=mix(GOLD_D1, "#FFFFFF", 0.35))
            # 底部内阴影，制造厚度
            self.create_line(x1 + self._radius, y2 - 1, x2 - self._radius, y2 - 1,
                             fill=mix(GOLD_D2, "#000000", 0.22))
        else:
            self.create_polygon(rrect(x1, y1, x2, y2, self._radius), smooth=True,
                                fill=c["fill"], outline=c["line"], width=1)
            # 次级块同样带 1px 内高光，避免纯色块生硬
            self.create_line(x1 + self._radius, y1 + 1, x2 - self._radius, y1 + 1,
                             fill="#FFFDF7")
        # v3.6.1：宽度不足时省略号截断，文字不越界、不与相邻按钮粘连
        txt = self._text
        try:
            f = self.fnt()
            if f.measure(txt) > (w - 8):
                while txt and f.measure(txt + "…") > (w - 8):
                    txt = txt[:-1]
                txt = (txt + "…") if txt else ""
        except Exception:
            pass
        self.create_text(w / 2.0, h / 2.0, text=txt, fill=c["fg"],
                         font=self._font)
        # pressed：金色压深 + 内环 + 文字下移 1px，形成按下的实体反馈
        if self._pressed and self._state == "normal":
            self.create_polygon(rrect(x1, y1, x2, y2, self._radius), smooth=True,
                                fill=mix(GOLD_T11, GOLD, 0.16),
                                outline=GOLD_RING, width=1)
            self.create_text(w / 2.0, h / 2.0 + 1, text=txt,
                             fill=c["fg"], font=self._font)

    def _on_enter(self, _e):
        if self._state == "normal":
            self._hover = True
            self._paint()

    def _on_leave(self, _e):
        self._hover = False
        self._pressed = False
        self._paint()

    def _on_press(self, _e):
        if self._state != "normal":
            return
        self._pressed = True
        self._paint()

    def _on_release(self, event):
        if self._state != "normal":
            return
        was_pressed = self._pressed
        self._pressed = False
        self._paint()
        inside = (0 <= event.x <= self.winfo_width()
                  and 0 <= event.y <= self.winfo_height())
        if was_pressed and inside and callable(self._cmd):
            self._cmd()

    def set_text(self, text):
        self._text = text
        f = self.fnt()
        need = f.measure(text) + 24
        if need > self._rw:
            self._rw = need
            self.config(width=self._rw)
        self._paint()

    def set_state(self, state):
        self._state = state
        self.config(cursor="hand2" if state == "normal" else "arrow")
        self._paint()


# ------------------------------------------------ 卡头
class Overline(tk.Frame):
    def __init__(self, master, overline, title, hint="", parent_bg=CARD, mb=12):
        tk.Frame.__init__(self, master, bg=parent_bg, bd=0, highlightthickness=0)
        top = tk.Frame(self, bg=parent_bg)
        top.pack(fill="x")
        # v3.3 卡头内联：OVERLINE + 分隔符 + 衬线中文标题 + 右侧 hint
        # 只有中文标题列可伸展，overline / 分隔符 / hint 保持自然宽度
        top.grid_columnconfigure(2, weight=1)
        self.lbl_ov = TrackText(top, text=overline.upper(), bg=parent_bg,
                                fg=INK3, font="FMonoOv", track=TRACK_OVER,
                                anchor="w")
        self.lbl_ov.grid(row=0, column=0, sticky="w")
        _lh = tkfont.Font(root=self, font="FMonoOv").metrics("linespace")
        _sh = max(8, int(round(_lh * 0.72)))
        _sp = max(6, int(round(_lh * 0.55)))
        self.sep = tk.Frame(top, bg=GOLD_RING, width=1, height=_sh)
        self.sep.grid(row=0, column=1, sticky="", padx=(_sp, _sp))
        self.lbl_title = tk.Label(top, text=title, bg=parent_bg, fg=INK,
                                  font="FTitle", anchor="w")
        self.lbl_title.grid(row=0, column=2, sticky="w")
        self.lbl_hint = tk.Label(top, text=hint, bg=parent_bg, fg=INK2,
                                 font="FBodySm", anchor="e")
        self.lbl_hint.grid(row=0, column=3, sticky="e",
                           padx=(max(4, int(round(_lh * 0.45))), 0))
        self._sep_pad = _sp
        self._fit_state = "full"
        # 卡头 margin-bottom 12：内部占位，避免各调用点重复写 pady
        self._gap = tk.Frame(self, bg=parent_bg, height=mb)
        self._gap.pack(fill="x")
        self._gap.pack_propagate(False)
        top.bind("<Configure>", self._fit)

    def _fit(self, event):
        """窄栏降级：hint → 隐藏；再窄 → 退掉 overline 与分隔符，保住衬线中文标题"""
        w = event.width
        if w <= 1:
            return
        ov = self.lbl_ov.winfo_reqwidth()
        sp = self._sep_pad * 2 + 1
        ti = self.lbl_title.winfo_reqwidth()
        hi = self.lbl_hint.winfo_reqwidth() + 6
        if ov + sp + ti + hi <= w:
            state = "full"
        elif ov + sp + ti <= w:
            state = "nohint"
        else:
            state = "title"
        if state == self._fit_state:
            return
        self._fit_state = state
        if state == "full":
            self.lbl_hint.grid()
        else:
            self.lbl_hint.grid_remove()
        if state == "title":
            self.lbl_ov.grid_remove()
            self.sep.grid_remove()
        else:
            self.lbl_ov.grid()
            self.sep.grid()

    def set_hint(self, text):
        self.lbl_hint.config(text=text)


# ------------------------------------------------ 纸面列表
class ListView(tk.Canvas):
    """mono 表头 + 1px 细线 + 金色选中态（金 11% 底 + 1px 金 45% 内环）"""

    def __init__(self, master, columns, row_height, empty_text="", header=True,
                 on_open=None, on_menu=None, on_select=None, parent_bg=CARD,
                 app=None):
        tk.Canvas.__init__(self, master, bg=parent_bg, bd=0, highlightthickness=0,
                           takefocus=1)
        self.app = app
        self._pb = parent_bg
        self.columns = columns
        self.row_h = row_height
        self.header_h = max(15, int(round(row_height * 0.72))) if header else 0
        self.empty_text = empty_text
        self.on_open = on_open
        self.on_menu = on_menu
        self.on_select = on_select
        self.rows = []
        self.sel = set()
        self.anchor = 0
        self.hover = None
        self.offset = 0
        self.sb_w = 7
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<Button-1>", self._on_click)
        self.bind("<Double-Button-1>", self._on_double)
        self.bind("<Button-3>", self._on_right)
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._on_leave)
        self.bind("<MouseWheel>", self._on_wheel)
        self.bind("<Up>", lambda e: self._key_move(-1))
        self.bind("<Down>", lambda e: self._key_move(1))

    def set_rows(self, rows, keep_selection=False):
        old = set(self.sel)
        self.rows = rows or []
        self.sel = set(i for i in old if i < len(self.rows)) if keep_selection else set()
        self._clamp()
        self.redraw()

    def selected_indices(self):
        return sorted(self.sel)

    def set_row_height(self, h):
        self.row_h = h
        self.header_h = max(15, int(round(h * 0.72)))
        self.redraw()

    def set_column_width(self, key, w):
        """v3.6.1：按档位改写固定列宽，立即重绘，避免窄档列间文字互相覆盖。"""
        changed = False
        for c in self.columns:
            if c.get("key") != key:
                continue
            if w:
                if c.get("w") != int(w):
                    c["w"] = int(w)
                    changed = True
            elif c.get("w"):
                c.pop("w", None)
                changed = True
        if changed:
            self.redraw()
        return changed

    def _visible_count(self):
        h = self.winfo_height() - self.header_h
        return max(1, int(h // max(1, self.row_h)))

    def _clamp(self):
        vis = self._visible_count()
        max_off = max(0, len(self.rows) - vis)
        self.offset = max(0, min(self.offset, max_off))

    def _spans(self):
        w = max(1, self.winfo_width()) - self.sb_w - 2
        fixed = sum(c["w"] for c in self.columns if c.get("w"))
        flex = [c for c in self.columns if not c.get("w")]
        rest = max(0, w - fixed)
        out = []
        x = 1.0
        for c in self.columns:
            wid = c["w"] if c.get("w") else int(rest / max(1, len(flex)))
            out.append((x, x + wid))
            x += wid
        return out, x

    def _row_index(self, y):
        if y < self.header_h:
            return None
        idx = self.offset + int((y - self.header_h) // max(1, self.row_h))
        if 0 <= idx < len(self.rows):
            return idx
        return None

    @staticmethod
    def _ellipsis(font, text, maxw):
        try:
            if font.measure(text) <= maxw:
                return text
        except Exception:
            return text
        out = text
        while out and font.measure(out + "…") > maxw:
            out = out[:-1]
        return (out + "…") if out else ""

    def redraw(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 6 or h <= 6:
            return
        spans, total_w = self._spans()
        f_body = tkfont.Font(font="FBody")
        f_small = tkfont.Font(font="FBodySm")
        f_mono = tkfont.Font(font="FMono")
        f_badge = tkfont.Font(font="FMonoBadge")
        f_head = tkfont.Font(font="FMonoHead")
        f_item = tkfont.Font(font="FItemTitle")

        if self.header_h:
            hy = self.header_h / 2.0
            for c, (sx1, sx2) in zip(self.columns, spans):
                title = (c.get("title") or "").upper()
                if not title:
                    continue
                al = c.get("align", "w")
                # v3.3 表头：Consolas 11px 全大写 + 1.6px 字距，放不下时先收字距再省略
                maxw = max(10, (sx2 - sx1) - 10)
                track = TRACK_HEAD
                if tracked_width(f_head, title, track) > maxw:
                    track = 0.0
                    if tracked_width(f_head, title, track) > maxw:
                        title = self._ellipsis(f_head, title, maxw)
                if al == "e":
                    draw_tracked(self, sx2 - 6, hy, title, f_head, INK3,
                                 anchor="e", track=track)
                elif al == "c":
                    draw_tracked(self, (sx1 + sx2) / 2.0, hy, title, f_head,
                                 INK3, anchor="center", track=track)
                else:
                    draw_tracked(self, sx1 + 6, hy, title, f_head, INK3,
                                 anchor="w", track=track)
            self.create_line(1, self.header_h - 1, total_w, self.header_h - 1,
                             fill=mix(CARD, INK, 0.13))

        if not self.rows:
            # 空态：左对齐小一号文本，不做居中大留白
            self.create_text(2, self.header_h + 9, text=self.empty_text, fill=INK3,
                             font=f_small, anchor="nw", justify="left")
            return

        vis = self._visible_count()
        for pos in range(vis):
            idx = self.offset + pos
            if idx >= len(self.rows):
                break
            row = self.rows[idx]
            y0 = self.header_h + pos * self.row_h
            y1 = y0 + self.row_h
            if idx != self.offset:
                self.create_line(1, y0, total_w, y0, fill=mix(CARD, INK, 0.09))
            if idx in self.sel:
                self.create_polygon(rrect(1.5, y0 + 1.5, total_w - 1.5, y1 - 1.5, 6),
                                    smooth=True, fill=GOLD_T11, outline="")
                self.create_polygon(rrect(1.5, y0 + 1.5, total_w - 1.5, y1 - 1.5, 6),
                                    smooth=True, fill="", outline=GOLD_RING, width=1)
            elif self.hover == idx:
                self.create_polygon(rrect(1.5, y0 + 1.5, total_w - 1.5, y1 - 1.5, 6),
                                    smooth=True, fill=BLOCK, outline="")

            cy = (y0 + y1) / 2.0
            for c, (sx1, sx2) in zip(self.columns, spans):
                kind = c.get("kind", "text")
                key = c["key"]
                if kind == "dot":
                    bad = row.get("status") == "bad"
                    col = RED if bad else GREEN
                    cx = sx1 + 9
                    # 5px 圆点 + 3px 金色光晕（0 0 0 3px rgba(154,123,45,.11)）
                    halo = mix(CARD, GOLD, 0.11) if not bad else mix(CARD, RED, 0.11)
                    self.create_oval(cx - 5.5, cy - 5.5, cx + 5.5, cy + 5.5,
                                     fill=halo, outline="")
                    self.create_oval(cx - 2.5, cy - 2.5, cx + 2.5, cy + 2.5,
                                     fill=col, outline="")
                    continue
                val = row.get(key, "")
                if kind == "badge":
                    txt = str(val)
                    # v3.6.1：徽标宽度不得超过本列宽，避免越界压到右侧路径文字
                    bw_max = max(14.0, (sx2 - sx1) - 4)
                    bw = min(f_badge.measure(txt) + 14, bw_max)
                    if f_badge.measure(txt) + 14 > bw_max:
                        txt = self._ellipsis(f_badge, txt, max(6, bw - 10))
                    bh = min(max(15, self.row_h - 11), 18)
                    bx1 = sx1 + 2
                    # 徽标：#FBF5E8 底 + 1px hairline
                    self.create_polygon(rrect(bx1, cy - bh / 2.0, bx1 + bw,
                                              cy + bh / 2.0, 4), smooth=True,
                                        fill=BLOCK, outline=HAIR_CARD)
                    self.create_text(bx1 + bw / 2.0, cy, text=txt, fill=INK2,
                                     font=f_badge, anchor="center")
                    continue
                if val is None or val == "":
                    continue
                if kind == "mono":
                    font = f_mono
                elif c.get("serif"):
                    font = f_item
                else:
                    font = f_body
                fg = INK3 if kind == "mono" else INK
                if kind == "text" and row.get("status") == "bad":
                    fg = RED
                pad = 6
                maxw = max(10, (sx2 - sx1) - pad * 2)
                txt = self._ellipsis(font, str(val), maxw)
                al = c.get("align", "w")
                if al == "e":
                    self.create_text(sx2 - pad, cy, text=txt, fill=fg, font=font,
                                     anchor="e")
                elif al == "c":
                    self.create_text((sx1 + sx2) / 2.0, cy, text=txt, fill=fg,
                                     font=font, anchor="center")
                else:
                    self.create_text(sx1 + pad, cy, text=txt, fill=fg, font=font,
                                     anchor="w")

        self._draw_scrollbar(h, vis)

    def _draw_scrollbar(self, h, vis):
        total = len(self.rows)
        if total <= vis:
            return
        w = self.winfo_width()
        track_x1 = w - self.sb_w + 1
        track_x2 = w - 2
        top = self.header_h + 2
        bot = h - 2
        if bot - top < 10:
            return
        self.create_polygon(rrect(track_x1, top, track_x2, bot, 3), smooth=True,
                            fill=mix(CARD, HAIR_CARD, 0.45), outline="")
        ratio = vis / float(total)
        th = max(18, (bot - top) * ratio)
        max_off = max(1, total - vis)
        ty = top + (bot - top - th) * (self.offset / float(max_off))
        self.create_polygon(rrect(track_x1 + 1, ty, track_x2 - 1, ty + th, 2),
                            smooth=True, fill=mix(CARD, GOLD, 0.30), outline="")

    # ---- 交互
    def _on_click(self, event):
        self.focus_set()
        idx = self._row_index(event.y)
        if idx is None:
            self.sel = set()
            self.redraw()
            if callable(self.on_select):
                self.on_select(self.selected_indices())
            return
        ctrl = bool(event.state & 0x0004)
        shift = bool(event.state & 0x0001)
        if ctrl:
            if idx in self.sel:
                self.sel.discard(idx)
            else:
                self.sel.add(idx)
                self.anchor = idx
        elif shift and self.sel:
            a, b = min(self.anchor, idx), max(self.anchor, idx)
            self.sel = set(range(a, b + 1))
        else:
            self.sel = {idx}
            self.anchor = idx
        self.redraw()
        if callable(self.on_select):
            self.on_select(self.selected_indices())

    def _on_double(self, event):
        idx = self._row_index(event.y)
        if idx is not None and callable(self.on_open):
            self.on_open(idx)

    def _on_right(self, event):
        idx = self._row_index(event.y)
        if idx is None:
            return
        if idx not in self.sel:
            self.sel = {idx}
            self.anchor = idx
            self.redraw()
            if callable(self.on_select):
                self.on_select(self.selected_indices())
        if callable(self.on_menu):
            self.on_menu(event, idx)

    def _on_motion(self, event):
        idx = self._row_index(event.y)
        if idx != self.hover:
            self.hover = idx
            self.redraw()

    def _on_leave(self, _e):
        if self.hover is not None:
            self.hover = None
            self.redraw()

    def _on_wheel(self, event):
        # 列表自身能滚时吃掉滚轮；到顶/到底或行数不足时交回外层栏目滚动
        if not self.rows:
            return None
        max_off = max(0, len(self.rows) - self._visible_count())
        if max_off <= 0:
            return None
        step = -1 if event.delta > 0 else 1
        old = self.offset
        self.offset = max(0, min(max_off, self.offset + step * 3))
        if self.offset == old:
            return None
        self.redraw()
        return "break"

    def _key_move(self, delta):
        if not self.rows:
            return
        cur = min(self.sel) if self.sel else -1
        nxt = max(0, min(len(self.rows) - 1, cur + delta))
        self.sel = {nxt}
        self.anchor = nxt
        vis = self._visible_count()
        if nxt < self.offset:
            self.offset = nxt
        elif nxt >= self.offset + vis:
            self.offset = nxt - vis + 1
        self.redraw()
        if callable(self.on_select):
            self.on_select(self.selected_indices())


# ------------------------------------------------ 顶栏（60px 渐变 + 双层字标 + 胶囊 + 时钟 + 刷新）
class TopBar(tk.Canvas):
    def __init__(self, master, app):
        tk.Canvas.__init__(self, master, bg=TOP_B, bd=0, highlightthickness=0,
                           height=60)
        self.app = app
        self._start = datetime.datetime.now()
        self._hot_refresh = False
        self._r_refresh = None
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<Button-1>", self._on_click)
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._on_leave)

    def redraw(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 20:
            return
        grad2_fill(self, 0, 0, w, h, 0, TOP_A, TOP_MID, TOP_B, split=0.42)
        # 下缘 1px 细线：内侧 1px 亮线 + 外侧 hairline，形成明确的栏体收边
        self.create_line(0, h - 2.5, w, h - 2.5, fill="#FFFCF3")
        self.create_line(0, h - 0.5, w, h - 0.5, fill=HAIR_DEEP)

        # 品牌徽标：黑底金色电源环（与 exe 文件图标同源，v3.5）
        lx, ly, ls = 16, (h - 28) / 2.0, 28
        draw_power_badge(self, lx, ly, ls, tags=("brandbadge",))

        # 双层字标
        tx = lx + ls + 10
        # v3.3：上层等宽小字标（大写 + 1.9px 字距），下层 Georgia 衬线字标 20px
        try:
            f_ov = tkfont.Font(font="FMonoOv")
        except Exception:
            f_ov = None
        draw_tracked(self, tx, ly - 1, "LIVERMORE", f_ov, INK3,
                     anchor="w", track=TRACK_BRAND)
        try:
            fnt = self.app._fonts["FBrandLg"]
        except Exception:
            fnt = None
        tlen = draw_tracked(self, tx, ly + 20, "TERMINAL", fnt, GOLD_D1,
                            anchor="w", track=0.6) or 96
        cn_x = tx + tlen + 10
        self.create_text(cn_x, ly + 20, anchor="w",
                         text="一 键 启 动 器",
                         fill=INK3, font="FBrandCn")
        brand_end = cn_x + 118

        # 状态胶囊（999 圆角 / 34px 高 / hairline）
        px = brand_end + 16
        pill_w = 172
        # 右侧预留：右缘 16 + 刷新 34 + 间距 16 + 时钟 84 + 间隙 20 = 170
        px2 = min(px + pill_w, w - 170)
        if px2 - px > 70:
            cy = h / 2.0
            self.create_polygon(rrect(px, cy - 16, px2, cy + 16, 999), smooth=True,
                                fill=BLOCK, outline=HAIR_CARD)
            self.create_line(px + 17, cy - 16.5, px2 - 17, cy - 16.5,
                             fill="#FFFDF7")
            ok = not self.app.missing_count()
            col = GREEN if ok else RED
            cx = px + 16
            self.create_oval(cx - 5.5, cy - 5.5, cx + 5.5, cy + 5.5,
                             fill=mix(BLOCK, col, 0.12), outline="")
            self.create_oval(cx - 2.5, cy - 2.5, cx + 2.5, cy + 2.5, fill=col,
                             outline="")
            self.create_text(px + 28, cy, anchor="w", fill=INK2, font="FBodySm",
                             text="%d 组 · %d 项" % (len(self.app.cfg["groups"]),
                                                    self.app.item_total()))

        cy = h / 2.0

        # 右侧布局（v3.4）：刷新按钮贴右缘，两行时钟右对齐贴其左侧，间距统一 16px
        rx = w - 16 - 34
        clock_r = rx - 16
        now = datetime.datetime.now()
        self.create_text(clock_r, cy - 9, anchor="e",
                         text=now.strftime("%H:%M:%S"), fill=INK, font="FClock")
        self.create_text(clock_r, cy + 10, anchor="e",
                         text=now.strftime("%Y-%m-%d"), fill=INK3, font="FMono")

        # 刷新按钮（34×34 / radius 8 / hairline），命中区域按 34px 方块计算
        hot = self._hot_refresh
        self.create_polygon(rrect(rx, cy - 17, rx + 34, cy + 17, 8), smooth=True,
                            fill=GOLD_T11 if hot else BLOCK,
                            outline=GOLD_RING if hot else HAIR_CARD)
        self.create_line(rx + 9, cy - 16.5, rx + 25, cy - 16.5, fill="#FFFDF7")
        self.create_arc(rx + 11, cy - 6, rx + 23, cy + 6, start=40, extent=280,
                        style="arc", outline=GOLD_D1 if hot else INK2, width=1)
        self._r_refresh = (rx, cy - 17, rx + 34, cy + 17)

    # -- 顶栏交互：命中区域先算矩形再分发，避免“看着能点却点不动”
    @staticmethod
    def _in_rect(r, x, y):
        return bool(r) and r[0] <= x <= r[2] and r[1] <= y <= r[3]

    def _on_click(self, event):
        if self._in_rect(getattr(self, "_r_refresh", None), event.x, event.y):
            self.app.refresh_groups()
            self.app.set_status("已刷新分组与启动项", "ok")
            return "break"
        return None

    def _on_motion(self, event):
        inside = self._in_rect(getattr(self, "_r_refresh", None), event.x, event.y)
        if inside != self._hot_refresh:
            self._hot_refresh = inside
            self.configure(cursor="hand2" if inside else "")
            self.redraw()
        else:
            self.configure(cursor="hand2" if inside else "")

    def _on_leave(self, _e):
        if self._hot_refresh:
            self._hot_refresh = False
            self.configure(cursor="")
            self.redraw()

    def tick(self):
        try:
            self.redraw()
        except Exception:
            pass


# ------------------------------------------------ 底栏（34px 渐变 + 状态点）
class BottomBar(tk.Canvas):
    def __init__(self, master, app):
        tk.Canvas.__init__(self, master, bg=BOT_B, bd=0, highlightthickness=0,
                           height=34)
        self.app = app
        self.message = "就绪"
        self.level = "ok"
        self.bind("<Configure>", lambda e: self.redraw())

    def set_message(self, text, level="ok"):
        self.message = text or ""
        self.level = level
        self.redraw()

    def redraw(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 20:
            return
        grad_fill(self, 0, 0, w, h, 0, BOT_A, BOT_B)
        self.create_line(0, 0.5, w, 0.5, fill=HAIR_DEEP)
        self.create_line(0, 1.5, w, 1.5, fill="#FFFDF7")
        col = {"ok": GREEN, "warn": RED, "info": BLUE}.get(self.level, GREEN)
        cy = h / 2.0
        # 5px 圆点 + 3px 光晕
        self.create_oval(11.5, cy - 5.5, 22.5, cy + 5.5,
                         fill=mix(BOT_A, col, 0.11), outline="")
        self.create_oval(14.5, cy - 2.5, 19.5, cy + 2.5, fill=col, outline="")
        self.create_text(28, cy, anchor="w", text=self.message, fill=INK2,
                         font="FBodySm")
        self.create_text(w - 12, cy, anchor="e",
                         text="CONFIG · %%APPDATA%%\\%s" % CONFIG_DIR_NAME,
                         fill=INK3, font="FMono")


# ------------------------------------------------ 独立滚动栏（三栏各滚各的）
class ScrollPanel(tk.Frame):
    """每一栏独立的滚动容器：内容超高时本栏自行滚动，不牵连其它栏。

    - 只在确实溢出时显示 4px 自绘滚动条（页底色，静止时不占视觉）
    - 滚轮由 App 全局路由，指针落在哪栏就滚哪栏
    - 尺寸变化时只在高度真正改变时重设内窗尺寸，避免反复重绘闪烁
    """

    def __init__(self, master, width=None, fill=True, parent_bg=PAGE):
        tk.Frame.__init__(self, master, bg=parent_bg, bd=0,
                          highlightthickness=0)
        self._pb = parent_bg
        self._fill = fill
        self._last_h = -1
        self._last_w = -1
        self._hot = False
        self._yview = (0.0, 1.0)
        if width:
            self.config(width=width)
            self.pack_propagate(False)

        self.canvas = tk.Canvas(self, bg=parent_bg, bd=0,
                                highlightthickness=0, takefocus=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb = tk.Canvas(self, width=7, bg=parent_bg, bd=0,
                             highlightthickness=0, takefocus=0)
        self.vsb.pack(side="right", fill="y")
        self.vsb.bind("<Button-1>", self._sb_jump)
        self.vsb.bind("<B1-Motion>", self._sb_jump)
        self.vsb.bind("<Enter>", lambda e: self._draw_sb(hot=True))
        self.vsb.bind("<Leave>", lambda e: self._draw_sb(hot=False))

        self.inner = tk.Frame(self.canvas, bg=parent_bg, bd=0,
                              highlightthickness=0)
        self._win = self.canvas.create_window(0, 0, window=self.inner,
                                              anchor="nw")
        self.canvas.configure(yscrollcommand=self._on_yscroll,
                              yscrollincrement=max(8, MIN_HIT // 3))
        self.inner.bind("<Configure>", lambda e: self._sync())
        self.canvas.bind("<Configure>", lambda e: self._sync())
        self._last_req = -1
        self.after(160, self._watch)

    def _watch(self):
        """子项 reqheight 变化不一定触发 Configure（内窗高度被本容器固定），
        因此低频轮询 reqheight，确保 scrollregion 始终与内容一致。"""
        try:
            if not self.winfo_exists():
                return
            req = self.inner.winfo_reqheight()
            if req != self._last_req:
                self._last_req = req
                self._sync()
            self.after(160, self._watch)
        except Exception:
            return

    # -- 布局同步
    def _sync(self):
        cv = self.canvas
        cvw = cv.winfo_width()
        cvh = cv.winfo_height()
        if cvw <= 1 or cvh <= 1:
            return
        req = self.inner.winfo_reqheight()
        # v3.2：滚动条只在真正溢出时占位。不溢出时宽度归 0，
        # 避免固定 7px 抢走内容宽度导致窄窗口下文字被裁。
        need = req > cvh + 1
        sbw = 7 if need else 0
        if int(float(self.vsb.cget("width"))) != sbw:
            self.vsb.configure(width=sbw)
            cvw = max(1, self.winfo_width() - sbw)
        h = max(req, cvh) if self._fill else req
        if h != self._last_h or cvw != self._last_w:
            self._last_h = h
            self._last_w = cvw
            cv.itemconfigure(self._win, width=cvw, height=h)
            cv.configure(scrollregion=(0, 0, cvw, h))
        self._draw_sb()

    def _on_yscroll(self, first, last):
        self._yview = (float(first), float(last))
        self._draw_sb()

    # -- 滚动条
    def _draw_sb(self, hot=None):
        if hot is not None:
            self._hot = hot
        c = self.vsb
        try:
            c.delete("all")
        except Exception:
            return
        h = c.winfo_height()
        w = c.winfo_width()
        first, last = self._yview
        if h <= 8 or (last - first) >= 0.999:
            return
        y1 = int(first * h) + 2
        y2 = max(y1 + 20, int(last * h) - 2)
        col = GOLD_RING if self._hot else "#D6CEBB"
        c.create_polygon(rrect(w / 2.0 - 2, y1, w / 2.0 + 2, y2, 2),
                         smooth=True, fill=col, outline="")

    def _sb_jump(self, event):
        h = max(1, self.vsb.winfo_height())
        first, last = self._yview
        span = max(0.02, last - first)
        self.canvas.yview_moveto(max(0.0, min(1.0 - span,
                                              event.y / float(h) - span / 2)))

    # -- 滚轮（由 App 路由调用）
    def scroll_wheel(self, delta):
        first, last = self._yview
        if (last - first) >= 0.999:
            return False
        self.canvas.yview_scroll(-3 if delta > 0 else 3, "units")
        return True

    def reset_scroll(self):
        self.canvas.yview_moveto(0.0)


# ------------------------------------------------ 1px 细线分区容器
class CellGrid(tk.Frame):
    """外框 hairline + gap 1px：靠缝隙形成表格线（页面 .metrics-grid 做法）"""

    def __init__(self, master, cols, rows=1, gap=1, radius=10, parent_bg=CARD,
                 min_w=0, min_h=MIN_HIT):
        tk.Frame.__init__(self, master, bg=CELL_LINE, bd=0, highlightthickness=0)
        self._pb = parent_bg
        self.cols = cols
        self.rows = rows
        self.radius = radius
        self._min_w = min_w
        self._min_h = min_h
        self.cells = []
        for c in range(cols):
            self.grid_columnconfigure(c, weight=1, uniform="cg",
                                      minsize=self._min_w)
        for r in range(rows):
            self.grid_rowconfigure(r, weight=1, uniform="rg",
                                   minsize=self._min_h)
        for r in range(rows):
            for c in range(cols):
                f = tk.Frame(self, bg=CARD, bd=0, highlightthickness=0)
                f.grid(row=r, column=c, sticky="nsew",
                       padx=(1, 1 if c == cols - 1 else 0),
                       pady=(1, 1 if r == rows - 1 else 0))
                self.cells.append(f)
        # 四角蒙版：抵消 hairline 的直角，模拟容器 radius 10
        if radius and radius >= 4:
            for anchor, (ax, ay, st, ex) in {
                "nw": (0, 0, 90, 90),
                "ne": (1, 0, 0, 90),
                "sw": (0, 1, 180, 90),
                "se": (1, 1, 270, 90),
            }.items():
                cv = tk.Canvas(self, width=radius, height=radius, bg=parent_bg,
                               bd=0, highlightthickness=0)
                cv.create_arc(0, 0, radius * 2, radius * 2, start=st, extent=ex,
                              style="arc", outline=CELL_LINE)
                cv.place(relx=ax, rely=ay, x=0, y=0,
                         anchor=("n" if ay == 0 else "s") +
                                ("w" if ax == 0 else "e"))


# ------------------------------------------------ 指标格
class MetricCell(tk.Frame):
    def __init__(self, master, overline, parent_bg=CARD):
        tk.Frame.__init__(self, master, bg=parent_bg, bd=0, highlightthickness=0)
        self._state = ("—", "", None)
        self.lbl_ov = TrackText(self, text=overline.upper(), bg=parent_bg,
                                fg=INK3, font="FMonoOv", track=TRACK_OVER,
                                anchor="w")
        self.lbl_ov.pack(fill="x", pady=(8, 1), padx=9)
        self.val = tk.Label(self, text="—", bg=parent_bg, fg=INK, font="FMonoVal",
                            anchor="w")
        self.val.pack(fill="x", padx=9)
        self.sub = tk.Label(self, text="", bg=parent_bg, fg=INK3, font="FBodySm",
                            anchor="w")
        self.sub.pack(fill="x", padx=9, pady=(0, 8))

    def set(self, value, sub="", color=None):
        self._state = (value, sub, color)
        self.val.config(text=str(value), fg=color or INK)
        self.sub.config(text=sub)


# ------------------------------------------------ 规则行（DISCIPLINE 风格）
class RuleRow(tk.Frame):
    def __init__(self, master, index, text, parent_bg=CARD):
        tk.Frame.__init__(self, master, bg=parent_bg, bd=0, highlightthickness=0)
        tk.Label(self, text="%02d" % index, bg=parent_bg, fg=GOLD_D1,
                 font="FMonoSm").pack(side="left")
        self.lbl = tk.Label(self, text=text, bg=parent_bg, fg=INK2,
                            font="FBodySm", anchor="w", justify="left",
                            wraplength=222)
        self.lbl.pack(side="left", fill="x", expand=True, padx=(8, 0), pady=4)
        self.bind("<Configure>", self._rewrap)

    def _rewrap(self, event):
        """折行宽度跟随实际可用宽度，窄窗口下不再左右被裁。"""
        wrap = max(60, event.width - 34)
        if abs(int(self.lbl.cget("wraplength")) - wrap) > 1:
            self.lbl.configure(wraplength=wrap)


# ------------------------------------------------ 进度条
class Meter(tk.Canvas):
    def __init__(self, master, width=110, height=6, parent_bg=CARD):
        tk.Canvas.__init__(self, master, width=width, height=height, bg=parent_bg,
                           bd=0, highlightthickness=0)
        self._pb = parent_bg
        self.value = 0.0
        self.bind("<Configure>", lambda e: self.redraw())

    def set(self, v):
        self.value = max(0.0, min(1.0, float(v)))
        self.redraw()

    def redraw(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 4:
            return
        self.create_polygon(rrect(0, h / 2.0 - 1.5, w, h / 2.0 + 1.5, 2),
                            smooth=True, fill="#DCDDDA", outline="")
        fw = max(0.0, (w - 2) * self.value)
        if fw > 1:
            self.create_polygon(rrect(0, h / 2.0 - 1.5, fw, h / 2.0 + 1.5, 2),
                                smooth=True, fill=GOLD, outline="")


# ------------------------------------------------ 弹窗：通用外壳
def _dialog_shell(parent, title, width, height):
    win = tk.Toplevel(parent)
    win.title(title)
    win.configure(bg=PAGE)
    win.resizable(False, False)
    win.transient(parent)
    try:
        win.attributes("-topmost", True)
    except Exception:
        pass
    sw = parent.winfo_screenwidth()
    sh = parent.winfo_screenheight()
    x = int(max(0, (sw - width) / 2))
    y = int(max(0, (sh - height) / 3))
    win.geometry("%dx%d+%d+%d" % (width, height, x, y))
    return win


def _field_row(parent, label, width_chars=30):
    row = tk.Frame(parent, bg=CARD, bd=0, highlightthickness=0)
    row.pack(fill="x", pady=4)
    tk.Label(row, text=label, bg=CARD, fg=INK3, font="FBodySm", anchor="w",
             width=9).pack(side="left")
    wrap = tk.Frame(row, bg=HAIR_CARD, bd=0, highlightthickness=0)
    wrap.pack(side="left", fill="x", expand=True)
    ent = tk.Entry(wrap, bd=0, relief="flat", bg=INPUT_FILL, fg=INK, font="FBody",
                   insertbackground=GOLD_D1, width=width_chars,
                   highlightthickness=0)
    ent.pack(fill="x", padx=1, pady=1, ipady=4, ipadx=6)
    return row, ent


# ------------------------------------------------ 弹窗：文本输入
def ask_text(parent, title, prompt, initial=""):
    win = _dialog_shell(parent, title, 420, 172)
    holder = tk.Frame(win, bg=PAGE)
    holder.pack(fill="both", expand=True, padx=12, pady=12)
    card = Card(holder, parent_bg=PAGE, pad_t=14, pad_b=14, pad_l=16, pad_r=16)
    card.pack(fill="both", expand=True)
    tk.Label(card.body, text=prompt, bg=CARD, fg=INK, font="FTitle",
             anchor="w").pack(fill="x")
    _, ent = _field_row(card.body, "内容", 32)
    ent.insert(0, initial or "")
    ent.focus_set()
    try:
        ent.selection_range(0, "end")
    except Exception:
        pass
    result = {"v": None}

    def ok(_e=None):
        result["v"] = ent.get().strip()
        win.destroy()

    def cancel(_e=None):
        result["v"] = None
        win.destroy()

    bar = tk.Frame(card.body, bg=CARD)
    bar.pack(fill="x", pady=(10, 0))
    Btn(bar, "确定", ok, kind="primary", padx=18).pack(side="right")
    Btn(bar, "取消", cancel, padx=14).pack(side="right", padx=(0, 8))
    win.bind("<Return>", ok)
    win.bind("<Escape>", cancel)
    win.grab_set()
    parent.wait_window(win)
    return result["v"]


# ------------------------------------------------ 弹窗：启动项编辑
class ItemDialog:
    def __init__(self, parent, existing=None):
        self.result = None
        existing = existing or {}
        win = _dialog_shell(parent, "启动项", 520, 320)
        self.win = win
        holder = tk.Frame(win, bg=PAGE)
        holder.pack(fill="both", expand=True, padx=12, pady=12)
        card = Card(holder, parent_bg=PAGE, pad_l=18, pad_r=18, pad_t=14, pad_b=16)
        card.pack(fill="both", expand=True)
        body = card.body

        tk.Label(body, text="名称", bg=CARD, fg=INK3, font="FBodySm",
                 anchor="w").pack(fill="x")
        _, self.ent_name = _field_row(body, "", 40)
        body.pack_propagate(False)

        tk.Label(body, text="路径 / 网址", bg=CARD, fg=INK3, font="FBodySm",
                 anchor="w").pack(fill="x", pady=(6, 0))
        prow = tk.Frame(body, bg=CARD)
        prow.pack(fill="x", pady=2)
        pwrap = tk.Frame(prow, bg=HAIR_CARD, bd=0, highlightthickness=0)
        pwrap.pack(side="left", fill="x", expand=True)
        self.ent_path = tk.Entry(pwrap, bd=0, relief="flat", bg=INPUT_FILL, fg=INK,
                                 font="FBody", insertbackground=GOLD_D1,
                                 highlightthickness=0)
        self.ent_path.pack(fill="x", padx=1, pady=1, ipady=4, ipadx=6)

        tk.Label(body, text="类型", bg=CARD, fg=INK3, font="FBodySm",
                 anchor="w").pack(fill="x", pady=(8, 0))
        trow = tk.Frame(body, bg=CARD)
        trow.pack(fill="x", pady=2)
        self.var_type = tk.StringVar(value=TYPE_LABELS.get(
            existing.get("type") or "app", "程序"))
        self.cbo = ttk.Combobox(trow, textvariable=self.var_type, state="readonly",
                                values=["程序", "文件", "文件夹", "网址"],
                                font="FBody", style="Paper.TCombobox")
        self.cbo.pack(side="left", ipady=2)

        bar = tk.Frame(body, bg=CARD)
        bar.pack(side="bottom", fill="x", pady=(12, 0))
        Btn(bar, "保存", self._ok, kind="primary", padx=20).pack(side="right")
        Btn(bar, "取消", lambda: self.win.destroy(), padx=14).pack(
            side="right", padx=(0, 8))
        Btn(bar, "选择程序", lambda: self._browse("app"), padx=12).pack(
            side="left")
        Btn(bar, "选择文件", lambda: self._browse("file"), padx=12).pack(
            side="left", padx=(8, 0))
        Btn(bar, "选择文件夹", lambda: self._browse("folder"), padx=12).pack(
            side="left", padx=(8, 0))

        self.ent_name.insert(0, existing.get("name", "") or "")
        self.ent_path.insert(0, existing.get("path", "") or "")
        self.ent_path.bind("<KeyRelease>", self._auto_name)
        self.cbo.bind("<<ComboboxSelected>>", self._on_type)
        win.bind("<Return>", self._ok)
        win.bind("<Escape>", lambda e: self.win.destroy())
        win.grab_set()
        win.wait_window()

    def _on_type(self, _e=None):
        pass

    def _auto_name(self, _e=None):
        if (self.ent_name.get() or "").strip():
            return
        p = (self.ent_path.get() or "").strip()
        if p:
            base = os.path.basename(p.rstrip("\\/")) or p
            if base:
                self.ent_name.insert(0, base)

    def _browse(self, kind):
        if kind == "app":
            p = filedialog.askopenfilename(
                title="选择程序",
                filetypes=[("程序", "*.exe;*.bat;*.cmd;*.lnk"), ("全部", "*.*")])
            if p:
                self.ent_path.delete(0, "end")
                self.ent_path.insert(0, p)
                self.var_type.set("程序")
        elif kind == "file":
            p = filedialog.askopenfilename(title="选择文件")
            if p:
                self.ent_path.delete(0, "end")
                self.ent_path.insert(0, p)
                self.var_type.set("文件")
        else:
            p = filedialog.askdirectory(title="选择文件夹")
            if p:
                self.ent_path.delete(0, "end")
                self.ent_path.insert(0, p)
                self.var_type.set("文件夹")
        if not (self.ent_name.get() or "").strip():
            self._auto_name()

    def _ok(self, _e=None):
        path = (self.ent_path.get() or "").strip()
        if not path:
            messagebox.showwarning("提示", "请填写路径或网址", parent=self.win)
            return
        name = (self.ent_name.get() or "").strip()
        if not name:
            name = os.path.basename(path.rstrip("\\/")) or path
        self.result = {"name": name, "path": path,
                       "type": LABEL_TYPES.get(self.var_type.get(),
                                               guess_type(path))}
        self.win.destroy()


# ------------------------------------------------ 弹窗：使用说明
def show_help(parent):
    win = _dialog_shell(parent, "使用说明", 560, 470)
    holder = tk.Frame(win, bg=PAGE)
    holder.pack(fill="both", expand=True, padx=12, pady=12)
    card = Card(holder, parent_bg=PAGE, pad_l=20, pad_r=20, pad_t=16, pad_b=16)
    card.pack(fill="both", expand=True)
    body = card.body

    Overline(body, "help", "使用说明",
             hint="%s %s" % (APP_SUB, APP_VERSION)).pack(fill="x")

    txt = tk.Text(body, bd=0, relief="flat", bg=CARD, fg=INK2, font="FBodySm",
                  wrap="word", highlightthickness=0, height=16)
    txt.pack(fill="both", expand=True, pady=(10, 0))
    lines = [
        "1. 首次运行不预置任何分组，点击左栏「新建分组」开始。",
        "2. 选中分组后，在中栏「添加」菜单里加入程序、文件、文件夹或网址。",
        "3. 双击启动项可直接打开；右键可编辑、定位或删除；上移下移调整顺序。",
        "4. 右栏「一键启动」会按当前顺序依次打开本组全部项目。",
        "5. 启动间隔可在右栏底部设置，默认 400 毫秒；可勾选启动后最小化窗口。",
        "6. 配置保存在 %%APPDATA%%\\%s\\%s，可导出备份或导入恢复。"
        % (CONFIG_DIR_NAME, CONFIG_FILE_NAME),
        "7. 路径失效的项目会以红色标出，可在「路径」列核对后重新编辑。",
        "8. 分组名冲突会自动去重，配置损坏时自动回退为空配置并重建。",
    ]
    txt.insert("1.0", "\n".join(lines))
    txt.config(state="disabled")

    bar = tk.Frame(body, bg=CARD)
    bar.pack(fill="x", pady=(10, 0))
    Btn(bar, "知道了", win.destroy, kind="primary", padx=20).pack(side="right")
    Btn(bar, "打开配置目录", lambda: os.startfile(config_dir()), padx=14).pack(
        side="right", padx=(0, 8))
    win.bind("<Escape>", lambda e: win.destroy())
    win.grab_set()
    parent.wait_window(win)


# ------------------------------------------------ 主程序
class App(tk.Tk):
    def __init__(self):
        tk.Tk.__init__(self)
        self.cfg = load_config()
        self._scale = 1.0
        self._fonts = {}
        self._status_job = None
        self._launch_queue = []
        self._launch_index = 0
        self._launch_group = ""
        self._drop_overlay = None
        self._drop_job = None
        self.dragdrop = None

        self.title("%s v%s" % (APP_NAME, APP_VERSION))
        self.configure(bg=PAGE)
        self._setup_scale()
        self._setup_fonts()
        self._setup_style()
        # 窗口正式图标：标题栏 + 任务栏（v3.5）
        self.icon_path = apply_window_icon(self)

        self._build_top()
        self._build_bottom()
        self._build_center()
        self._bind_keys()
        self._init_drop()

        self.refresh_groups()
        self._update_counter()
        self.set_status("就绪 · 首次使用请先新建分组", "info")
        self._start_clock()

    # ---------------- 尺寸与字体
    def _setup_scale(self):
        try:
            ppp = float(self.winfo_fpixels("1p"))
        except Exception:
            ppp = 1.3333
        if not ppp or ppp < 0.5:
            ppp = 1.3333
        self._dpi_ratio = ppp / 1.3333            # 96dpi 为 1.0
        # 9.5pt 在当前 dpi 下的像素高度，作为行高/命中区域的换算基准
        self._px_body = max(12, int(round(BODY_PT * ppp)))
        self._scale = max(1.0, self._px_body / 13.0)
        self._compact = None
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        w = min(int(sw * 0.94), int(1360 * self._scale))
        h = min(int(sh * 0.92), int(950 * self._scale))
        x = max(0, int((sw - w) / 2))
        y = max(0, int((sh - h) / 2) - int(20 * self._scale))
        self.geometry("%dx%d+%d+%d" % (w, h, x, y))
        # 最小尺寸对齐 1024×700 设计下限；屏幕过小时按屏幕 92% 回退，防止超屏
        mw = min(int(1024 * self._scale), int(sw * 0.92))
        mh = min(int(700 * self._scale), int(sh * 0.90))
        self.minsize(mw, mh)
        self.bind("<Configure>", self._on_app_configure)

    def _on_app_configure(self, event):
        """窄窗口切换紧凑列宽，保证 1024×700 也不溢出、不裁切。"""
        if event.widget is not self:
            return
        want = event.width < int(1180 * self._scale)
        if want == self._compact:
            return
        self._compact = want
        self._apply_columns()

    def _apply_columns(self):
        if not hasattr(self, "leftcol"):
            return
        compact = bool(self._compact)
        self.leftcol.config(width=self.s(268) if compact else self.s(320))
        self.rightcol.config(width=self.s(258) if compact else self.s(300))
        pad = self.s(10) if compact else self.s(16)
        try:
            self.area.pack_configure(padx=pad)
        except Exception:
            pass
        self.area_gap = self.s(10) if compact else self.s(14)
        want_cols = 3 if compact else 6
        if getattr(self, "_metric_box", None) is not None and \
                getattr(self, "_metric_cols", 0) != want_cols:
            self._build_metrics(want_cols)
        # v3.6.1：启动项列表按档位重排列宽。窄档收紧「路径」列，把宽度让给
        # 「名称」弹性列，避免固定列相加后弹性列被挤没、列间文字互相覆盖。
        lst = getattr(self, "lst_items", None)
        if lst is not None:
            if compact:
                widths = {"status": self.s(22), "type": self.s(64),
                          "path": self.s(144)}
            else:
                widths = {"status": self.s(24), "type": self.s(62),
                          "path": self.s(230)}
            for key, wv in widths.items():
                lst.set_column_width(key, wv)
        self._sync_drop_hint_wrap()

    def s(self, v):
        return int(round(v * self._scale))

    def _pick_family(self, candidates, fallback="TkDefaultFont"):
        try:
            avail = set(tkfont.families())
        except Exception:
            avail = set()
        for name in candidates:
            if name in avail:
                return name
        return tkfont.nametofont(fallback).cget("family")

    def _setup_fonts(self):
        """v3.3 三层字体层级：雅黑正文 + Georgia 衬线标题 + Consolas 等宽数值"""
        px = getattr(self, "_px_body", 13)      # 正文 13px（9.5pt）在缩放后的实际像素
        unit = px / float(BODY_PX)              # 1 设计像素在当前缩放下的实际像素

        def pxx(design_px):
            """把 96dpi 设计像素换算成当前缩放下 Tk 需要的负像素字号"""
            return -max(9, int(round(design_px * unit)))

        sans = self._pick_family(SANS_FAMILIES)
        serif = self._pick_family(SERIF_FAMILIES)
        mono = self._pick_family(MONO_FAMILIES)
        self.font_families = {"sans": sans, "serif": serif, "mono": mono}

        def mk(name, family, size, weight="bold", underline=0):
            f = tkfont.Font(self, family=family, size=size, weight=weight,
                            slant="roman", underline=underline)
            self._fonts[name] = f
            return f

        # ---- 第一层：正文 / 按钮 / 列表项（雅黑 9.5pt 粗体，保持 v3.2 基准）
        mk("FBody", sans, -px)
        mk("FBodySm", sans, -max(11, px - 2))
        # ---- 第二层：标题（Georgia 衬线，15 / 17 / 20px，600 字重，轻微字距）
        mk("FTitle", serif, pxx(TITLE_PX), "bold")          # 卡片标题 15px
        mk("FTitleLg", serif, pxx(TITLE_LG_PX), "bold")     # 区块大标题 17px
        mk("FItemTitle", serif, pxx(ITEM_TITLE_PX), "bold")  # 列表项程序名 15px
        mk("FBrandLg", serif, pxx(BRAND_PX), "bold")        # 品牌字标 20px
        mk("FBrandCn", sans, -max(11, px - 1), "bold")      # 中文副标仍走正文层
        # ---- 第三层：数值 / 表头 / 路径 / 配置值 / 徽标 / 快捷键（Consolas 等宽）
        mk("FMono", mono, pxx(MONO_PATH_PX), "normal")      # 路径 / 配置值 12px
        mk("FMonoSm", mono, pxx(MONO_PATH_PX), "normal")
        mk("FMonoHead", mono, pxx(MONO_HEAD_PX), "bold")    # 表头 11px 大写宽字距
        mk("FMonoOv", mono, pxx(MONO_OVER_PX), "bold")      # overline 10px 大写宽字距
        mk("FMonoBadge", mono, pxx(MONO_HEAD_PX), "bold")   # 徽标 11px
        mk("FMonoVal", mono, pxx(MONO_VAL_PX), "bold")      # 指标数值 20px
        mk("FMonoBig", mono, pxx(MONO_BIG_PX), "bold")      # 计数大数值 24px
        mk("FClock", mono, pxx(MONO_CLOCK_PX), "bold")      # 时钟 17px

        # ttk / 原生控件的默认字体跟随正文层
        default = tkfont.nametofont("TkDefaultFont")
        default.configure(family=sans, size=-px, weight="bold")
        for nm in ("TkTextFont", "TkMenuFont", "TkHeadingFont",
                   "TkTooltipFont"):
            try:
                tkfont.nametofont(nm).configure(family=sans, size=-px,
                                                weight="bold")
            except Exception:
                pass
        # 固定宽度字体（日志/路径等）走等宽层
        try:
            tkfont.nametofont("TkFixedFont").configure(
                family=mono, size=pxx(MONO_PATH_PX), weight="normal")
        except Exception:
            pass

    def _setup_style(self):
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except Exception:
            pass
        st.configure("Paper.TCombobox", fieldbackground=INPUT_FILL,
                     background=BLOCK, foreground=INK, arrowcolor=INK2,
                     bordercolor=HAIR_CARD, lightcolor=HAIR_CARD,
                     darkcolor=HAIR_CARD, relief="flat", padding=4)
        st.map("Paper.TCombobox",
               fieldbackground=[("readonly", INPUT_FILL)],
               foreground=[("readonly", INK)],
               bordercolor=[("focus", GOLD_RING)])
        st.configure("Paper.TSpinbox", fieldbackground=INPUT_FILL,
                     background=BLOCK, foreground=INK, arrowcolor=INK2,
                     bordercolor=HAIR_CARD, lightcolor=HAIR_CARD,
                     darkcolor=HAIR_CARD, relief="flat", padding=3)
        st.configure("Paper.TCheckbutton", background=CARD, foreground=INK2,
                     font="FBodySm", focuscolor=CARD, relief="flat")
        st.map("Paper.TCheckbutton",
               background=[("active", CARD)],
               indicatorcolor=[("selected", GOLD_D1), ("!selected", INPUT_FILL)],
               foreground=[("active", INK)])
        try:
            self.option_add("*TCombobox*Listbox.background", CARD)
            self.option_add("*TCombobox*Listbox.foreground", INK)
            self.option_add("*TCombobox*Listbox.font", "FBody")
            self.option_add("*TCombobox*Listbox.selectBackground", GOLD_T11)
            self.option_add("*TCombobox*Listbox.selectForeground", GOLD_D1)
        except Exception:
            pass

    # ---------------- 顶栏
    def _build_top(self):
        self.topbar = TopBar(self, self)
        self.topbar.pack(side="top", fill="x")
        self.topbar.config(height=self.s(60))
        self.topbar.redraw()
        self.topbar.bind("<Button-1>", self._on_top_click)

    def _on_top_click(self, event):
        w = self.topbar.winfo_width()
        rx = w - 62
        if rx - 6 <= event.x <= rx + 40 and 10 <= event.y <= 50:
            self.refresh_groups()
            self.refresh_items()
            self.set_status("已刷新", "ok")

    # ---------------- 中部三栏
    def _build_center(self):
        self.area = tk.Frame(self, bg=PAGE, bd=0, highlightthickness=0)
        self.area.pack(side="top", fill="both", expand=True,
                       padx=self.s(16), pady=(self.s(10), self.s(10)))
        gap = self.s(14)
        self.area_gap = gap

        # 三栏各自独立滚动，任一栏内容超高都不会挤压或裁切其它栏
        self.leftcol = ScrollPanel(self.area, width=self.s(320), fill=True)
        self.leftcol.pack(side="left", fill="y")
        self.rightcol = ScrollPanel(self.area, width=self.s(300), fill=True)
        self.rightcol.pack(side="right", fill="y")
        self.midcol = ScrollPanel(self.area, fill=True)
        self.midcol.pack(side="left", fill="both", expand=True,
                         padx=(gap, gap))

        self._build_left()
        self._build_middle()
        self._build_right()
        self._apply_columns()
        # v3.3：字体分层后行高会变化，补几次延迟布局校正，防止末行被压扁
        for _ms in (60, 140, 280, 480):
            try:
                self.after(_ms, self._relayout_cards)
            except Exception:
                pass

    def _relayout_cards(self):
        """把所有卡片的内容窗高与卡片高度重新拉齐（字体重排后必需）。"""
        stack = [self]
        guard = 0
        while stack and guard < 4000:
            cur = stack.pop()
            guard += 1
            if isinstance(cur, Card):
                try:
                    cur._resync()
                except Exception:
                    pass
            try:
                stack.extend(cur.winfo_children())
            except Exception:
                pass

    def _route_wheel(self, event):
        """滚轮按指针位置分派给对应栏，避免滚错栏或整窗跳动。"""
        try:
            w = self.winfo_containing(event.x_root, event.y_root)
        except Exception:
            return
        while w is not None:
            if isinstance(w, ScrollPanel):
                if w.scroll_wheel(getattr(event, "delta", 0) or -120):
                    return "break"
                return
            w = getattr(w, "master", None)

    # ---- 左栏
    def _build_left(self):
        gap = self.s(12)

        card_g = Card(self.leftcol.inner, parent_bg=PAGE)
        card_g.pack(fill="both", expand=True)
        body = card_g.body
        self.ov_group = Overline(body, "scanner", "启动分组", hint="GROUP LIST",
                                 parent_bg=CARD)
        self.ov_group.pack(fill="x")

        self.lst_groups = ListView(
            body,
            columns=[{"key": "name", "title": "分组名称"},
                     {"key": "count", "title": "项", "w": self.s(46),
                      "kind": "mono", "align": "e"}],
            row_height=max(self.s(23), self._px_body + self.s(9)),
            empty_text="暂无分组\n点击下方「新建分组」开始",
            on_open=lambda i: self.on_group_select(self.lst_groups, i),
            on_menu=self._on_group_menu, app=self)
        self.lst_groups.config(height=self.s(150))
        self.lst_groups.pack(fill="both", expand=True, pady=(self.s(3), self.s(4)))

        row = tk.Frame(body, bg=CARD)
        row.pack(fill="x")
        Btn(row, "新建分组", self.new_group, kind="primary", padx=14).pack(
            side="left")
        Btn(row, "重命名", self.rename_group, padx=12).pack(side="left",
                                                            padx=(self.s(6), 0))
        Btn(row, "删除分组", self.delete_group, kind="danger", padx=12).pack(
            side="right")

        card_a = Card(self.leftcol.inner, parent_bg=PAGE)
        card_a.pack(fill="x", pady=(gap, 0))
        ab = card_a.body
        Overline(ab, "add", "添加启动项", hint="SELECT TYPE",
                 parent_bg=CARD).pack(fill="x")
        # v3.6.1：行高 = 最小命中区 + 上下各 1px 内边距，按钮实体始终 >= 32px
        grid = CellGrid(ab, 2, 2, parent_bg=CARD, min_h=MIN_HIT + self.s(2))
        grid.pack(fill="x", pady=(self.s(2), self.s(5)))
        specs = [("程序", self.add_files), ("文件", self.add_files),
                 ("文件夹", self.add_folder), ("网址", self.add_url)]
        for cell, (label, cmd) in zip(grid.cells, specs):
            b = Btn(cell, label, cmd, kind="ghost", font="FBody", radius=6,
                    height=MIN_HIT, width=self.s(96), parent_bg=CARD)
            b.pack(fill="both", expand=True, padx=self.s(1),
                   pady=self.s(1))
        # v3.6.1：两条提示放进独立栅格框，行高按「行数 × 行距」显式预留。
        # pack 流式布局在窄档折行后会把末行压成半行（曾出现两行文字互相压盖）。
        hint_box = tk.Frame(ab, bg=CARD)
        hint_box.pack(fill="x")
        hint_box.grid_columnconfigure(0, weight=1)
        self._hint_box = hint_box
        self._add_card = card_a
        self._in_hint_sync = False
        self.lbl_add_hint = tk.Label(hint_box, text="选中分组后添加，支持多选文件",
                                     bg=CARD, fg=INK3, font="FBodySm",
                                     anchor="w", justify="left")
        self.lbl_add_hint.grid(row=0, column=0, sticky="we")
        # v3.6：提示可直接从资源管理器拖入（拖拽为主要交互之一）
        self.lbl_drop_hint = tk.Label(hint_box, text="或直接拖入程序、文件、文件夹",
                                      bg=CARD, fg=GOLD_D1, font="FBodySm",
                                      anchor="w", justify="left")
        self.lbl_drop_hint.grid(row=1, column=0, sticky="we",
                                pady=(self.s(1), 0))
        ab.bind("<Configure>", self._sync_drop_hint_wrap, add="+")
        self.after(0, self._sync_drop_hint_wrap)

    def _hint_line_count(self, text, maxw):
        """v3.6.1：按 FBodySm 实测宽度估算折行行数，让预留高度等于实际行数。"""
        try:
            f = tkfont.Font(font="FBodySm")
            maxw = max(1, int(maxw))
            lines = 0
            for seg in str(text).split("\n"):
                need = f.measure(seg)
                lines += max(1, int((need + maxw - 1) // maxw))
            return max(1, lines)
        except Exception:
            return 1

    def _sync_drop_hint_wrap(self, event=None):
        """窄栏（1024x700 紧凑档）自动折行 + 显式预留行高：提示不溢出、不互相压盖。"""
        box = getattr(self, "_hint_box", None)
        lbl = getattr(self, "lbl_drop_hint", None)
        if box is None or lbl is None or getattr(self, "_in_hint_sync", False):
            return
        self._in_hint_sync = True
        try:
            # 事件宽度优先：Configure 触发瞬间 box 自身尺寸尚未传播，读 winfo_width 会滞后一档
            w = getattr(event, "width", 0) if event is not None else 0
            if not w or w <= 1:
                w = box.winfo_width()
            if w <= 1:
                w = box.winfo_reqwidth()
            if w <= 1:
                return
            wrap = max(self.s(96), w - self.s(4))
            f = tkfont.Font(font="FBodySm")
            ls = max(1, f.metrics("linespace"))
            for row, lb in ((0, getattr(self, "lbl_add_hint", None)), (1, lbl)):
                if lb is None:
                    continue
                lines = self._hint_line_count(lb.cget("text"), wrap)
                lb.configure(wraplength=wrap, height=lines)
                # 行高显式预留：不受 pack 压缩影响，杜绝半行压盖
                box.grid_rowconfigure(row, minsize=ls * lines + self.s(2))
            card = getattr(self, "_add_card", None)
            if card is not None:
                card._resync()
        except Exception:
            pass
        finally:
            self._in_hint_sync = False

    # ---- 中栏
    def _build_middle(self):
        gap = self.s(8)

        head = Card(self.midcol.inner, parent_bg=PAGE, pad_t=12, pad_b=12)
        head.pack(fill="x")
        hb = head.body
        left = tk.Frame(hb, bg=CARD)
        left.pack(side="left", fill="x", expand=True)
        TrackText(left, text="CURRENT GROUP", bg=CARD, fg=INK3,
                  font="FMonoOv", track=TRACK_OVER,
                  anchor="w").pack(fill="x")
        self.lbl_group_name = tk.Label(left, text="未选择分组", bg=CARD, fg=INK,
                                       font="FTitleLg", anchor="w")
        self.lbl_group_name.pack(fill="x")
        self.lbl_group_sub = tk.Label(left, text="新建或选择一个分组开始管理启动项",
                                      bg=CARD, fg=INK3, font="FBodySm", anchor="w")
        self.lbl_group_sub.pack(fill="x", pady=(2, 0))
        right = tk.Frame(hb, bg=CARD)
        right.pack(side="right")
        TrackText(right, text="ITEMS", bg=CARD, fg=INK3, font="FMonoOv",
                  track=TRACK_OVER, anchor="e").pack(anchor="e")
        self.lbl_big_count = tk.Label(right, text="0", bg=CARD, fg=GOLD_D1,
                                      font="FMonoBig", anchor="e")
        self.lbl_big_count.pack(anchor="e")

        items = Card(self.midcol.inner, parent_bg=PAGE)
        items.pack(fill="both", expand=True, pady=(gap, 0))
        ib = items.body
        self.ov_items = Overline(ib, "signals", "启动项", hint="0 项",
                                 parent_bg=CARD)
        self.ov_items.pack(fill="x")
        self.lst_items = ListView(
            ib,
            columns=[{"key": "status", "title": "", "w": self.s(24),
                      "kind": "dot"},
                     {"key": "name", "title": "名称", "serif": True},
                     {"key": "type", "title": "类型", "w": self.s(62),
                      "kind": "badge"},
                     {"key": "path", "title": "路径", "w": self.s(230),
                      "kind": "mono"}],
            row_height=max(self.s(24), self._px_body + self.s(10)),
            empty_text="当前分组还没有启动项\n使用左栏「添加启动项」，也可把文件拖到这里",
            on_open=lambda i: self._open_index(i),
            on_menu=self._on_item_menu,
            on_select=lambda idx: None, app=self)
        self.lst_items.config(height=self.s(160))
        self.lst_items.pack(fill="both", expand=True, pady=(self.s(3), self.s(4)))

        bar = tk.Frame(ib, bg=CARD)
        bar.pack(fill="x")
        Btn(bar, "打开", self.open_selected, kind="primary", padx=14).pack(
            side="left")
        Btn(bar, "编辑", self.edit_item, padx=12).pack(side="left",
                                                       padx=(self.s(6), 0))
        Btn(bar, "删除", self.delete_items, kind="danger", padx=12).pack(
            side="left", padx=(self.s(6), 0))
        Btn(bar, "↓ 下移", lambda: self.move_item(1), padx=10).pack(side="right")
        Btn(bar, "↑ 上移", lambda: self.move_item(-1), padx=10).pack(
            side="right", padx=(0, self.s(6)))

        metrics = Card(self.midcol.inner, parent_bg=PAGE, pad_t=10, pad_b=10)
        metrics.pack(fill="x", pady=(gap, 0))
        self._metric_box = metrics.body
        self.metrics = {}
        self._metric_cols = 0
        self._build_metrics(6)

    def _build_metrics(self, cols):
        """概览格：宽窗口 6 列一行，窄窗口 3 列两行（避免每格过窄把文字裁掉）。"""
        mb = getattr(self, "_metric_box", None)
        if mb is None:
            return
        self._metric_cols = cols
        prev = dict(getattr(self, "metrics", {}) or {})
        for ch in list(mb.winfo_children()):
            ch.destroy()
        TrackText(mb, text="OVERVIEW · 概览", bg=CARD, fg=INK3,
                  font="FMonoOv", track=TRACK_OVER,
                  anchor="w").pack(fill="x", pady=(0, self.s(5)))
        titles = ["GROUPS", "ITEMS", "ONLINE", "MISSING", "DELAY", "CONFIG"]
        rows = (len(titles) + cols - 1) // cols
        grid = CellGrid(mb, cols, rows, parent_bg=CARD)
        grid.pack(fill="x")
        self.metrics = {}
        for cell, t in zip(grid.cells, titles):
            m = MetricCell(cell, t, parent_bg=CARD)
            m.pack(fill="both", expand=True)
            old = prev.get(t)
            if old is not None:
                m.set(*getattr(old, "_state", ("—", "", None)))
            self.metrics[t] = m

    # ---- 右栏
    def _build_right(self):
        gap = self.s(12)

        card_run = Card(self.rightcol.inner, parent_bg=PAGE)
        card_run.pack(fill="x")
        rb = card_run.body
        self.ov_run = Overline(rb, "discipline", "一键启动", hint="READY",
                               parent_bg=CARD)
        self.ov_run.pack(fill="x")
        self.btn_launch = Btn(rb, "一键启动当前分组", self.launch_group,
                              kind="primary", font="FBody", height=self.s(40),
                              radius=8, parent_bg=CARD)
        self.btn_launch.pack(fill="x", pady=(self.s(3), self.s(7)))
        self.meter = Meter(rb, height=self.s(6), parent_bg=CARD)
        self.meter.pack(fill="x")
        self.lbl_run_state = tk.Label(rb, text="按顺序依次打开本组全部项目",
                                      bg=CARD, fg=INK3, font="FBodySm",
                                      anchor="w")
        self.lbl_run_state.pack(fill="x", pady=(self.s(6), 0))

        card_set = Card(self.rightcol.inner, parent_bg=PAGE)
        card_set.pack(fill="x", pady=(gap, 0))
        sb = card_set.body
        Overline(sb, "settings", "启动设置", hint="LOCAL",
                 parent_bg=CARD).pack(fill="x")
        row1 = tk.Frame(sb, bg=CARD)
        row1.pack(fill="x", pady=(self.s(2), 0))
        tk.Label(row1, text="间隔(ms)", bg=CARD, fg=INK2, font="FBodySm",
                 anchor="w").pack(side="left")
        self.var_delay = tk.StringVar(value=str(self.cfg["settings"]["delay_ms"]))
        self.spin_delay = ttk.Spinbox(row1, from_=0, to=10000, increment=100,
                                      textvariable=self.var_delay, width=6,
                                      font="FMono", style="Paper.TSpinbox",
                                      command=self._save_settings)
        self.spin_delay.pack(side="right")
        self.spin_delay.bind("<FocusOut>", lambda e: self._save_settings())
        self.spin_delay.bind("<Return>", lambda e: self._save_settings())

        self.var_min = tk.BooleanVar(
            value=bool(self.cfg["settings"]["minimize_on_launch"]))
        chk = ttk.Checkbutton(sb, text="启动后最小化本窗口",
                              variable=self.var_min, style="Paper.TCheckbutton",
                              command=self._toggle_minimize)
        chk.pack(anchor="w", pady=(self.s(5), 0))

        card_cfg = Card(self.rightcol.inner, parent_bg=PAGE)
        card_cfg.pack(fill="x", pady=(gap, 0))
        cb = card_cfg.body
        Overline(cb, "market", "配置与帮助", hint="%APPDATA%",
                 parent_bg=CARD).pack(fill="x")
        g2 = CellGrid(cb, 2, 2, parent_bg=CARD, min_h=MIN_HIT)
        g2.pack(fill="x", pady=(self.s(2), 0))
        for cell, (label, cmd) in zip(g2.cells,
                                      [("导出配置", self.export_config),
                                       ("导入配置", self.import_config),
                                       ("配置目录", self.open_config_dir),
                                       ("使用说明", self.show_help)]):
            b = Btn(cell, label, cmd, kind="ghost", font="FBodySm", radius=6,
                    height=MIN_HIT, width=self.s(92), parent_bg=CARD)
            b.pack(fill="both", expand=True, padx=self.s(1), pady=self.s(1))

        card_tip = Card(self.rightcol.inner, parent_bg=PAGE)
        card_tip.pack(fill="x", pady=(gap, 0))
        tb = card_tip.body
        Overline(tb, "notes", "使用规则", hint="TIP", parent_bg=CARD).pack(fill="x")
        rules = tk.Frame(tb, bg=CARD)
        rules.pack(fill="x", pady=(self.s(2), 0))
        tips = ["首次运行不预置分组，先新建分组",
                "双击启动项可直接打开",
                "右键可编辑、定位或删除",
                "路径失效会以红色标出",
                "配置改完即时保存"]
        for i, t in enumerate(tips, 1):
            RuleRow(rules, i, t, parent_bg=CARD).pack(fill="x")

        tk.Frame(tb, bg=HAIR_CARD, height=1).pack(fill="x",
                                                 pady=(self.s(6), self.s(6)))
        TrackText(tb, text="SHORTCUTS", bg=CARD, fg=INK3, font="FMonoOv",
                  track=TRACK_OVER, anchor="w").pack(fill="x",
                                                     pady=(0, self.s(4)))
        keys = [("F5", "刷新分组与启动项"),
                ("Ctrl + N", "新建分组"),
                ("Delete", "删除选中启动项"),
                ("F1", "打开使用说明")]
        for k, desc in keys:
            r = tk.Frame(tb, bg=CARD)
            r.pack(fill="x")
            tk.Label(r, text=k, bg=CARD, fg=GOLD_D1, font="FMonoSm",
                     anchor="w", width=9).pack(side="left")
            tk.Label(r, text=desc, bg=CARD, fg=INK2, font="FBodySm",
                     anchor="w").pack(side="left", fill="x", expand=True)

    # ---------------- 底栏
    def _build_bottom(self):
        self.bottombar = BottomBar(self, self)
        self.bottombar.pack(side="bottom", fill="x")
        self.bottombar.config(height=self.s(34))
        self.bottombar.set_message("就绪", "ok")

    def _bind_keys(self):
        self.bind("<F5>", lambda e: (self.refresh_groups(), self.refresh_items(),
                                     self.set_status("已刷新", "ok")))
        self.bind("<Control-n>", lambda e: self.new_group())
        self.bind("<Control-o>", lambda e: self.add_files())
        self.bind("<Delete>", lambda e: self.delete_items())
        self.bind("<F1>", lambda e: self.show_help())
        # 全局滚轮路由：指针在哪栏就滚哪栏
        self.bind_all("<MouseWheel>", self._route_wheel, add="+")

    # ---------------- 分组数据
    def group_names(self):
        return [g["name"] for g in self.cfg["groups"]]

    def current_group(self):
        name = self.cfg.get("current_group") or ""
        for g in self.cfg["groups"]:
            if g["name"] == name:
                return g
        return None

    def set_current_group(self, name):
        self.cfg["current_group"] = name or ""
        self.save()
        self.refresh_groups()
        self.refresh_items()

    def refresh_groups(self):
        rows = [{"name": g["name"], "count": len(g.get("items") or [])}
                for g in self.cfg["groups"]]
        self.lst_groups.set_rows(rows, keep_selection=True)
        cur = self.cfg.get("current_group") or ""
        for i, r in enumerate(rows):
            if r["name"] == cur:
                self.lst_groups.sel = {i}
                break
        self.lst_groups.redraw()
        self.ov_group.set_hint("%d 组" % len(rows))
        self._refresh_head()

    def on_group_select(self, lst, index):
        rows = self.cfg["groups"]
        if 0 <= index < len(rows):
            self.cfg["current_group"] = rows[index]["name"]
            self.save()
            self.refresh_groups()
            self.refresh_items()
            self.set_status("已选择分组：%s" % rows[index]["name"], "info")

    def new_group(self):
        name = ask_text(self, "新建分组", "请输入分组名称", "")
        if not name:
            return
        exists = self.group_names()
        base, idx = name, 2
        while name in exists:
            name = "%s(%d)" % (base, idx)
            idx += 1
        self.cfg["groups"].append({"name": name, "items": []})
        self.cfg["current_group"] = name
        self.save()
        self.refresh_groups()
        self.refresh_items()
        self.set_status("已新建分组：%s" % name, "ok")

    def rename_group(self):
        g = self.current_group()
        if not g:
            self.set_status("请先选择分组", "warn")
            return
        old = g["name"]
        name = ask_text(self, "重命名分组", "请输入新的分组名称", old)
        if not name or name == old:
            return
        others = [n for n in self.group_names() if n != old]
        base, idx = name, 2
        while name in others:
            name = "%s(%d)" % (base, idx)
            idx += 1
        g["name"] = name
        if self.cfg.get("current_group") == old:
            self.cfg["current_group"] = name
        self.save()
        self.refresh_groups()
        self.refresh_items()
        self.set_status("分组已重命名为：%s" % name, "ok")

    def delete_group(self):
        g = self.current_group()
        if not g:
            self.set_status("请先选择分组", "warn")
            return
        if not messagebox.askyesno("删除分组",
                                  "确定删除分组「%s」及其 %d 个启动项吗？"
                                  % (g["name"], len(g.get("items") or [])),
                                  parent=self):
            return
        name = g["name"]
        self.cfg["groups"] = [x for x in self.cfg["groups"] if x["name"] != name]
        names = self.group_names()
        self.cfg["current_group"] = names[0] if names else ""
        self.save()
        self.refresh_groups()
        self.refresh_items()
        self.set_status("已删除分组：%s" % name, "ok")

    # ---------------- 启动项数据
    def refresh_items(self):
        g = self.current_group()
        rows = []
        if g:
            for it in g.get("items") or []:
                p = it.get("path") or ""
                bad = (not is_url(p)) and (not os.path.exists(p))
                rows.append({
                    "name": it.get("name") or p,
                    "type": TYPE_LABELS.get(it.get("type"), "文件"),
                    "path": p,
                    "status": "bad" if bad else "ok",
                })
        self.lst_items.set_rows(rows, keep_selection=True)
        self.ov_items.set_hint("%d 项" % len(rows))
        self._update_counter()
        self._refresh_head()

    def _refresh_head(self):
        g = self.current_group()
        if g:
            self.lbl_group_name.config(text=g["name"], fg=INK)
            n = len(g.get("items") or [])
            bad = sum(1 for it in (g.get("items") or [])
                      if not is_url(it.get("path") or "")
                      and not os.path.exists(it.get("path") or ""))
            sub = "%d 个启动项" % n
            if bad:
                sub += " · %d 项路径失效" % bad
            self.lbl_group_sub.config(text=sub)
            self.lbl_big_count.config(text=str(n))
        else:
            self.lbl_group_name.config(text="未选择分组", fg=INK3)
            self.lbl_group_sub.config(text="新建或选择一个分组开始管理启动项")
            self.lbl_big_count.config(text="0")

    def item_total(self):
        return sum(len(g.get("items") or []) for g in self.cfg["groups"])

    def missing_count(self):
        n = 0
        for g in self.cfg["groups"]:
            for it in g.get("items") or []:
                p = it.get("path") or ""
                if not is_url(p) and not os.path.exists(p):
                    n += 1
        return n

    def _update_counter(self):
        groups = len(self.cfg["groups"])
        total = self.item_total()
        missing = self.missing_count()
        online = total - missing
        cur = self.cfg.get("current_group") or "—"
        if "GROUPS" in getattr(self, "metrics", {}):
            self.metrics["GROUPS"].set(str(groups), "个分组", INK)
            self.metrics["ITEMS"].set(str(total), "个启动项", INK)
            self.metrics["ONLINE"].set(str(online), "路径有效",
                                       GREEN if online else INK3)
            self.metrics["MISSING"].set(str(missing), "需修复",
                                        RED if missing else INK3)
            self.metrics["DELAY"].set("%dms" % int(self.cfg["settings"]["delay_ms"]),
                                      "启动间隔", GOLD_D1)
            self.metrics["CONFIG"].set("已配置" if cur != "—" else "空",
                                       "当前分组"[:2], INK2)
        try:
            self.topbar.redraw()
        except Exception:
            pass

    # ---------------- 添加
    def _ensure_group(self):
        g = self.current_group()
        if g:
            return g
        if not self.cfg["groups"]:
            self.set_status("请先新建一个分组", "warn")
            self.new_group()
            return self.current_group()
        self.set_current_group(self.cfg["groups"][0]["name"])
        return self.current_group()

    def _add_items(self, paths, via="button"):
        """把路径批量加入当前分组，返回实际新增数量。via="drop" 表示来自拖拽。"""
        g = self._ensure_group()
        if not g:
            return 0
        exist = {(it.get("path") or "").lower() for it in g.get("items") or []}
        added = 0
        for p in paths:
            p = (p or "").strip()
            if not p:
                continue
            if p.lower() in exist:
                continue
            name = os.path.basename(p.rstrip("\\/")) or p
            g["items"].append({"name": name, "path": p, "type": guess_type(p)})
            exist.add(p.lower())
            added += 1
        self.save()
        self.refresh_groups()
        self.refresh_items()
        verb = "拖入" if via == "drop" else "添加"
        if added:
            self.set_status("已%s %d 个项目到「%s」" % (verb, added, g["name"]), "ok")
        else:
            self.set_status("没有新增项目（可能已存在）", "warn")
        if via == "drop" and added:
            self._reveal_new_items(added)
        return added

    def _reveal_new_items(self, added):
        """拖入后把新条目滚动可见并高亮，让用户立刻看到结果。"""
        try:
            lst = self.lst_items
            total = len(lst.rows)
            if not total:
                return
            vis = lst._visible_count()
            lst.offset = max(0, total - max(1, min(vis, total)))
            lst.sel = set(range(max(0, total - added), total))
            lst._clamp()
            lst.redraw()
        except Exception:
            pass

    # ---------------- 拖拽添加（资源管理器 → 启动项）
    def _init_drop(self):
        """安装原生拖放接收器；失败只记录，不影响其它功能。"""
        try:
            self.dragdrop = DropReceiver(self, self._on_files_dropped)
        except Exception as exc:
            self.dragdrop = None
            self._drop_error = "%s: %s" % (type(exc).__name__, exc)

    def drop_ready(self):
        return bool(self.dragdrop and getattr(self.dragdrop, "enabled", False))

    def _on_files_dropped(self, paths):
        """拖入回调：全部加入当前选中分组（程序 / 文件 / 文件夹一视同仁）。"""
        items = []
        seen = set()
        for raw in paths or []:
            p = (raw or "").strip().strip('"')
            if not p:
                continue
            key = p.lower()
            if key in seen:
                continue
            seen.add(key)
            items.append(p)
        if not items:
            return 0
        try:
            if self.state() == "iconic":
                self.deiconify()
            self.lift()
            self.focus_force()
        except Exception:
            pass
        g = self._ensure_group()
        if not g:
            self.set_status("拖入失败：请先新建一个分组", "warn")
            self._flash_drop_feedback("没有可用分组\n请先在左栏新建分组", ok=False)
            return 0
        name = g.get("name") or ""
        added = self._add_items(items, via="drop")
        if added:
            self._flash_drop_feedback("已拖入 %d 项\n→ 「%s」" % (added, name), ok=True)
        else:
            self._flash_drop_feedback("%d 项已在「%s」中" % (len(items), name),
                                      ok=False)
        return added

    def _flash_drop_feedback(self, text, ok=True):
        """拖入后的可见反馈：在启动项列表上浮一层描边提示，1.4 秒后自动收起。"""
        try:
            self._close_drop_feedback()
            lst = self.lst_items
            host = lst.master
            w = max(80, lst.winfo_width())
            h = max(40, lst.winfo_height())
            fr = tk.Frame(host, bg=CARD, bd=0, highlightthickness=2,
                          highlightbackground=(GOLD if ok else RED))
            fr.place(x=lst.winfo_x(), y=lst.winfo_y(), width=w, height=h)
            tk.Label(fr, text=text, bg=CARD, fg=(GOLD_D1 if ok else RED),
                     font="FTitle", justify="center").place(
                relx=0.5, rely=0.5, anchor="center")
            fr.lift()
            self._drop_overlay = fr
            self._drop_job = self.after(1400, self._close_drop_feedback)
        except Exception:
            pass

    def _close_drop_feedback(self):
        if self._drop_job is not None:
            try:
                self.after_cancel(self._drop_job)
            except Exception:
                pass
            self._drop_job = None
        fr = self._drop_overlay
        self._drop_overlay = None
        if fr is not None:
            try:
                fr.destroy()
            except Exception:
                pass

    def add_files(self):
        paths = filedialog.askopenfilenames(title="选择程序或文件")
        if paths:
            self._add_items(list(paths))

    def add_folder(self):
        p = filedialog.askdirectory(title="选择文件夹")
        if p:
            self._add_items([p])

    def add_url(self):
        url = ask_text(self, "添加网址", "请输入网址，例如 https://www.example.com",
                       "https://")
        if not url:
            return
        g = self._ensure_group()
        if not g:
            return
        u = url.strip()
        if not u.lower().startswith(URL_PREFIXES):
            u = "https://" + u
        name = u.replace("https://", "").replace("http://", "").rstrip("/")
        g["items"].append({"name": name, "path": u, "type": "url"})
        self.save()
        self.refresh_groups()
        self.refresh_items()
        self.set_status("已添加网址：%s" % name, "ok")

    # ---------------- 选择与操作
    def _item_indices(self):
        return self.lst_items.selected_indices()

    def _open_index(self, i):
        g = self.current_group()
        if not g:
            return
        items = g.get("items") or []
        if 0 <= i < len(items):
            ok, msg = open_item(items[i])
            self.set_status(msg, "ok" if ok else "warn")

    def open_selected(self):
        idx = self._item_indices()
        if not idx:
            self.set_status("请先选择要打开的启动项", "warn")
            return
        self._open_index(idx[0])

    def reveal_selected(self):
        idx = self._item_indices()
        g = self.current_group()
        if not idx or not g:
            return
        items = g.get("items") or []
        i = idx[0]
        if 0 <= i < len(items):
            if is_url(items[i].get("path") or ""):
                self.set_status("网址无法在资源管理器中定位", "warn")
                return
            ok = reveal_item(items[i])
            self.set_status("已定位文件" if ok else "定位失败",
                            "ok" if ok else "warn")

    def edit_item(self):
        g = self.current_group()
        idx = self._item_indices()
        if not g or not idx:
            self.set_status("请先选择要编辑的启动项", "warn")
            return
        i = idx[0]
        items = g.get("items") or []
        if not (0 <= i < len(items)):
            return
        dlg = ItemDialog(self, items[i])
        if dlg.result:
            items[i] = dlg.result
            self.save()
            self.refresh_groups()
            self.refresh_items()
            self.set_status("已保存修改：%s" % dlg.result["name"], "ok")

    def delete_items(self):
        g = self.current_group()
        idx = self._item_indices()
        if not g or not idx:
            self.set_status("请先选择要删除的启动项", "warn")
            return
        items = g.get("items") or []
        names = [items[i].get("name", "") for i in idx if 0 <= i < len(items)]
        if not messagebox.askyesno("删除启动项",
                                   "确定删除以下 %d 个项目吗？\n\n%s"
                                   % (len(names), "\n".join(names)),
                                   parent=self):
            return
        g["items"] = [it for k, it in enumerate(items) if k not in idx]
        self.save()
        self.refresh_groups()
        self.refresh_items()
        self.set_status("已删除 %d 个启动项" % len(names), "ok")

    def move_item(self, delta):
        g = self.current_group()
        idx = self._item_indices()
        if not g or not idx:
            self.set_status("请先选择要排序的启动项", "warn")
            return
        items = g.get("items") or []
        i = idx[0]
        j = i + delta
        if not (0 <= i < len(items)) or not (0 <= j < len(items)):
            return
        items[i], items[j] = items[j], items[i]
        self.save()
        self.refresh_items()
        self.lst_items.sel = {j}
        self.lst_items.anchor = j
        self.lst_items.redraw()
        self.set_status("已调整顺序", "ok")

    # ---------------- 右键菜单
    def _menu_style(self, menu):
        try:
            menu.configure(bg=CARD, fg=INK, activebackground=GOLD_T11,
                           activeforeground=GOLD_D1, bd=1, relief="solid",
                           font="FBodySm")
        except Exception:
            pass

    def _on_group_menu(self, event, index):
        menu = tk.Menu(self, tearoff=0)
        self._menu_style(menu)
        menu.add_command(label="设为当前分组",
                         command=lambda: self.on_group_select(self.lst_groups,
                                                              index))
        menu.add_command(label="重命名分组", command=self.rename_group)
        menu.add_separator()
        menu.add_command(label="删除分组", command=self.delete_group)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _on_item_menu(self, event, index):
        menu = tk.Menu(self, tearoff=0)
        self._menu_style(menu)
        menu.add_command(label="打开", command=lambda: self._open_index(index))
        menu.add_command(label="在资源管理器中定位", command=self.reveal_selected)
        menu.add_separator()
        menu.add_command(label="编辑", command=self.edit_item)
        menu.add_command(label="上移", command=lambda: self.move_item(-1))
        menu.add_command(label="下移", command=lambda: self.move_item(1))
        menu.add_separator()
        menu.add_command(label="删除", command=self.delete_items)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def on_item_double_click(self, index):
        self._open_index(index)

    # ---------------- 一键启动
    def launch_group(self):
        g = self.current_group()
        if not g:
            self.set_status("请先选择分组", "warn")
            return
        items = [it for it in (g.get("items") or [])]
        if not items:
            self.set_status("当前分组没有启动项", "warn")
            return
        if self.var_min.get():
            try:
                self.iconify()
            except Exception:
                pass
        self._launch_queue = items
        self._launch_index = 0
        self._launch_group = g["name"]
        try:
            self.btn_launch.set_state("disabled")
            self.btn_launch.set_text("正在启动…")
        except Exception:
            pass
        self.meter.set(0.0)
        self.set_status("开始启动「%s」共 %d 项" % (g["name"], len(items)), "info")
        self._launch_step()

    def _launch_step(self):
        total = max(1, len(self._launch_queue))
        if self._launch_index >= len(self._launch_queue):
            self._launch_finish()
            return
        it = self._launch_queue[self._launch_index]
        ok, msg = open_item(it)
        self._launch_index += 1
        self.meter.set(self._launch_index / float(total))
        self.lbl_run_state.config(
            text="%d/%d · %s · %s" % (self._launch_index, total,
                                      it.get("name", ""), msg),
            fg=mix(INK3, INK, 0.25))
        self.set_status("%s：%s" % (it.get("name", ""), msg),
                        "ok" if ok else "warn")
        if self._launch_index >= len(self._launch_queue):
            self._launch_finish()
            return
        delay = int(self.cfg["settings"].get("delay_ms", 400))
        self.after(max(0, delay), self._launch_step)

    def _launch_finish(self):
        try:
            self.btn_launch.set_state("normal")
            self.btn_launch.set_text("一键启动当前分组")
        except Exception:
            pass
        self.lbl_run_state.config(text="按顺序依次打开本组全部项目", fg=INK3)
        self.meter.set(1.0)
        self.set_status("「%s」启动完成" % self._launch_group, "ok")

    # ---------------- 设置与配置
    def _save_settings(self):
        try:
            v = int(float(self.var_delay.get()))
        except Exception:
            v = 400
        v = max(0, min(10000, v))
        self.var_delay.set(str(v))
        self.cfg["settings"]["delay_ms"] = v
        self.save()
        self._update_counter()

    def _toggle_minimize(self):
        self.cfg["settings"]["minimize_on_launch"] = bool(self.var_min.get())
        self.save()

    def open_config_dir(self):
        try:
            os.startfile(config_dir())
            self.set_status("已打开配置目录", "ok")
        except Exception as e:
            self.set_status("打开配置目录失败：%s" % e, "warn")

    def export_config(self):
        p = filedialog.asksaveasfilename(
            title="导出配置", defaultextension=".json",
            initialfile="quick_launcher_config.json",
            filetypes=[("JSON", "*.json"), ("全部", "*.*")])
        if not p:
            return
        try:
            save_config(self.cfg, p)
            self.set_status("配置已导出到：%s" % p, "ok")
        except Exception as e:
            self.set_status("导出失败：%s" % e, "warn")

    def import_config(self):
        p = filedialog.askopenfilename(title="导入配置",
                                       filetypes=[("JSON", "*.json"),
                                                  ("全部", "*.*")])
        if not p:
            return
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            cfg = normalize_config(data)
        except Exception as e:
            self.set_status("导入失败：%s" % e, "warn")
            messagebox.showerror("导入失败", str(e), parent=self)
            return
        if not messagebox.askyesno("导入配置",
                                   "导入后将覆盖当前 %d 个分组，是否继续？"
                                   % len(self.cfg["groups"]), parent=self):
            return
        self.cfg = cfg
        self.save()
        self.var_delay.set(str(self.cfg["settings"]["delay_ms"]))
        self.var_min.set(bool(self.cfg["settings"]["minimize_on_launch"]))
        self.refresh_groups()
        self.refresh_items()
        self.set_status("配置已导入：%d 个分组" % len(self.cfg["groups"]), "ok")

    def show_help(self):
        show_help(self)

    def set_status(self, text, level="ok"):
        self.bottombar.set_message(text, level)

    def save(self):
        try:
            save_config(self.cfg)
        except Exception as e:
            self.set_status("保存配置失败：%s" % e, "warn")

    # ---------------- 时钟
    def _start_clock(self):
        def tick():
            try:
                self.topbar.tick()
            except Exception:
                pass
            self._clock_job = self.after(1000, tick)
        self._clock_job = self.after(1000, tick)


# ------------------------------------------------ 入口
def enable_dpi_awareness():
    if os.name != "nt":
        return
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def main():
    enable_dpi_awareness()
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
