"""本机默认打开方式：按扩展名解析文件关联，取出真正会打开它的那个程序的图标。

图标来源：用户选择的 ProgId 优先（打开方式里选定的那个），其次系统默认；
再从该 ProgId 的 DefaultIcon / 打开命令找到可执行文件，抽出它的图标转成 PNG。
"""

from __future__ import annotations

import base64
import io
import os
import sys
from pathlib import Path

if sys.platform != "win32":
    def resolve_default_app(ext: str) -> dict:
        return {"ext": ext, "name": "", "icon": "", "exe": "", "prog_id": ""}

    def resolve_default_apps(exts=(".docx", ".html")) -> dict:
        return {ext: resolve_default_app(ext) for ext in exts}

else:
    import ctypes
    import winreg
    from ctypes import wintypes

    _FRIENDLY = {
        "WPS.Docx.6": "WPS 文字",
        "WPS.Doc.6": "WPS 文字",
        "WPS.Pdf.6": "WPS PDF",
        "MSEdgeHTM": "Microsoft Edge",
        "ChromeHTML": "Google Chrome",
        "QuarkHTM": "夸克浏览器",
        "FirefoxURL-308046B0AF4A39CB": "Mozilla Firefox",
        "Word.Application": "Microsoft Word",
    }
    _EXE_FRIENDLY = {
        "wps": "WPS 文字",
        "wpp": "WPS 演示",
        "et": "WPS 表格",
        "wpspdf": "WPS PDF",
        "msedge": "Microsoft Edge",
        "chrome": "Google Chrome",
        "quark": "夸克浏览器",
        "firefox": "Mozilla Firefox",
        "360se": "360 安全浏览器",
    }
    _CLASSES = "Software\\Classes\\"
    _FILEEXTS = "Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\FileExts\\"

    def _read_value(root, path, name=""):
        try:
            with winreg.OpenKey(root, path) as key:
                return str(winreg.QueryValueEx(key, name)[0])
        except OSError:
            return ""

    def _user_choice(ext: str) -> str:
        return _read_value(winreg.HKEY_CURRENT_USER, _FILEEXTS + ext + "\\UserChoice", "ProgId")

    def _class_default(ext: str) -> str:
        return _read_value(winreg.HKEY_CLASSES_ROOT, ext)

    def _default_icon(progid: str) -> str:
        for root, prefix in ((winreg.HKEY_CLASSES_ROOT, ""), (winreg.HKEY_CURRENT_USER, _CLASSES)):
            value = _read_value(root, prefix + progid, "DefaultIcon")
            if value:
                return value
        return ""

    def _open_command(progid: str) -> str:
        for root, prefix in ((winreg.HKEY_CLASSES_ROOT, ""), (winreg.HKEY_CURRENT_USER, _CLASSES)):
            value = _read_value(root, prefix + progid + "\\shell\\open\\command")
            if value:
                return value
        return ""

    def _exe_from_command(command: str) -> str:
        if not command:
            return ""
        lowered = command.lower()
        index = lowered.find(".exe")
        if index < 0:
            return ""
        path = command[: index + 4].strip().strip(chr(34))
        return path if os.path.isfile(path) else ""

    def _icon_target(progid: str) -> tuple[str, int]:
        raw = _default_icon(progid)
        if raw:
            path, _, index = raw.rpartition(",") if "," in raw else (raw, "", "")
            path = path.strip().strip(chr(34))
            try:
                number = int(index.strip())
            except ValueError:
                number = 0
            if os.path.isfile(path):
                return path, number
        return _exe_from_command(_open_command(progid)), 0

    def _display_name(progid: str, exe: str) -> str:
        if progid in _FRIENDLY:
            return _FRIENDLY[progid]
        stem = Path(exe).stem.lower() if exe else ""
        if stem in _EXE_FRIENDLY:
            return _EXE_FRIENDLY[stem]
        friendly = _read_value(winreg.HKEY_CLASSES_ROOT, progid)
        return friendly or (Path(exe).stem if exe else progid)

    _SHELL32 = ctypes.windll.shell32
    _GDI32 = ctypes.windll.gdi32
    _USER32 = ctypes.windll.user32

    class _BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [
            ("biSize", wintypes.DWORD),
            ("biWidth", ctypes.c_long),
            ("biHeight", ctypes.c_long),
            ("biPlanes", wintypes.WORD),
            ("biBitCount", wintypes.WORD),
            ("biCompression", wintypes.DWORD),
            ("biSizeImage", wintypes.DWORD),
            ("biXPelsPerMeter", ctypes.c_long),
            ("biYPelsPerMeter", ctypes.c_long),
            ("biClrUsed", wintypes.DWORD),
            ("biClrImportant", wintypes.DWORD),
        ]

    class _BITMAPINFO(ctypes.Structure):
        _fields_ = [("bmiHeader", _BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]

    class _ICONINFO(ctypes.Structure):
        _fields_ = [
            ("fIcon", wintypes.BOOL),
            ("xHotspot", wintypes.DWORD),
            ("yHotspot", wintypes.DWORD),
            ("hbmMask", wintypes.HBITMAP),
            ("hbmColor", wintypes.HBITMAP),
        ]

    class _BITMAP(ctypes.Structure):
        _fields_ = [
            ("bmType", wintypes.LONG),
            ("bmWidth", wintypes.LONG),
            ("bmHeight", wintypes.LONG),
            ("bmWidthBytes", wintypes.WORD),
            ("bmPlanes", wintypes.WORD),
            ("bmBitsPixel", wintypes.WORD),
            ("bmBits", ctypes.c_void_p),
        ]

    _SHELL32.ExtractIconExW.argtypes = [
        wintypes.LPCWSTR, ctypes.c_int,
        ctypes.POINTER(wintypes.HICON), ctypes.POINTER(wintypes.HICON),
        ctypes.c_int,
    ]
    _SHELL32.ExtractIconExW.restype = ctypes.c_int
    _USER32.GetIconInfo.argtypes = [wintypes.HICON, ctypes.POINTER(_ICONINFO)]
    _USER32.GetIconInfo.restype = wintypes.BOOL
    _USER32.DestroyIcon.argtypes = [wintypes.HICON]
    _GET_OBJECT = getattr(_GDI32, "GetObjectW", None) or getattr(_GDI32, "GetObjectA", None)
    _GET_OBJECT.argtypes = [wintypes.HGDIOBJ, ctypes.c_int, ctypes.c_void_p]
    _GET_OBJECT.restype = wintypes.HGDIOBJ
    _GDI32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    _GDI32.SelectObject.restype = wintypes.HGDIOBJ
    _GDI32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    _GDI32.CreateCompatibleDC.restype = wintypes.HDC
    _GDI32.DeleteDC.argtypes = [wintypes.HDC]
    _GDI32.GetDIBits.argtypes = [
        wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
        ctypes.c_void_p, ctypes.POINTER(_BITMAPINFO), wintypes.UINT,
    ]
    _GDI32.GetDIBits.restype = ctypes.c_int

    def _extract_icon_png(path: str, index: int) -> bytes:
        """从可执行文件抽出图标并编码成 PNG；抽不到返回空字节。"""
        if not path or not os.path.isfile(path):
            return b""
        try:
            from PIL import Image
        except Exception:
            return b""
        hicon = wintypes.HICON()
        try:
            count = _SHELL32.ExtractIconExW(path, -1, None, None, 0)
            if not count:
                return b""
            wanted = index if 0 <= index < count else 0
            if not _SHELL32.ExtractIconExW(path, wanted, ctypes.byref(hicon), None, 1) or not hicon.value:
                return b""
            info = _ICONINFO()
            if not _USER32.GetIconInfo(hicon, ctypes.byref(info)):
                return b""
            bitmap = _BITMAP()
            if not _GET_OBJECT(info.hbmColor, ctypes.sizeof(_BITMAP), ctypes.byref(bitmap)):
                return b""
            width = int(bitmap.bmWidth)
            height = int(abs(bitmap.bmHeight))
            if width <= 0 or height <= 0 or width > 512 or height > 512:
                return b""
            mem_dc = _GDI32.CreateCompatibleDC(ctypes.c_void_p(0))
            old = _GDI32.SelectObject(mem_dc, ctypes.c_void_p(info.hbmColor))
            header = _BITMAPINFO()
            header.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
            header.bmiHeader.biWidth = width
            header.bmiHeader.biHeight = -height
            header.bmiHeader.biPlanes = 1
            header.bmiHeader.biBitCount = 32
            header.bmiHeader.biCompression = 0
            buffer = ctypes.create_string_buffer(width * height * 4)
            _GDI32.GetDIBits(mem_dc, ctypes.c_void_p(info.hbmColor), 0, height, buffer, ctypes.byref(header), 0)
            _GDI32.SelectObject(mem_dc, old)
            _GDI32.DeleteDC(mem_dc)
            image = Image.frombuffer("RGBA", (width, height), buffer, "raw", "BGRA", 0, 1)
            out = io.BytesIO()
            image.save(out, format="PNG")
            return out.getvalue()
        except Exception:
            return b""
        finally:
            if hicon.value:
                _USER32.DestroyIcon(hicon)

    def resolve_default_app(ext: str) -> dict:
        """该扩展名在本机的默认打开程序与它的图标（data URL）。"""
        ext = ext if ext.startswith(".") else "." + ext
        progid = _user_choice(ext) or _class_default(ext)
        if not progid:
            return {"ext": ext, "name": "", "icon": "", "exe": "", "prog_id": ""}
        exe, index = _icon_target(progid)
        png = _extract_icon_png(exe, index)
        icon = ("data:image/png;base64," + base64.b64encode(png).decode("ascii")) if png else ""
        return {
            "ext": ext,
            "prog_id": progid,
            "name": _display_name(progid, exe),
            "exe": exe,
            "icon": icon,
        }

    def resolve_default_apps(exts=(".docx", ".html")) -> dict:
        return {ext: resolve_default_app(ext) for ext in exts}
