import subprocess
from pathlib import Path

from bkmanager.constants import RSYNC_ARGS
from bkmanager.models import Group
from bkmanager.state import save_group_state
from bkmanager.config import load_groups
from bkmanager.logger import (
        log_info,
        log_error
)
from bkmanager.scheduler import (
        should_run
)
from bkmanager.state import (
        load_group_state
)
from bkmanager.snapshots import (
        build_destination,
        build_link_dest,
        cleanup_old_snapshots,
        create_staging,
        publish_snapshot
)

from bkmanager.mounts import validate_destination


def out(message=""):
    print(message, flush=True)


def run_hook(
    name: str,
    command: str | None
):

    if not command:
        return

    out(
        f"Running {name}: {command}"
    )
    out()

    log_info(
        f"{name} started"
    )

    subprocess.run(
        command,
        shell=True,
        check=True
    )

    log_info(
        f"{name} completed"
    )

def build_rsync_command(job, destination, previous_snapshot=None, progress=False, dry_run=False):
    cmd = ["rsync", *RSYNC_ARGS]
    if progress:
        cmd.append("--info=progress2")
    if dry_run:
        # --mkpath allows previewing a new destination hierarchy without
        # creating it; requires rsync >= 3.2.3.
        cmd.extend(["--dry-run", "--itemize-changes", "--mkpath"])
    if previous_snapshot:
        # Both staging and final destinations are siblings of previous snapshots.
        cmd.append(f"--link-dest=../{Path(previous_snapshot).name}")
    cmd.extend(["--", f"{job.source.rstrip('/')}/", f"{destination.rstrip('/')}/"])
    return cmd


def dry_run_group(group: Group):
    out(f"Dry run: {group.id} (no hooks, backup writes or retention)")
    for job in group.jobs:
        if not job.enabled:
            continue
        validate_destination(job)
        previous = build_link_dest(job.destination) if job.retention is not None else None
        destination = build_destination(job)
        out(f"{job.id}: {job.source} -> {destination}")
        subprocess.run(
            build_rsync_command(job, destination, previous, dry_run=True),
            check=True,
        )


def run_job(job, progress: bool = False):
    # Validate before hooks, directory creation, rsync, publication and pruning.
    validate_destination(job)
    try:
        run_hook("pre-hook", job.pre_hook)
        validate_destination(job)
        previous = build_link_dest(job.destination) if job.retention is not None else None
        final = build_destination(job)
        destination = final
        if job.retention is not None:
            destination = create_staging(job.destination)
            out(f"Staging: {destination}")

        out(f"Running job: {job.id}")
        out(f"Source: {job.source}")
        out(f"Destination: {final}")
        log_info(f"Job {job.id} started")

        validate_destination(job)
        subprocess.run(
            build_rsync_command(job, destination, previous, progress),
            check=True,
        )
        validate_destination(job)
        if job.retention is not None:
            publish_snapshot(destination, final)

        run_hook("post-hook", job.post_hook)
        if job.retention is not None:
            validate_destination(job)
            cleanup_old_snapshots(
                job.destination, job.retention,
                validate=lambda: validate_destination(job),
            )

    except BaseException as exc:
        # Do not let a failed cleanup conceal the original failure.
        try:
            run_hook("finally-hook", job.finally_hook)
        except Exception as cleanup_error:
            exc.add_note(f"Finally hook failed: {cleanup_error}")
            log_error(f"Finally hook failed for {job.id}: {cleanup_error}")
        raise
    else:
        run_hook("finally-hook", job.finally_hook)

    out(f"Job {job.id} completed")
    log_info(f"Job {job.id} completed")


def run_group(
        group,
        progress: bool = False
):

    log_info(
        f"Group {group.id} started"
    )

    out()
    out(f"Running group: {group.id}")
    out()

    try:

        for job in group.jobs:

            if not job.enabled:
                continue

            run_job(
                    job,
                    progress=progress
            )

        out()
        out(
            f"Group {group.id} completed"
        )
        out()

        save_group_state(
            group.id,
            "success"
        )

        log_info(
           f"Group {group.id} completed"
        )

    except Exception as e:

        out()
        out(
            f"ERROR: {e}"
        )
        out()

        log_error(
            f"Group {group.id} failed: {e}"
        )

        save_group_state(
            group.id,
            "failed"
        )

        raise

def run_all_groups(
        progress: bool = False
):

    groups = load_groups()

    for group in groups:

        if not group.enabled:
            continue

        run_group(
                group,
                progress=progress
        )

def run_scheduled_groups(
        progress: bool = False
):

    groups = load_groups()

    for group in groups:

        state = load_group_state(
            group.id
        )

        if not should_run(
            group,
            state
        ):

            log_info(
                    f"Skipping {group.id}: already executed today"
            )

            continue

        run_group(
                group,
                progress=progress
        )

