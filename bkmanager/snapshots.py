from datetime import datetime
from pathlib import Path


def snapshot_name() -> str:

    return datetime.now().strftime(
        "%Y%m%d-%H%M%S"
    )


def build_destination(job) -> str:

    if job.retention is None:
        return job.destination

    return (
        f"{job.destination}/"
        f"{snapshot_name()}"
    )

def find_latest_snapshot(
    destination: str
) -> Path | None:

    root = Path(destination)

    if not root.exists():
        return None

    snapshots = sorted(
        p
        for p in root.iterdir()
        if p.is_dir()
    )

    if not snapshots:
        return None

    return snapshots[-1]
