"""Server monitoring service implemented with psutil."""

from __future__ import annotations

import os
import platform
import socket
import time
from dataclasses import dataclass, field
from typing import Optional

import psutil
import requests

from ..config import CONFIG


class ProcessState:
    RUNNING: str = "running"
    STOP: str = "stop"
    ERROR: str = "error"


@dataclass(slots=True)
class XrayStatus:
    # Use plain string default to avoid dataclass default-resolution edge cases
    state: str = "stop"
    error_msg: str = ""
    version: str = "Unknown"


@dataclass(slots=True)
class Status:
    timestamp: float
    cpu: float = 0.0
    cpu_cores: int = 0
    logical_processors: int = 0
    cpu_speed_mhz: float = 0.0
    mem_used: int = 0
    mem_total: int = 0
    swap_used: int = 0
    swap_total: int = 0
    disk_used: int = 0
    disk_total: int = 0
    uptime: float = 0.0
    loads: tuple[float, float, float] = (0.0, 0.0, 0.0)
    net_io_up: int = 0
    net_io_down: int = 0
    net_traffic_sent: int = 0
    net_traffic_recv: int = 0
    tcp_count: int = 0
    udp_count: int = 0
    public_ipv4: str = "N/A"
    public_ipv6: str = "N/A"
    xray: XrayStatus = field(default_factory=XrayStatus)
    app_threads: int = 0
    app_mem: int = 0
    app_uptime: float = 0.0


class ServerService:
    """Gather runtime metrics similar to the Go implementation."""

    def __init__(self, xray_service: "XrayService") -> None:  # type: ignore[name-defined]
        self._xray_service = xray_service
        self._last_net_counters: Optional[psutil._common.snetio] = None  # type: ignore[attr-defined]
        self._last_timestamp: Optional[float] = None

    def GetStatus(self, last_status: Optional[Status] = None) -> Status:
        now = time.time()
        cpu_percent = psutil.cpu_percent(interval=None)
        cpu_freq = psutil.cpu_freq()
        virt_mem = psutil.virtual_memory()
        swap_mem = psutil.swap_memory()
        # Use current working directory partition for cross-platform correctness
        disk_usage = psutil.disk_usage(os.getcwd())
        uptime = time.time() - psutil.boot_time()

        loads = (0.0, 0.0, 0.0)
        if hasattr(psutil, "getloadavg"):
            try:
                loads = psutil.getloadavg()
            except OSError:
                loads = (0.0, 0.0, 0.0)

        net_counters = psutil.net_io_counters(pernic=False)

        status = Status(
            timestamp=now,
            cpu=cpu_percent,
            cpu_cores=psutil.cpu_count(logical=False) or 0,
            logical_processors=psutil.cpu_count(logical=True) or 0,
            cpu_speed_mhz=cpu_freq.current if cpu_freq else 0.0,
            mem_used=virt_mem.used,
            mem_total=virt_mem.total,
            swap_used=swap_mem.used,
            swap_total=swap_mem.total,
            disk_used=disk_usage.used,
            disk_total=disk_usage.total,
            uptime=uptime,
            loads=loads,
            net_traffic_sent=net_counters.bytes_sent,
            net_traffic_recv=net_counters.bytes_recv,
            tcp_count=len(psutil.net_connections(kind="tcp")),
            udp_count=len(psutil.net_connections(kind="udp")),
            app_threads=len(psutil.Process().threads()),
            app_mem=psutil.Process().memory_info().rss,
            app_uptime=time.time() - psutil.Process().create_time(),
        )

        if self._last_net_counters is not None and self._last_timestamp is not None:
            elapsed = now - self._last_timestamp
            if elapsed > 0:
                status.net_io_up = int((net_counters.bytes_sent - self._last_net_counters.bytes_sent) / elapsed)
                status.net_io_down = int((net_counters.bytes_recv - self._last_net_counters.bytes_recv) / elapsed)

        self._last_net_counters = net_counters
        self._last_timestamp = now

        status.public_ipv4 = self._get_public_ip("https://api4.ipify.org")
        status.public_ipv6 = self._get_public_ip("https://api6.ipify.org")

        xray_status = XrayStatus()
        if self._xray_service.IsXrayRunning():
            xray_status.state = ProcessState.RUNNING
        else:
            err = self._xray_service.GetXrayErr()
            xray_status.state = ProcessState.ERROR if err else ProcessState.STOP
            if err:
                xray_status.error_msg = str(err)
            else:
                xray_status.error_msg = self._xray_service.GetXrayResult()
        xray_status.version = self._xray_service.GetXrayVersion()
        status.xray = xray_status

        return status

    def _get_public_ip(self, url: str, timeout: int = 3) -> str:
        try:
            response = requests.get(url, timeout=timeout)
            response.raise_for_status()
            return response.text.strip()
        except Exception:
            return "N/A"
