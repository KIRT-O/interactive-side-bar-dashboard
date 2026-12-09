from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from enum import Enum
from functools import partial
from typing import Any

from PySide6.QtCore import QObject, QProcess, QStandardPaths, Signal


class PowerAction(Enum):
    SHUTDOWN = "shut down"
    RESTART = "restart"
    SLEEP = "put to sleep"
    HIBERNATE = "hibernate"


class _Luid(ctypes.Structure):
    _fields_ = [
        ("LowPart", wintypes.DWORD),
        ("HighPart", wintypes.LONG),
    ]


class _LuidAndAttributes(ctypes.Structure):
    _fields_ = [
        ("Luid", _Luid),
        ("Attributes", wintypes.DWORD),
    ]


class _TokenPrivileges(ctypes.Structure):
    _fields_ = [
        ("PrivilegeCount", wintypes.DWORD),
        ("Privileges", _LuidAndAttributes * 1),
    ]


# Runs confirmed Windows power actions and reports asynchronous command errors.
class PowerControlService(QObject):
    action_failed = Signal(str)

    _SHUTDOWN_ARGUMENTS = {
        PowerAction.SHUTDOWN: ["/s", "/t", "0"],
        PowerAction.RESTART: ["/r", "/t", "0"],
    }

    def execute(self, action: PowerAction) -> None:
        if sys.platform != "win32":
            raise OSError("Power controls are currently supported on Windows.")

        if action is PowerAction.SLEEP:
            self._set_suspend_state(hibernate=False)
            return
        if action is PowerAction.HIBERNATE:
            self._set_suspend_state(hibernate=True)
            return

        self._start_shutdown_command(action)

    def _start_shutdown_command(self, action: PowerAction) -> None:
        executable = QStandardPaths.findExecutable("shutdown.exe")
        if not executable:
            raise OSError("Windows could not locate shutdown.exe.")

        process = QProcess(self)
        process.setProgram(executable)
        process.setArguments(self._SHUTDOWN_ARGUMENTS[action])
        process.finished.connect(
            partial(self._handle_finished, action, process)
        )
        process.errorOccurred.connect(
            partial(self._handle_process_error, action, process)
        )
        process.start()

    def _handle_finished(
        self,
        action: PowerAction,
        process: QProcess,
        exit_code: int,
        exit_status: QProcess.ExitStatus,
    ) -> None:
        if (
            exit_status != QProcess.ExitStatus.NormalExit
            or exit_code != 0
        ):
            details = bytes(process.readAllStandardError()).decode(
                "utf-8",
                errors="replace",
            ).strip()
            message = details or (
                f"Windows could not {action.value} the computer "
                f"(exit code {exit_code})."
            )
            self.action_failed.emit(message)
        process.deleteLater()

    def _handle_process_error(
        self,
        action: PowerAction,
        process: QProcess,
        error: QProcess.ProcessError,
    ) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self.action_failed.emit(
                f"Could not start the Windows power command: "
                f"{process.errorString()}"
            )
            process.deleteLater()

    @staticmethod
    def _set_suspend_state(hibernate: bool) -> None:
        advapi32, kernel32, token, previous = (
            PowerControlService._enable_shutdown_privilege()
        )
        try:
            power_profile = ctypes.WinDLL("PowrProf", use_last_error=True)
            set_suspend_state = power_profile.SetSuspendState
            set_suspend_state.argtypes = (
                wintypes.BOOLEAN,
                wintypes.BOOLEAN,
                wintypes.BOOLEAN,
            )
            set_suspend_state.restype = wintypes.BOOLEAN
            if not set_suspend_state(hibernate, False, False):
                error_code = ctypes.get_last_error()
                if error_code:
                    raise ctypes.WinError(error_code)
                raise OSError("Windows could not enter the requested power state.")
        finally:
            ctypes.set_last_error(0)
            restored = advapi32.AdjustTokenPrivileges(
                token,
                False,
                ctypes.byref(previous),
                0,
                None,
                None,
            )
            restore_error = ctypes.get_last_error()
            if not kernel32.CloseHandle(token):
                raise ctypes.WinError(ctypes.get_last_error())
            if not restored:
                raise ctypes.WinError(restore_error)
            if restore_error == 1300:
                raise PermissionError(
                    "The shutdown privilege could not be restored."
                )

    @staticmethod
    def _enable_shutdown_privilege() -> tuple[
        Any,
        Any,
        wintypes.HANDLE,
        _TokenPrivileges,
    ]:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)

        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        kernel32.CloseHandle.restype = wintypes.BOOL
        advapi32.OpenProcessToken.argtypes = (
            wintypes.HANDLE,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.HANDLE),
        )
        advapi32.OpenProcessToken.restype = wintypes.BOOL
        advapi32.LookupPrivilegeValueW.argtypes = (
            wintypes.LPCWSTR,
            wintypes.LPCWSTR,
            ctypes.POINTER(_Luid),
        )
        advapi32.LookupPrivilegeValueW.restype = wintypes.BOOL
        advapi32.AdjustTokenPrivileges.argtypes = (
            wintypes.HANDLE,
            wintypes.BOOL,
            ctypes.POINTER(_TokenPrivileges),
            wintypes.DWORD,
            ctypes.POINTER(_TokenPrivileges),
            ctypes.POINTER(wintypes.DWORD),
        )
        advapi32.AdjustTokenPrivileges.restype = wintypes.BOOL

        token = wintypes.HANDLE()
        process_handle = kernel32.GetCurrentProcess()
        access = 0x0020 | 0x0008
        if not advapi32.OpenProcessToken(
            process_handle,
            access,
            ctypes.byref(token),
        ):
            raise ctypes.WinError(ctypes.get_last_error())

        privilege_luid = _Luid()
        if not advapi32.LookupPrivilegeValueW(
            None,
            "SeShutdownPrivilege",
            ctypes.byref(privilege_luid),
        ):
            error = ctypes.WinError(ctypes.get_last_error())
            kernel32.CloseHandle(token)
            raise error

        requested = _TokenPrivileges()
        requested.PrivilegeCount = 1
        requested.Privileges[0].Luid = privilege_luid
        requested.Privileges[0].Attributes = 0x0002
        previous = _TokenPrivileges()
        previous_size = wintypes.DWORD()
        ctypes.set_last_error(0)
        if not advapi32.AdjustTokenPrivileges(
            token,
            False,
            ctypes.byref(requested),
            ctypes.sizeof(previous),
            ctypes.byref(previous),
            ctypes.byref(previous_size),
        ):
            error = ctypes.WinError(ctypes.get_last_error())
            kernel32.CloseHandle(token)
            raise error
        if ctypes.get_last_error() == 1300:
            kernel32.CloseHandle(token)
            raise PermissionError(
                "The current account does not have shutdown privileges."
            )

        return advapi32, kernel32, token, previous
