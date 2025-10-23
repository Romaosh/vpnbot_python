"""Python port of the Xray service helpers."""

from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from typing import Optional

import psutil

from ..config import CONFIG


@dataclass
class XrayProcessInfo:
    pid: int
    create_time: float
    cmdline: list[str]


class XrayService:
    """Manage the Xray process in a platform-agnostic manner."""

    def __init__(self) -> None:
        self._last_error: Optional[Exception] = None
        self._last_result: str = ""
        self._cached_version: Optional[str] = None

    def _find_xray_process(self) -> Optional[psutil.Process]:
        for proc in psutil.process_iter(attrs=["name", "cmdline"]):
            name = (proc.info.get("name") or "").lower()
            cmdline = " ".join(proc.info.get("cmdline") or []).lower()
            if "xray" in name or "xray" in cmdline:
                return proc
        return None

    def IsXrayRunning(self) -> bool:
        proc = self._find_xray_process()
        return proc is not None and proc.is_running()

    def RestartXray(self, force: bool = True) -> bool:
        self._last_error = None
        self._last_result = ""
        proc = self._find_xray_process()
        try:
            if proc:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except psutil.TimeoutExpired:
                    if force:
                        proc.kill()
                    else:
                        return False
            if CONFIG.xray.restart_command:
                completed = subprocess.run(
                    CONFIG.xray.restart_command,
                    shell=True,
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self._last_result = completed.stdout + completed.stderr
                if completed.returncode != 0:
                    self._last_error = RuntimeError(f"Restart command returned {completed.returncode}")
                    return False
                time.sleep(2)
                return self.IsXrayRunning()
            else:
                completed = subprocess.run(
                    [CONFIG.xray.executable, "run"],
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self._last_result = completed.stdout + completed.stderr
                if completed.returncode != 0:
                    self._last_error = RuntimeError(f"xray run returned {completed.returncode}")
                    return False
                return True
        except Exception as exc:  # pragma: no cover - defensive
            self._last_error = exc
            return False

    def GetXrayErr(self) -> Optional[Exception]:
        return self._last_error

    def GetXrayResult(self) -> str:
        return self._last_result

    def GetXrayVersion(self) -> str:
        if self._cached_version:
            return self._cached_version
        try:
            completed = subprocess.run(
                [CONFIG.xray.executable, "-version"],
                check=False,
                capture_output=True,
                text=True,
            )
            if completed.returncode == 0:
                self._cached_version = completed.stdout.strip().splitlines()[0]
            else:
                self._cached_version = "Unknown"
        except Exception:
            self._cached_version = "Unknown"
        return self._cached_version
