"""Puts text on the Windows clipboard and reads it back to be sure."""
import os, time


def copy(text):
    if os.name != "nt":
        return False, "the clipboard tool works on Windows only"
    import ctypes
    from ctypes import wintypes as w
    k, u = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("user32", use_last_error=True)
    for fn, args, res in ((k.GlobalAlloc, [w.UINT, ctypes.c_size_t], w.HGLOBAL), (k.GlobalLock, [w.HGLOBAL], w.LPVOID),
                          (k.GlobalUnlock, [w.HGLOBAL], w.BOOL), (k.GlobalFree, [w.HGLOBAL], w.HGLOBAL),
                          (u.OpenClipboard, [w.HWND], w.BOOL), (u.SetClipboardData, [w.UINT, w.HANDLE], w.HANDLE),
                          (u.GetClipboardData, [w.UINT], w.HANDLE)):
        fn.argtypes, fn.restype = args, res
    data = text.encode("utf-16-le") + b"\x00\x00"
    for _ in range(20):
        if u.OpenClipboard(None):
            break
        time.sleep(.05)
    else:
        return False, "another app has the clipboard open; try again"
    try:
        u.EmptyClipboard()
        h = k.GlobalAlloc(2, len(data))
        ctypes.memmove(k.GlobalLock(h), data, len(data))
        k.GlobalUnlock(h)
        if not u.SetClipboardData(13, h):
            k.GlobalFree(h)
            return False, "Windows refused the clipboard write"
        r = u.GetClipboardData(13)
        back = ctypes.wstring_at(k.GlobalLock(r))
        k.GlobalUnlock(r)
        return back == text, "checked" if back == text else "the clipboard did not match"
    finally:
        u.CloseClipboard()
