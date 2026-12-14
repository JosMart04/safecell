"""Windows mouse-only capture for a bounded bench session. No buttons or screen coordinates."""
import argparse
import ctypes as c
from ctypes import wintypes as w
import json
import sys
import time

UINT, DWORD, HANDLE = w.UINT, w.DWORD, w.HANDLE
user = c.WinDLL("user32", use_last_error=True)
kernel = c.WinDLL("kernel32", use_last_error=True)
Proc = c.WINFUNCTYPE(c.c_ssize_t, w.HWND, UINT, w.WPARAM, w.LPARAM)


class Window(c.Structure):
    _fields_ = [("style", UINT), ("callback", Proc), ("class_extra", c.c_int),
                ("window_extra", c.c_int), ("instance", HANDLE), ("icon", HANDLE),
                ("cursor", HANDLE), ("brush", HANDLE), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]


class Device(c.Structure):
    _fields_ = [("handle", HANDLE), ("kind", DWORD)]


class Registration(c.Structure):
    _fields_ = [("page", w.USHORT), ("usage", w.USHORT), ("flags", DWORD), ("target", w.HWND)]


class Header(c.Structure):
    _fields_ = [("kind", DWORD), ("size", DWORD), ("handle", HANDLE), ("param", w.WPARAM)]


class Mouse(c.Structure):
    _fields_ = [("header", Header), ("flags", w.USHORT), ("buttons", DWORD),
                ("unused", DWORD), ("x", w.LONG), ("y", w.LONG), ("extra", DWORD)]


def api(lib, name, result, *args):
    fun = getattr(lib, name)
    fun.restype, fun.argtypes = result, args
    return fun


get_module = api(kernel, "GetModuleHandleW", HANDLE, w.LPCWSTR)
get_devices = api(user, "GetRawInputDeviceList", UINT, c.POINTER(Device), c.POINTER(UINT), UINT)
get_name = api(user, "GetRawInputDeviceInfoW", UINT, HANDLE, UINT, c.c_void_p, c.POINTER(UINT))
get_data = api(user, "GetRawInputData", UINT, HANDLE, UINT, c.c_void_p, c.POINTER(UINT), UINT)
register = api(user, "RegisterRawInputDevices", w.BOOL, c.POINTER(Registration), UINT, UINT)
register_window = api(user, "RegisterClassW", w.ATOM, c.POINTER(Window))
create = api(user, "CreateWindowExW", w.HWND, DWORD, w.LPCWSTR, w.LPCWSTR, DWORD,
             c.c_int, c.c_int, c.c_int, c.c_int, HANDLE, HANDLE, HANDLE, c.c_void_p)
default = api(user, "DefWindowProcW", c.c_ssize_t, w.HWND, UINT, w.WPARAM, w.LPARAM)
destroy = api(user, "DestroyWindow", w.BOOL, w.HWND)


def mice():
    n = UINT()
    get_devices(None, c.byref(n), c.sizeof(Device))
    devices = (Device * n.value)()
    size = get_devices(devices, c.byref(n), c.sizeof(Device))
    if size == 0xffffffff:
        raise c.WinError(c.get_last_error())
    for dev in devices[:size]:
        if dev.kind == 0:
            name = c.create_unicode_buffer(1024)
            length = UINT(len(name))
            get_name(dev.handle, 0x20000007, name, c.byref(length))
            # Use the path only for local ordering. Never emit the hardware identifier.
            yield dev.handle, name.value


def run(seconds, index):
    devices = sorted(mice(), key=lambda x: x[1])
    if index > len(devices):
        sys.exit("Requested mouse unavailable")
    counts = {h: [0, 0, 0] for h, _ in devices}
    attached = set(counts)

    @Proc
    def receive(hwnd, msg, wp, lp):
        if msg == 0x00fe and wp == 2:  # WM_INPUT_DEVICE_CHANGE / removal
            attached.discard(lp)
        if msg == 0x00ff:
            raw = Mouse()
            size = UINT(c.sizeof(raw))
            got = get_data(lp, 0x10000003, c.byref(raw), c.byref(size), c.sizeof(Header))
            handle = raw.header.handle
            if (got == c.sizeof(raw) and raw.header.kind == 0 and handle in attached
                    and not raw.flags & 1 and (raw.x or raw.y)):
                acc = counts[handle]
                acc[0] += raw.x
                acc[1] += raw.y
                acc[2] += 1
        return default(hwnd, msg, wp, lp)

    ident = get_module(None)
    cls = Window(callback=receive, instance=ident, name="SafeCellMouseOnly")
    if not register_window(c.byref(cls)):
        raise c.WinError(c.get_last_error())
    window = create(0, cls.name, "", 0, 0, 0, 0, 0, -3, None, ident, None)
    registration = Registration(1, 2, 0x100 | 0x2000, window)
    if not window or not register(c.byref(registration), 1, c.sizeof(registration)):
        raise c.WinError(c.get_last_error())
    start = next_report = time.monotonic()
    msg = w.MSG()
    try:
        while time.monotonic() - start < seconds:
            while user.PeekMessageW(c.byref(msg), None, 0, 0, 1):
                user.DispatchMessageW(c.byref(msg))
            now = time.monotonic()
            if now >= next_report:
                print(json.dumps([dict(id=i, x=counts[h][0], y=counts[h][1], reports=counts[h][2],
                                       connected=h in attached)
                                  for i, (h, _) in enumerate(devices, 1) if not index or i == index]),
                      flush=True)
                next_report = now + .05
            time.sleep(.003)
    finally:
        destroy(window)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--device", type=int, default=0)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 900 or args.device < 0:
        parser.error("Select a duration from 1 to 900 seconds and a nonnegative device number")
    run(args.seconds, args.device)
