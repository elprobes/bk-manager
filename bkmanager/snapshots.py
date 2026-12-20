from datetime import datetime
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile


def snapshot_name() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def is_snapshot_name(name: str) -> bool:
    # Only timestamped snapshots belong to retention; never unrelated folders,
    # symlinks, or hidden staging directories.
    try:
        return datetime.strptime(name, "%Y%m%d-%H%M%S").strftime("%Y%m%d-%H%M%S") == name
    except ValueError:
        return False


def build_destination(job) -> str:
    if job.retention is None:
        return job.destination
    return f"{job.destination.rstrip('/')}/{snapshot_name()}"


def build_link_dest(destination: str) -> str | None:
    latest = find_latest_snapshot(destination)
    return str(latest) if latest is not None else None


def is_remote_destination(destination: str) -> bool:
    return ":" in destination


def split_remote_destination(destination: str) -> tuple[str, str]:
    host, path = destination.split(":", 1)
    return host, path


def _remote_quote(path: str) -> str:
    # Preserve the usual ~/path SSH syntax while still quoting the suffix.
    if path == "~":
        return '"$HOME"'
    if path.startswith("~/"):
        return '"$HOME"/' + shlex.quote(path[2:])
    return shlex.quote(path)


def _ssh(host: str, command: str, capture: bool = False):
    return subprocess.run(
        ["ssh", "--", host, command],
        capture_output=capture,
        text=True,
        check=True,
    )


def list_snapshots(destination: str) -> list[Path]:
    if is_remote_destination(destination):
        host, path = split_remote_destination(destination)
        root = _remote_quote(path)
        # A first backup may not have a destination directory yet.
        result = _ssh(
            host,
            f"if test -d {root}; then find {root} -maxdepth 1 -mindepth 1 -type d -printf '%f\\n'; "
            f"elif test -e {root} || test -L {root}; then exit 1; fi",
            capture=True,
        )
        return sorted(
            Path(path) / name
            for name in result.stdout.splitlines()
            if is_snapshot_name(name)
        )

    root = Path(destination)
    if not root.exists():
        return []
    return sorted(
        p for p in root.iterdir()
        if not p.is_symlink() and p.is_dir() and is_snapshot_name(p.name)
    )


def find_latest_snapshot(destination: str) -> Path | None:
    snapshots = list_snapshots(destination)
    return snapshots[-1] if snapshots else None


def create_staging(destination: str) -> str:
    """Create a unique hidden directory, sibling to the final snapshot."""
    if is_remote_destination(destination):
        host, path = split_remote_destination(destination)
        root = _remote_quote(path)
        template = _remote_quote(str(Path(path) / ".partial-XXXXXXXX"))
        result = _ssh(host, f"mkdir -p -- {root} && mktemp -d -- {template}", capture=True)
        stage = result.stdout.strip()
        if (not Path(stage).name.startswith(".partial-") or
                (not path.startswith("~") and Path(stage).parent != Path(path))):
            raise RuntimeError("Unexpected remote staging directory")
        return f"{host}:{stage}"

    root = Path(destination)
    root.mkdir(parents=True, exist_ok=True)
    return tempfile.mkdtemp(prefix=".partial-", dir=root)


def publish_snapshot(staging: str, final: str):
    """Publish only a successful rsync; never overwrite another snapshot."""
    if is_remote_destination(final):
        host, path = split_remote_destination(final)
        stage_host, stage = split_remote_destination(staging)
        if stage_host != host:
            raise ValueError("Snapshot staging host mismatch")
        src, dst = _remote_quote(stage), _remote_quote(path)
        _ssh(host, f"test ! -e {dst} && test ! -L {dst} && mv -T -n -- {src} {dst} && test ! -e {src}")
        return

    target = Path(final)
    if target.exists() or target.is_symlink():
        raise FileExistsError(f"Snapshot already exists: {target}")
    Path(staging).rename(target)


def delete_snapshot(destination: str, snapshot: Path):
    # Recheck the name and parent before any destructive operation.
    root = Path(split_remote_destination(destination)[1] if is_remote_destination(destination) else destination)
    if snapshot.parent != root or not is_snapshot_name(snapshot.name):
        raise ValueError(f"Refusing to delete non-snapshot path: {snapshot}")
    if not is_remote_destination(destination):
        if snapshot.is_symlink():
            raise ValueError(f"Refusing to delete snapshot symlink: {snapshot}")
        shutil.rmtree(snapshot)
        return
    host, _ = split_remote_destination(destination)
    _ssh(host, f"rm -rf -- {_remote_quote(str(snapshot))}")


def cleanup_old_snapshots(destination: str, retention: int, validate=None):
    if type(retention) is not int or retention < 1:
        raise ValueError("retention must be a positive integer")
    snapshots = list_snapshots(destination)
    while len(snapshots) > retention:
        if validate is not None:
            validate()
        delete_snapshot(destination, snapshots.pop(0))
