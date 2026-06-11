from datetime import datetime
from pathlib import Path

import shutil
import subprocess


def snapshot_name() -> str:

    return datetime.now().strftime(
        "%Y%m%d-%H%M%S"
    )

def snapshot_root(job) -> str:

    return job.destination

def build_destination(job) -> str:

    if job.retention is None:
        return job.destination

    return (
        f"{job.destination}/"
        f"{snapshot_name()}"
    )

def build_link_dest(
    destination: str
) -> str | None:

    latest = find_latest_snapshot(
        destination
    )

    if latest is None:
        return None

    return str(latest)

def is_remote_destination(
    destination: str
) -> bool:

    return ":" in destination

def split_remote_destination(
    destination: str
) -> tuple[str, str]:

    host, path = destination.split(
        ":",
        1
    )

    return host, path

def list_snapshots(
    destination: str
) -> list[Path]:

    if is_remote_destination(
        destination
    ):

        host, path = split_remote_destination(
            destination
        )

        result = subprocess.run(
            [
                "ssh",
                host,
                f"find {path} "
                "-maxdepth 1 "
                "-mindepth 1 "
                "-type d"
            ],
            capture_output=True,
            text=True,
            check=True
        )

        return sorted(
            Path(line.strip())
            for line in result.stdout.splitlines()
            if line.strip()
        )

    root = Path(destination)

    if not root.exists():
        return []

    return sorted(
        p
        for p in root.iterdir()
        if p.is_dir()
    )

def find_latest_snapshot(
    destination: str
) -> Path | None:

    snapshots = list_snapshots(
        destination
    )

    if not snapshots:
        return None

    return snapshots[-1]

def delete_snapshot(
    destination: str,
    snapshot: Path
):

    if not is_remote_destination(
        destination
    ):

        shutil.rmtree(snapshot)
        return

    host, _ = split_remote_destination(
        destination
    )

    subprocess.run(
        [
            "ssh",
            host,
            f"rm -rf '{snapshot}'"
        ],
        check=True
    )

def cleanup_old_snapshots(
    destination: str,
    retention: int
):

    snapshots = list_snapshots(
        destination
    )

    while len(snapshots) > retention:

        oldest = snapshots.pop(0)

        delete_snapshot(
            destination,
            oldest
        )
