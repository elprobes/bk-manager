"""Optional, fail-closed validation of a local backup destination."""

from pathlib import Path
import subprocess


def _filesystem_uuid(option: str, path: Path) -> str:
    result = subprocess.run(
        ["findmnt", "--noheadings", "--raw", "--output", "UUID", option, str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def validate_destination(job):
    """Check the exact mount and the filesystem containing the destination.

    No destination directories are created by this check.
    """
    if job.destination_mountpoint is None:
        return

    mountpoint = Path(job.destination_mountpoint).resolve()
    destination = Path(job.destination).resolve()
    if not destination.is_relative_to(mountpoint):
        raise RuntimeError(f"Destination {destination} is outside {mountpoint}")

    try:
        actual = _filesystem_uuid("--mountpoint", mountpoint)
        if actual != job.destination_uuid:
            raise RuntimeError(f"Wrong filesystem at {mountpoint}: expected {job.destination_uuid}, got {actual or 'none'}")

        # A destination may not exist yet, or may be beneath a nested mount.
        ancestor = destination
        while not ancestor.exists():
            ancestor = ancestor.parent
        actual = _filesystem_uuid("--target", ancestor)
        if actual != job.destination_uuid:
            raise RuntimeError(f"Destination {destination} is on the wrong filesystem")
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError(f"Cannot verify backup filesystem at {mountpoint}") from exc
