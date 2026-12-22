"""Intel Open Image Denoise, straight from the library that ships inside bpy."""
import ctypes
import glob
import os
from functools import lru_cache
import numpy as np


@lru_cache(1)
def _lib():
    import bpy
    root = os.path.abspath(bpy.utils.resource_path('LOCAL'))
    found = []
    for up in (os.path.join(root, '..'), os.path.join(root, '..', '..')):
        found += glob.glob(os.path.join(up, 'lib', 'libOpenImageDenoise.so*'))
    lib = ctypes.CDLL(sorted(found, key=len)[0])
    p, c = ctypes.c_void_p, ctypes.c_char_p
    z = ctypes.c_size_t
    for name, res, args in (('oidnNewDevice', p, [ctypes.c_int]), ('oidnCommitDevice', None, [p]), ('oidnNewFilter', p, [p, c]), ('oidnSetSharedFilterImage', None, [p, c, p, ctypes.c_int, z, z, z, z, z]),
                            ('oidnSetFilterBool', None, [p, c, ctypes.c_bool]), ('oidnSetFilterInt', None, [p, c, ctypes.c_int]), ('oidnCommitFilter', None, [p]), ('oidnExecuteFilter', None, [p]),
                            ('oidnReleaseFilter', None, [p]), ('oidnGetDeviceError', ctypes.c_int, [p, ctypes.POINTER(c)])):
        f = getattr(lib, name)
        f.restype, f.argtypes = res, args
    dev = lib.oidnNewDevice(1)
    lib.oidnCommitDevice(dev)
    return lib, dev


def denoise(img, nrm=None):
    """HDR colour (h, w, 3), optionally guided by surface normals."""
    lib, dev = _lib()
    h, w = img.shape[:2]
    col = np.ascontiguousarray(img, np.float32)
    out = np.zeros_like(col)
    f = lib.oidnNewFilter(dev, b'RT')
    put = lambda name, a: lib.oidnSetSharedFilterImage(f, name, a.ctypes.data, 3, w, h, 0, 0, 0)
    put(b'color', col)
    keep = []
    if nrm is not None:
        n = np.ascontiguousarray(nrm, np.float32)
        a = np.ones_like(col) * 0.8
        keep += [n, a]
        put(b'albedo', a), put(b'normal', n)
        lib.oidnSetFilterBool(f, b'cleanAux', True)
    put(b'output', out)
    lib.oidnSetFilterBool(f, b'hdr', True)
    lib.oidnSetFilterInt(f, b'maxMemoryMB', 500)  # works in tiles rather than taking 2 to 3 GB for a 2048 map
    lib.oidnCommitFilter(f)
    lib.oidnExecuteFilter(f)
    msg = ctypes.c_char_p()
    if lib.oidnGetDeviceError(dev, ctypes.byref(msg)):
        raise RuntimeError(f'denoiser: {msg.value}')
    lib.oidnReleaseFilter(f)
    return out
