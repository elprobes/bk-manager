import argparse
import os
import subprocess
from pathlib import Path

from datetime import datetime

from bkmanager import __version__

from bkmanager.config import (
        load_groups,
        load_group_by_id
)
from bkmanager.backup import (
        dry_run_group,
        run_group,
        run_all_groups,
        run_scheduled_groups
)
from bkmanager.lock import (
        acquire_lock
)
from bkmanager.state import (
        ensure_state_dirs,
        load_group_state
)
from bkmanager.logger import (
        read_today_logs,
        log_info
)
from bkmanager.constants import (
        GROUPS_DIR
)

def system_install_detected():

    return Path(
        "/etc/bk-manager/groups"
    ).exists()

def print_system_hint(
    command: str
):

    print(
        "No user groups found."
    )

    print()

    print(
        "A system installation "
        "was detected."
    )

    print()

    print(
        "Try:"
    )

    print()

    print(
        f"  sudo bk-manager {command}"
    )

def cmd_list():

    groups = load_groups()

    if not groups:

        if system_install_detected():

            print_system_hint(
                "list"
            )

            return

        print(
            "No groups configured."
        )

        return

    for group in groups:
        print(group.id)


def cmd_show(group_id: str):

    try:

        group = load_group_by_id(
            group_id
        )

    except FileNotFoundError:

        if system_install_detected():

            print_system_hint(
                f"show {group_id}"
            )

            return

        raise

    print(f"Group: {group.id}")
    print()

    print(f"Enabled: {group.enabled}")
    print()

    print("Description:")
    print(group.description)
    print()

    print("Schedule:")
    print(
        f"  {group.schedule.type} "
        f"{group.schedule.time}"
    )

    if group.schedule.day:
        print(
            f"  day: {group.schedule.day}"
        )

    print()

    print("Jobs:")
    print()

    for job in group.jobs:

        print(f"  {job.id}")

        print(
            f"    enabled: {job.enabled}"
        )

        print(
            f"    source: {job.source}"
        )

        print(
            f"    destination: {job.destination}"
        )

        if job.retention is not None:

            print(
                f"    retention: {job.retention}"
            )

        if job.pre_hook:
            print(
                f"    pre_hook: {job.pre_hook}"
            )

        if job.post_hook:
            print(
                f"    post_hook: {job.post_hook}"
            )

        if job.finally_hook:
            print(f"    finally_hook: {job.finally_hook}")
        if job.destination_mountpoint is not None:
            print(f"    destination_mountpoint: {job.destination_mountpoint}")
            print(f"    destination_uuid: {job.destination_uuid}")

        print()

def cmd_status():

    groups = load_groups()

    if not groups:

        if system_install_detected():

            print_system_hint(
                "status"
            )

            return

        print(
            "No groups configured."
        )

        return

    print()

    print(
        f"{'GROUP':<15}"
        f"{'STATUS':<12}"
        f"{'LAST RUN'}"
    )

    print()

    for group in groups:

        state = load_group_state(
            group.id
        )

        if state is None:

            status = "• never"
            last_run = "-"

        else:

            result = state.get(
                "last_result",
                "-"
            )

            if result == "success":

                status = "✓ success"

            elif result == "failed":

                status = "✗ failed"

            elif result == "never":

                status = "• never"

            else:

                status = result

            last_run = state.get(
                "last_run"
            )

            if last_run:

                last_run = (
                    datetime
                    .fromisoformat(last_run)
                    .strftime("%Y-%m-%d %H:%M")
                )

            else:

                last_run = "-"

        print(
            f"{group.id:<15}"
            f"{status:<12}"
            f"{last_run}"
        )

def cmd_logs():

    for line in read_today_logs():

        print(
            line,
            end=""
        )

def cmd_create(
    group_id: str
):

    path = (
        GROUPS_DIR /
        f"{group_id}.yaml"
    )

    if path.exists():

        print(
            f"Group '{group_id}' already exists"
        )

        return

    path.write_text(
    f"""id: {group_id}

enabled: true

description:

schedule:
  type: daily
  time: "02:00"

jobs: []
"""
    )

    cmd_edit(
        group_id
    )

def cmd_edit(
    group_id: str
):

    path = (
        GROUPS_DIR /
        f"{group_id}.yaml"
    )

    if not path.exists():

        if system_install_detected():

            print_system_hint(
                f"edit {group_id}"
            )

            return

        print(
            f"Group '{group_id}' not found"
        )

        return

    editor = os.environ.get(
        "EDITOR",
        "nano"
    )

    subprocess.run(
        [
            editor,
            str(path)
        ]
    )

def cmd_delete(
    group_id: str,
    force: bool = False
):

    path = (
        GROUPS_DIR /
        f"{group_id}.yaml"
    )

    if not path.exists():

        if system_install_detected():

            print_system_hint(
                f"delete {group_id}"
            )

            return

        print(
            f"Group '{group_id}' not found"
        )

        return

    if not force:

        answer = input(
            f"Delete group "
            f"'{group_id}'? [y/N] "
        )

        if answer.lower() != "y":

            print(
                "Cancelled"
            )

            return

    path.unlink()

    print(
        f"Group '{group_id}' deleted"
    )

def main():

    ensure_state_dirs()

    parser = argparse.ArgumentParser(
        prog="bk-manager"
    )

    parser.add_argument("--version", action="version", version=__version__)

    subparsers = parser.add_subparsers(
        dest="command"
    )

    subparsers.add_parser("list")
    subparsers.add_parser("status")
    subparsers.add_parser("logs")

    create_parser = subparsers.add_parser(
        "create"
    )

    create_parser.add_argument(
        "group"
    )

    edit_parser = subparsers.add_parser(
        "edit"
    )

    edit_parser.add_argument(
        "group"
    )

    delete_parser = subparsers.add_parser(
        "delete"
    )

    delete_parser.add_argument(
        "group"
    )

    delete_parser.add_argument(
        "--force",
        action="store_true"
    )

    show_parser = subparsers.add_parser(
        "show"
    )

    show_parser.add_argument(
        "group"
    )

    run_parser = subparsers.add_parser(
        "run"
    )

    run_parser.add_argument(
        "group",
        nargs="?"
    )

    run_parser.add_argument(
        "--all",
        action="store_true"
    )

    run_parser.add_argument(
        "--scheduled",
        action="store_true"
    )

    run_parser.add_argument(
        "--dry-run",
        action="store_true"
    )

    run_parser.add_argument(
        "--progress",
        action="store_true"
    )

    args = parser.parse_args()


    if args.command == "list":
        cmd_list()
        return

    if args.command == "show":
        cmd_show(args.group)
        return

    if args.command == "create":

        cmd_create(
            args.group
        )

        return

    if args.command == "edit":

        cmd_edit(
            args.group
        )

        return

    if args.command == "delete":

        cmd_delete(
            args.group,
            force=args.force
        )

        return

    if args.command == "status":
        cmd_status()
        return

    if args.command == "logs":
        cmd_logs()
        return

    if args.command == "run":

        if args.dry_run and (args.all or args.scheduled or not args.group):
            run_parser.error("--dry-run requires exactly one named group")

        lock_file = acquire_lock()

        if lock_file is None:
            log_info(
                "Execution skipped: another instance is running"
            )

            print(
                "Another bk-manager "
                "instance is already running"
            )
            return

        log_info(
            "Acquired execution lock"
        )

        if args.all:

            run_all_groups(progress=args.progress)
            return

        if args.scheduled:
            run_scheduled_groups(progress=args.progress)
            return

        if not args.group:

            print(
                "Specify a group "
                "or use --all"
            )
            return

        try:

            group = load_group_by_id(
                args.group
            )

        except FileNotFoundError:

            if system_install_detected():

                print_system_hint(
                    f"run {args.group}"
                )

                return

            raise

        if args.dry_run:

            dry_run_group(group)
            return

        run_group(group, progress=args.progress)
        return

    parser.print_help()

