"""Hardware, battery, and system resource monitoring for Windows."""

import psutil
import torch

from ares.hands.types import ToolResult


def get_system_status() -> ToolResult:
    """Retrieve comprehensive CPU, RAM, GPU, disk, and battery metrics."""
    try:
        # CPU
        cpu_pct = psutil.cpu_percent(interval=0.1)
        cpu_count = psutil.cpu_count(logical=True)

        # RAM
        ram = psutil.virtual_memory()
        ram_total_gb = ram.total / (1024**3)
        ram_used_gb = ram.used / (1024**3)
        ram_pct = ram.percent

        # Disk
        disks = {}
        for part in psutil.disk_partitions(all=False):
            if "cdrom" in part.opts or not part.fstype:
                continue
            try:
                usage = psutil.disk_usage(part.mountpoint)
                disks[part.mountpoint] = {
                    "total_gb": round(usage.total / (1024**3), 1),
                    "free_gb": round(usage.free / (1024**3), 1),
                    "percent": usage.percent,
                }
            except Exception:
                pass

        # Battery
        battery = psutil.sensors_battery()
        batt_info = {}
        if battery:
            batt_info = {
                "percent": battery.percent,
                "power_plugged": battery.power_plugged,
            }

        # GPU
        gpu_info = {}
        if torch.cuda.is_available():
            dev_name = torch.cuda.get_device_name(0)
            mem_alloc = torch.cuda.memory_allocated(0) / (1024**3)
            mem_res = torch.cuda.memory_reserved(0) / (1024**3)
            gpu_info = {
                "device": dev_name,
                "allocated_gb": round(mem_alloc, 2),
                "reserved_gb": round(mem_res, 2),
            }

        # Format human-readable output
        lines = [
            f"CPU: {cpu_pct}% ({cpu_count} logical cores)",
            f"RAM: {ram_used_gb:.1f} GB / {ram_total_gb:.1f} GB ({ram_pct}% used)",
        ]

        if batt_info:
            plug_str = "Plugged In" if batt_info["power_plugged"] else "On Battery"
            lines.append(f"Battery: {batt_info['percent']}% ({plug_str})")

        if gpu_info:
            lines.append(f"GPU: {gpu_info['device']} (VRAM: {gpu_info['allocated_gb']} GB allocated)")

        for mount, dinfo in disks.items():
            lines.append(f"Disk ({mount}): {dinfo['free_gb']} GB free of {dinfo['total_gb']} GB ({dinfo['percent']}% full)")

        return ToolResult(
            success=True,
            output="\n".join(lines),
            data={
                "cpu_pct": cpu_pct,
                "ram_pct": ram_pct,
                "disks": disks,
                "battery": batt_info,
                "gpu": gpu_info,
            },
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Failed retrieving system status: {e}")


def get_running_processes(limit: int = 15) -> ToolResult:
    """List top running processes sorted by memory utilization."""
    procs = []
    for p in psutil.process_iter(["pid", "name", "memory_percent", "cpu_percent"]):
        try:
            procs.append({
                "pid": p.info["pid"],
                "name": p.info["name"] or "Unknown",
                "mem_pct": round(p.info["memory_percent"] or 0, 1),
                "cpu_pct": round(p.info["cpu_percent"] or 0, 1),
            })
        except Exception:
            pass

    procs.sort(key=lambda x: x["mem_pct"], reverse=True)
    top = procs[:limit]

    lines = [f"{'PID':<8} {'Memory %':<10} {'Name'}"]
    for p in top:
        lines.append(f"{p['pid']:<8} {p['mem_pct']:<10} {p['name']}")

    return ToolResult(
        success=True,
        output="\n".join(lines),
        data={"processes": top},
    )

