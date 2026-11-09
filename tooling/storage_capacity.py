"""Read guest and physical backing capacity without changing WSL or its disks."""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any


class CapacityProbeError(RuntimeError):
    """An unknown backing volume must not admit a large independent build."""


# Values cross the interop boundary through environment variables, never code.
# Reject mounted/reparse ancestors rather than attribute their space to a drive
# letter that might be on a different physical volume.
HOST_PROBE = r"""
$ErrorActionPreference = 'Stop'
$backing = $env:STRLING_CAPACITY_WINDOWS_PATH
if (!$backing) {
    $distro = $env:STRLING_CAPACITY_DISTRO
    $registrations = @(Get-ChildItem 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss' |
        Get-ItemProperty | Where-Object { $_.DistributionName -ceq $distro })
    if ($registrations.Count -ne 1) { throw 'WSL registration is ambiguous or unavailable' }
    $backing = Join-Path $registrations[0].BasePath 'ext4.vhdx'
    if (!(Test-Path -LiteralPath $backing -PathType Leaf)) { throw 'Backing VHD is missing' }
}
if ($backing.StartsWith('\\?\')) { $backing = $backing.Substring(4) }
if ($backing -notmatch '^[A-Za-z]:\\') { throw 'Unsupported physical backing path' }
$item = Get-Item -Force -LiteralPath $backing
while ($null -ne $item) {
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw 'Backing path crosses a reparse point; explicit volume mapping required'
    }
    if ($item -is [IO.FileInfo]) { $item = $item.Directory } else { $item = $item.Parent }
}
$volume = [IO.Path]::GetPathRoot($backing)
$drive = [IO.DriveInfo]::new($volume)
@{ backing_path = $backing; volume = $volume;
   free_bytes = $drive.AvailableFreeSpace } | ConvertTo-Json -Compress
"""


def _run(command: list[str], *, env: dict[str, str] | None = None) -> str:
    try:
        return subprocess.run(
            command,
            env=env,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError) as error:
        raise CapacityProbeError("physical backing capacity probe failed") from error


def capacity_snapshot(root: Path) -> dict[str, Any]:
    """Fail closed on WSL if the actual Windows backing volume is unknown."""
    root = root.resolve(strict=True)
    guest = shutil.disk_usage(root).free
    result: dict[str, Any] = {"guest_free_bytes": guest, "root": str(root)}
    if platform.system() != "Linux" or "microsoft" not in platform.release().lower():
        return {
            **result,
            "physical_free_bytes": guest,
            "effective_free_bytes": guest,
            "mapping": "native-filesystem",
        }
    try:
        mounts = json.loads(
            _run(
                [
                    "findmnt",
                    "--json",
                    "--target",
                    str(root),
                    "--output",
                    "TARGET,SOURCE,FSTYPE",
                ]
            )
        )["filesystems"]
        if len(mounts) != 1:
            raise ValueError("ambiguous mount")
        mount = mounts[0]
        environment = dict(os.environ)
        # Do not inherit an override from a caller or a previous probe.
        environment.pop("STRLING_CAPACITY_WINDOWS_PATH", None)
        environment.pop("STRLING_CAPACITY_DISTRO", None)
        if mount["fstype"] in {"9p", "drvfs"}:
            environment["STRLING_CAPACITY_WINDOWS_PATH"] = _run(
                [
                    "wslpath",
                    "-w",
                    str(root),
                ]
            )
        elif (
            mount["fstype"] == "ext4" and root.stat().st_dev == Path("/").stat().st_dev
        ):
            distro = os.environ.get("WSL_DISTRO_NAME")
            if not distro:
                raise ValueError("missing distribution identity")
            environment["STRLING_CAPACITY_DISTRO"] = distro
        else:
            raise ValueError("unsupported WSL filesystem")
        names = {"STRLING_CAPACITY_WINDOWS_PATH", "STRLING_CAPACITY_DISTRO"}
        inherited = [
            entry
            for entry in environment.get("WSLENV", "").split(":")
            if entry and entry.split("/", 1)[0] not in names
        ]
        environment["WSLENV"] = ":".join(inherited + sorted(names))
        host = json.loads(
            _run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    HOST_PROBE,
                ],
                env=environment,
            )
        )
        free = host["free_bytes"]
        if (
            type(free) is not int
            or free < 0
            or not host["backing_path"]
            or not host["volume"]
        ):
            raise ValueError("invalid host capacity")
    except (KeyError, TypeError, ValueError, OSError) as error:
        raise CapacityProbeError("WSL physical backing volume is unresolved") from error
    return {
        **result,
        "physical_free_bytes": free,
        "effective_free_bytes": min(guest, free),
        "mapping": "wsl-backing-volume",
        "backing_path": host["backing_path"],
        "volume": host["volume"],
    }
