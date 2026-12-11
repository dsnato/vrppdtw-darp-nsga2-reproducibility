"""Read-only Windows process identity: PID plus creation FILETIME; no process actions."""
import ctypes
import os
from ctypes import wintypes


def _kernel():
    if os.name != 'nt':
        raise OSError('Windows process identity is unavailable')
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.GetProcessTimes.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME), ctypes.POINTER(wintypes.FILETIME), ctypes.POINTER(wintypes.FILETIME)]
    k.GetProcessTimes.restype = wintypes.BOOL
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.OpenProcess.restype = wintypes.HANDLE
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.WaitForSingleObject.restype = wintypes.DWORD
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    k.CloseHandle.restype = wintypes.BOOL
    return k


def identity_from_handle(pid, handle):
    if type(pid) is not int or pid <= 0:
        raise ValueError('Invalid PID')
    k = _kernel()
    creation, exit_time, kernel, user = (wintypes.FILETIME() for _ in range(4))
    if not k.GetProcessTimes(handle, ctypes.byref(creation), ctypes.byref(exit_time), ctypes.byref(kernel), ctypes.byref(user)):
        raise ctypes.WinError(ctypes.get_last_error())
    return {'schema': 1, 'pid': pid,
            'creation_filetime_100ns': (int(creation.dwHighDateTime) << 32) | int(creation.dwLowDateTime)}


def inspect_identity(identity):
    """Return a cautious state. No state means permission to restart a run."""
    if (not isinstance(identity, dict) or identity.get('schema') != 1 or
        type(identity.get('pid')) is not int or identity['pid'] <= 0 or
        type(identity.get('creation_filetime_100ns')) is not int or identity['creation_filetime_100ns'] <= 0):
        return {'status': 'invalid_identity'}
    if os.name != 'nt':
        return {'status': 'unsupported_platform'}
    k = _kernel()
    handle = k.OpenProcess(0x00100000 | 0x1000, False, identity['pid'])
    if not handle:
        error = ctypes.get_last_error()
        return {'status': 'not_found_unconfirmed' if error == 87 else 'query_failed', 'windows_error': error}
    try:
        try:
            actual = identity_from_handle(identity['pid'], handle)
            if actual['creation_filetime_100ns'] != identity['creation_filetime_100ns']:
                return {'status': 'pid_reused_or_different_process'}
            wait = k.WaitForSingleObject(handle, 0)
            if wait == 0x102:
                return {'status': 'same_process_running'}
            if wait == 0:
                return {'status': 'same_process_exited'}
            return {'status': 'query_failed', 'windows_error': ctypes.get_last_error()}
        except OSError as exc:
            return {'status': 'query_failed', 'detail': str(exc)}
    finally:
        k.CloseHandle(handle)
