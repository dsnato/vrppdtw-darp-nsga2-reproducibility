"""Read-only status inspection; never kills, restarts or changes files."""
import argparse
import ctypes
import json
import os
from ctypes import wintypes
from pathlib import Path


def process_identity(pid):
    """Windows PID plus creation FILETIME; None means unknown, not necessarily dead."""
    if os.name != 'nt':
        return None
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.GetProcessTimes.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.FILETIME), ctypes.POINTER(wintypes.FILETIME), ctypes.POINTER(wintypes.FILETIME), ctypes.POINTER(wintypes.FILETIME)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        error = ctypes.get_last_error()
        return 'absent' if error == 87 else None
    try:
        creation, exit_time, kernel_time, user_time = (wintypes.FILETIME() for _ in range(4))
        if not kernel.GetProcessTimes(handle, ctypes.byref(creation), ctypes.byref(exit_time), ctypes.byref(kernel_time), ctypes.byref(user_time)):
            return None
        if exit_time.dwLowDateTime or exit_time.dwHighDateTime:
            return 'absent'
        return str((creation.dwHighDateTime << 32) | creation.dwLowDateTime)
    finally:
        kernel.CloseHandle(handle)


def inspect(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    status = data.get('status')
    if status not in ('preparing', 'running', 'auditing'):
        return {'recorded_status': status, 'assessment': 'terminal_recorded', 'current': data.get('current')}
    owner = data.get('owner', {})
    if not owner.get('pid') or not owner.get('creation_filetime'):
        return {'recorded_status': status, 'assessment': 'unknown_owner', 'current': data.get('current')}
    current = process_identity(owner['pid'])
    if current is None:
        assessment = 'unknown_process_access'
    elif current == 'absent' or current != owner['creation_filetime']:
        assessment = 'owner_not_running_or_pid_reused'
    else:
        assessment = 'owner_process_present_not_proof_of_progress'
    return {'recorded_status': status, 'assessment': assessment, 'current': data.get('current'),
            'warning': 'This does not determine whether child processes remain active; no files were changed.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('status_file', type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.status_file), indent=2))


if __name__ == '__main__':
    main()
