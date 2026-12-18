"""Resource limits for each native Windows Bot. No additional packages."""
import ctypes as c
from ctypes import wintypes as w

MEMORY_MIB = 256
LIMIT_ACTIVE_PROCESS = 0x8
LIMIT_PROCESS_MEMORY = 0x100
KILL_ON_JOB_CLOSE = 0x2000
EXTENDED_LIMIT_INFORMATION = 9


class BasicLimits(c.Structure):
    _fields_ = [('process_time', c.c_int64), ('job_time', c.c_int64), ('flags', w.DWORD),
                ('min_set', c.c_size_t), ('max_set', c.c_size_t), ('processes', w.DWORD),
                ('affinity', c.c_size_t), ('priority', w.DWORD), ('scheduling', w.DWORD)]


class ExtendedLimits(c.Structure):
    _fields_ = [('basic', BasicLimits), ('io_counters', c.c_uint64*6),
                ('process_memory', c.c_size_t), ('job_memory', c.c_size_t),
                ('peak_process_memory', c.c_size_t), ('peak_job_memory', c.c_size_t)]


def bind(process):
    """Constrain the child before sending any reset request or submitting code."""
    dll = c.WinDLL('kernel32', use_last_error=True)
    create, configure = dll.CreateJobObjectW, dll.SetInformationJobObject
    assign, release = dll.AssignProcessToJobObject, dll.CloseHandle
    create.argtypes, create.restype = [w.LPVOID, w.LPCWSTR], w.HANDLE
    configure.argtypes = [w.HANDLE, c.c_int, w.LPVOID, w.DWORD]
    assign.argtypes = [w.HANDLE, w.HANDLE]
    release.argtypes = [w.HANDLE]
    job = create(None, None)
    if not job:
        raise c.WinError(c.get_last_error())
    limits = ExtendedLimits()
    limits.basic.flags = LIMIT_ACTIVE_PROCESS | LIMIT_PROCESS_MEMORY | KILL_ON_JOB_CLOSE
    limits.basic.processes = 1
    limits.process_memory = MEMORY_MIB * 1024 * 1024
    # CPython on Windows owns the process handle for the lifetime of Popen.
    if (not configure(job, EXTENDED_LIMIT_INFORMATION, c.byref(limits), c.sizeof(limits))
            or not assign(job, int(process._handle))):
        error = c.get_last_error()
        release(job)
        raise c.WinError(error)
    return lambda: release(job)
