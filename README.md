# BK Manager


Rsync-based backup manager for Linux with snapshot retention and incremental backups.
Designed to stay simple, transparent and Unix-friendly.

> Status: Stable
> Version: 1.1.0
> Maintenance: As needed


## Features

* Multiple backup groups
* YAML configuration
* Rsync-based backups
* Local and remote destinations
* Optional pre-backup hooks
* Optional post-backup and finally hooks
* Optional local destination mount/UUID validation
* Staged snapshots and sparse-file preservation
* Snapshot retention
* Incremental snapshots using rsync `--link-dest`
* Local and remote retention support
* Group management commands (create, edit, delete)
* Progress reporting
* Optional Rofi/Yad frontend
* Persistent state tracking
* Logging
* Systemd scheduler
* Execution locking
* User mode installation
* System mode installation

---

## Installation

### System mode

Install for all users:

```bash
git clone <repository>
cd bk-manager

sudo ./install/install.sh
sudo systemctl enable --now bk-manager.timer
```

Configuration:

```text
/etc/bk-manager
```

State:

```text
/var/lib/bk-manager
```

---

### User mode

Install for the current user only:

```bash
git clone <repository>
cd bk-manager

./install/install.sh --user
systemctl --user enable --now bk-manager.timer
```

Configuration:

```text
~/.config/bk-manager
```

State:

```text
~/.local/state/bk-manager
```

### Uninstall

System mode:

```bash
sudo ./install/uninstall.sh
```

User mode:

```bash
./install/uninstall.sh --user
```

Remove configuration files too:

```bash
sudo ./install/uninstall.sh --purge
```

```bash
./install/uninstall.sh --user --purge
```

---

## Configuration

Groups are stored in:

System mode:

```text
/etc/bk-manager/groups
```

User mode:

```text
~/.config/bk-manager/groups
```

Example:

```yaml
id: mygroup

enabled: true

description: Backup all pictures

schedule:
  type: daily
  time: "03:00"

jobs:

  - id: mypictures

    enabled: true

    source: /home/user/Pictures

    destination: /backup/Pictures

    retention: 5
```

For a complete and fully documented configuration example, see:

[examples/group-example.yaml](examples/group-example.yaml)

---

## Hooks

Jobs can optionally execute commands before and after a backup.

Example:

```yaml
pre_hook: /usr/local/bin/backup-postgres.sh

post_hook: /usr/local/bin/notify-backup.sh
finally_hook: /usr/local/bin/restore-service-state.sh
```

### Hook behavior

* Hooks are executed synchronously.
* `pre_hook` runs before rsync starts.
* `post_hook` runs only after a successful rsync (and snapshot publication, if enabled).
* `finally_hook` runs once after an attempted job, including if its pre-hook,
  rsync, post-hook or retention fails. It is not run if the initial mount
  validation fails, because no preparation has been attempted.
* A failed hook fails the job. A finally-hook failure is reported without
  hiding an earlier failure.
* Use an idempotent finally hook to undo only the service-state changes made
  by your pre-hook. This is best-effort cleanup, not protection against
  SIGKILL, process termination outside Python, or power loss.
* Dry runs do not execute any hooks.

> ## **Security**
>
> Hooks are executed with the same privileges used to run BK Manager.
>
> When installed in system mode, hooks may run as root.
>
> Only trusted users should be allowed to modify BK Manager configuration files.

---

## Local destination protection

For a dedicated backup disk, configure both fields on each relevant job:

```yaml
destination_mountpoint: /backup
destination_uuid: "YOUR-FILESYSTEM-UUID"
```

Obtain the filesystem UUID with `findmnt --mountpoint /backup -o UUID`.
BK Manager checks the exact mountpoint, its UUID, and that the destination
resolves inside it and resides on that filesystem. Checks occur before
hooks/destination creation, before transfers, before publishing and before
pruning. A missing or mismatched mount fails the job instead of falling back
to the root disk. This applies to named/manual, scheduled and dry runs.
It is an optional local-only guard; existing YAML without these fields is
unchanged. Keep systemd mount checks if already configured. Validation cannot
prevent an administrator or hardware failure from changing a mount mid-transfer.

---

## Snapshot retention

A job can optionally define a retention value:

```yaml
retention: 5
```

When retention is enabled:

* Each transfer writes into a unique hidden `.partial-*` staging directory.
* A timestamped snapshot is published by renaming that directory only after
  rsync succeeds. Older snapshots are eligible for pruning only after a
  successful transfer and post-hook.
* Only timestamp-named directories are considered for retention/link-dest;
  unrelated folders, symlinks and staging directories are ignored.
* Failed/interrupted transfers may leave `.partial-*` folders occupying
  space. Inspect and remove them manually only when no backup is running.
* Existing timestamped snapshots remain eligible for incremental backups and
  retention: version 1.1 cannot retroactively attest that legacy copies were complete.
* Without retention, a job still mirrors directly into the configured
  destination (no staged snapshot).

Example:

```text
/backup/Pictures

├── 20260611-020000
├── 20260612-020000
├── 20260613-020000
├── 20260614-020000
└── 20260615-020000
```

---

## Incremental snapshots

Snapshots use:

```bash
rsync --link-dest
```

Unchanged files are stored as hard links between snapshots.

Advantages:

* Reduced disk usage
* Fast backups
* Full snapshot browsing
* Easy restore operations

Each snapshot appears as a complete backup even though only changed files consume additional space. The rsync options preserve permissions, hard links, ACLs, extended attributes and sparse files (`-aHAXS`).

---

## Remote destinations

BK Manager supports rsync over SSH.

Example:

```yaml
jobs:

  - id: mypictures

    enabled: true

    source: /home/user/Pictures

    destination: backup@server:/backup/Pictures

    retention: 7
```

SSH key authentication is recommended.

---

## Commands

List groups:

```bash
bk-manager list
```

Show group:

```bash
bk-manager show mygroup
```

Show status:

```bash
bk-manager status
```

Show logs:

```bash
bk-manager logs
```

Create a group:

```bash
bk-manager create mygroup
```

Edit a group:

```bash
bk-manager edit mygroup
```

Delete a group:

```bash
bk-manager delete mygroup
```

Force delete a group:

```bash
bk-manager delete mygroup --force
```

Run a group:

```bash
bk-manager run mygroup
```

Run all groups:

```bash
bk-manager run --all
```

Run scheduled groups:

```bash
bk-manager run --scheduled
```

Dry run (one named group):

```bash
bk-manager run mygroup --dry-run
```

Runs rsync with `--dry-run --itemize-changes --mkpath` (rsync 3.2.3 or later).
It validates configured mounts but does not execute hooks, create backup
directories, publish snapshots, prune retention or update group run state.
A source produced by a pre-hook must already exist for the preview.
Combining `--dry-run` with `--all` or `--scheduled` is rejected.

Show progress:

```bash
bk-manager run mygroup --progress
```

---

## Command execution

When installed in system mode, BK Manager should be executed with sudo:

```bash
sudo bk-manager list
sudo bk-manager run mygroup
```

When installed in user mode:

```bash
bk-manager list
bk-manager run mygroup
```

BK Manager will automatically suggest the correct command when a system installation is detected.

---

## Rofi frontend

An optional Rofi/Yad frontend is provided.

Features:

* Run all groups
* Run a specific group
* View status
* View logs
* Create groups
* Edit groups
* Delete groups
* Live backup progress
* Progress output can be displayed in a terminal or piped to graphical tools such as Yad.
* Invalid group configuration files are automatically skipped.

Example:

```bash
scripts/bk-manager-rofi
```

---

## Scheduler

BK Manager uses a systemd timer that executes:

```bash
bk-manager run --scheduled
```

every 5 minutes.

The scheduler decides whether a group must be executed according to its configured schedule.

---

### System mode

Stop scheduler:

```bash
sudo systemctl stop bk-manager.timer
```

Start scheduler:

```bash
sudo systemctl start bk-manager.timer
```

Disable scheduler:

```bash
sudo systemctl disable bk-manager.timer
```

Enable scheduler:

```bash
sudo systemctl enable bk-manager.timer
```

Run scheduled jobs immediately:

```bash
sudo systemctl start bk-manager.service
```

View timer status:

```bash
sudo systemctl status bk-manager.timer
```

---

### User mode

Stop scheduler:

```bash
systemctl --user stop bk-manager.timer
```

Start scheduler:

```bash
systemctl --user start bk-manager.timer
```

Disable scheduler:

```bash
systemctl --user disable bk-manager.timer
```

Enable scheduler:

```bash
systemctl --user enable bk-manager.timer
```

Run scheduled jobs immediately:

```bash
systemctl --user start bk-manager.service
```

View timer status:

```bash
systemctl --user status bk-manager.timer
```

---

## Notes

* Local and remote backups support snapshot retention.
* Remote destinations require SSH access.
* Passwordless SSH authentication is strongly recommended.
* Retention cleanup is performed automatically after successful backups.
* Incremental snapshots require the destination filesystem to support hard links.

---

## License

MIT


## Tests

Run the regression tests locally:

```bash
python -m unittest discover -s tests -v
```

The rsync integration test runs on temporary directories if rsync is
installed; otherwise it is skipped. The remote staging shell commands are
tested locally, not against a live SSH server. Test a new remote destination
with a disposable data set before relying on it.
