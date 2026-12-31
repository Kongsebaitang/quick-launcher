# -*- coding: utf-8 -*-
"""把 icon.ico 写入已编译 exe 的 Win32 资源（RT_ICON + RT_GROUP_ICON）。

用法: python embed_icon.py <exe> <ico>
之后每次 cargo build --release 完执行一次即可让 exe/任务栏/资源管理器显示该图标。
"""
import ctypes
import ctypes.wintypes as wt
import struct
import sys

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.BeginUpdateResourceW.argtypes = [wt.LPCWSTR, wt.BOOL]
k32.BeginUpdateResourceW.restype = wt.HANDLE
k32.UpdateResourceW.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, wt.WORD, ctypes.c_void_p, wt.DWORD]
k32.UpdateResourceW.restype = wt.BOOL
k32.EndUpdateResourceW.argtypes = [wt.HANDLE, wt.BOOL]
k32.EndUpdateResourceW.restype = wt.BOOL

RT_ICON, RT_GROUP_ICON, LANG = 3, 14, 0x0409


def build(ico_path):
    d = open(ico_path, "rb").read()
    _, _, n = struct.unpack_from("<HHH", d, 0)
    icons, group = [], bytearray(struct.pack("<HHH", 0, 1, n))
    for i in range(n):
        w, h, c, r, planes, bpp, size, off = struct.unpack_from("<BBBBHHII", d, 6 + 16 * i)
        icons.append((i + 1, d[off:off + size]))
        group += struct.pack("<BBBBHHIH", w, h, c, r, planes, bpp, size, i + 1)
    return icons, bytes(group)


def main():
    exe, ico = sys.argv[1], sys.argv[2]
    icons, group = build(ico)
    h = k32.BeginUpdateResourceW(exe, False)
    if not h:
        raise SystemExit("BeginUpdateResource 失败: %d" % ctypes.get_last_error())
    for rid, data in icons:
        if not k32.UpdateResourceW(h, ctypes.c_void_p(RT_ICON), ctypes.c_void_p(rid), LANG, data, len(data)):
            raise SystemExit("写入 RT_ICON %d 失败: %d" % (rid, ctypes.get_last_error()))
    if not k32.UpdateResourceW(h, ctypes.c_void_p(RT_GROUP_ICON), ctypes.c_void_p(1), LANG, group, len(group)):
        raise SystemExit("写入 RT_GROUP_ICON 失败: %d" % ctypes.get_last_error())
    if not k32.EndUpdateResourceW(h, False):
        raise SystemExit("EndUpdateResource 失败: %d" % ctypes.get_last_error())
    print("已嵌入 %d 个图标尺寸 -> %s" % (len(icons), exe))


if __name__ == "__main__":
    main()
