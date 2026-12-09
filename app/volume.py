"""Kontrol volume master Windows (Core Audio) lewat ctypes, tanpa pustaka tambahan.
Dipakai untuk auto-unmute & menaikkan volume saat bel berbunyi."""
import ctypes
import logging

from . import config

log = logging.getLogger(__name__)

if config.IS_WINDOWS:
    from ctypes import HRESULT, POINTER, WINFUNCTYPE, byref, c_float, c_int, c_uint, c_ulong, c_void_p

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort),
                    ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_ubyte * 8)]

    def _guid(s):
        g = GUID()
        ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p(s), byref(g))
        return g

    CLSID_MMDeviceEnumerator = _guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
    IID_IMMDeviceEnumerator = _guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
    IID_IAudioEndpointVolume = _guid("{5CDF2C82-841E-4546-9722-0CF74078229A}")
    CLSCTX_ALL = 23

    def _vcall(obj, index, argtypes, *args):
        vtbl = ctypes.cast(obj, POINTER(POINTER(c_void_p)))[0]
        fn = WINFUNCTYPE(HRESULT, c_void_p, *argtypes)(vtbl[index])
        return fn(obj, *args)

    def _release(obj):
        if obj:
            vtbl = ctypes.cast(obj, POINTER(POINTER(c_void_p)))[0]
            WINFUNCTYPE(c_ulong, c_void_p)(vtbl[2])(obj)

    def _endpoint():
        ctypes.windll.ole32.CoInitializeEx(None, 0x2)  # aman dipanggil berulang
        enum = c_void_p()
        ctypes.oledll.ole32.CoCreateInstance(byref(CLSID_MMDeviceEnumerator), None, CLSCTX_ALL,
                                             byref(IID_IMMDeviceEnumerator), byref(enum))
        dev = c_void_p()
        try:
            # IMMDeviceEnumerator::GetDefaultAudioEndpoint(eRender=0, eConsole=0)
            _vcall(enum, 4, (c_int, c_int, POINTER(c_void_p)), 0, 0, byref(dev))
        finally:
            _release(enum)
        vol = c_void_p()
        try:
            # IMMDevice::Activate
            _vcall(dev, 3, (POINTER(GUID), c_uint, c_void_p, POINTER(c_void_p)),
                   byref(IID_IAudioEndpointVolume), CLSCTX_ALL, None, byref(vol))
        finally:
            _release(dev)
        return vol

    def _get(vol):
        level, muted = c_float(), c_int()
        _vcall(vol, 9, (POINTER(c_float),), byref(level))   # GetMasterVolumeLevelScalar
        _vcall(vol, 15, (POINTER(c_int),), byref(muted))    # GetMute
        return round(level.value * 100), bool(muted.value)

    def _set(vol, level_pct=None, muted=None):
        if level_pct is not None:
            _vcall(vol, 7, (c_float, c_void_p), c_float(max(0, min(100, level_pct)) / 100.0), None)
        if muted is not None:
            _vcall(vol, 14, (c_int, c_void_p), int(bool(muted)), None)


def get_status():
    """(volume_persen, dibisukan) atau (None, None) jika tidak tersedia."""
    if not config.IS_WINDOWS:
        return None, None
    vol = None
    try:
        vol = _endpoint()
        return _get(vol)
    except Exception as e:  # tidak ada perangkat audio, dsb.
        log.debug("Status volume tidak tersedia: %s", e)
        return None, None
    finally:
        if vol:
            _release(vol)


def ensure_audible(min_pct):
    """Matikan mute & naikkan volume ke minimal min_pct. Mengembalikan kondisi sebelumnya."""
    if not config.IS_WINDOWS:
        return None
    vol = None
    try:
        vol = _endpoint()
        before = _get(vol)
        level, muted = before
        _set(vol, level_pct=max(level, min_pct) if level < min_pct else None,
             muted=False if muted else None)
        return before
    except Exception as e:
        log.warning("Gagal mengatur volume: %s", e)
        return None
    finally:
        if vol:
            _release(vol)


def restore(before):
    if not before or not config.IS_WINDOWS:
        return
    vol = None
    try:
        vol = _endpoint()
        _set(vol, level_pct=before[0], muted=before[1])
    except Exception as e:
        log.warning("Gagal mengembalikan volume: %s", e)
    finally:
        if vol:
            _release(vol)
