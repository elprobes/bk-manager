from pathlib import Path
import os

HOME = Path.home()

if os.geteuid() == 0:

    CONFIG_DIR = Path(
        "/etc/bk-manager"
    )

    STATE_DIR = Path(
        "/var/lib/bk-manager"
    )

else:

    CONFIG_DIR = (
        HOME
        / ".config"
        / "bk-manager"
    )

    STATE_DIR = (
        HOME
        / ".local"
        / "state"
        / "bk-manager"
    )

GROUPS_DIR = (
    CONFIG_DIR
    / "groups"
)

STATE_GROUPS_DIR = (
    STATE_DIR
    / "groups"
)

LOGS_DIR = (
    STATE_DIR
    / "logs"
)

LOCKFILE = (
    STATE_DIR
    / "bk-manager.lock"
)

RSYNC_ARGS = [
    "-aHAXS",
    "--delete",
]

