import subprocess
import sys
import os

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
        cleanup_old_snapshots
)

def out(
    message=""
):

    try:

        print(
            message,
            flush=True
        )

    except BrokenPipeError:

        try:
            sys.stdout.close()
        except Exception:
            pass

        sys.exit(0)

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

def dry_run_group(group: Group):

    print()
    print(f"Group: {group.id}")
    print()

    print("Would run:")
    print()

    for job in group.jobs:

        if not job.enabled:
            continue

        print(job.id)
        print()

        print("  source:")
        print(f"    {job.source}")
        print()

        print("  destination:")
        print(f"    {job.destination}")
        print()

def run_job(
        job,
        progress: bool = False
):

    run_hook(
        "pre-hook",
        job.pre_hook
    )

    previous_snapshot = None

    if job.retention is not None:

        previous_snapshot = (
            build_link_dest(
                job.destination
            )
        )

    destination = build_destination(
        job
    )

    out()
    out(f"Running job: {job.id}")
    out()

    out(f"Source:      {job.source}")
    out(f"Destination: {destination}")
    out()

    cmd = [
        "rsync",
        *RSYNC_ARGS,
    ]

    if progress:
        cmd.append(
            "--info=progress2"
        )

    if previous_snapshot:

        cmd.append(
            f"--link-dest={previous_snapshot}"
        )

    cmd.extend([
        f"{job.source}/",
        f"{destination}/",
    ])

    log_info(
        f"Job {job.id} started"
    )

    out(
        "Starting rsync..."
    )
    out()

    subprocess.run(
        cmd,
        check=True
    )

    out()
    out(
        f"Job {job.id} completed"
    )
    out()

    if job.retention is not None:

        cleanup_old_snapshots(
            job.destination,
            job.retention
        )

    run_hook(
        "post-hook",
        job.post_hook
    )

    log_info(
        f"Job {job.id} completed"
    )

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
