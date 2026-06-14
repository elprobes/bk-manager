# BK Manager


Rsync-based backup manager for Linux with snapshot retention and incremental backups.
Designed to stay simple, transparent and Unix-friendly.

> Status: Stable
> Version: 1.0.0
> Maintenance: As needed


## Features

* Multiple backup groups
* YAML configuration
* Rsync-based backups
* Local and remote destinations
* Optional pre-backup hooks
* Optional post-backup hooks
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
```

### Hook behavior

* Hooks are executed synchronously.
* `pre_hook` runs before rsync starts.
* `post_hook` runs after the backup completes.
* If a hook returns a non-zero exit code, the corresponding job is aborted.

> ## **Security**
>
> Hooks are executed with the same privileges used to run BK Manager.
>
> When installed in system mode, hooks may run as root.
>
> Only trusted users should be allowed to modify BK Manager configuration files.

---

## Snapshot retention

A job can optionally define a retention value:

```yaml
retention: 5
```

When retention is enabled:

* Every backup creates a timestamped snapshot.
* Only the newest N snapshots are kept.
* Older snapshots are automatically removed.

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

Each snapshot appears as a complete backup even though only changed files consume additional space.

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

Dry run:

```bash
bk-manager run mygroup --dry-run
```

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
