# BK Manager

Simple rsync-based backup manager for Linux.

## Features

* Multiple backup groups
* YAML configuration
* Local and remote (SSH) destinations
* Rsync-based incremental backups
* Persistent state tracking
* Logging
* Execution locking
* Systemd scheduler
* User and system installation modes
* Optional Rofi/Yad frontend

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
id: servizi

enabled: true

description: Backup servizi

schedule:
  type: daily
  time: "03:00"

jobs:

  - id: containers

    enabled: true

    source: /srv/containers

    destination: /backup/srv-containers
```

---

## Remote destinations

BK Manager supports rsync over SSH.

Example:

```yaml
jobs:

  - id: projects

    enabled: true

    source: /home/user/projects

    destination: backup@server:/backup/projects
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
bk-manager show servizi
```

Show status:

```bash
bk-manager status
```

Show logs:

```bash
bk-manager logs
```

Run a group:

```bash
bk-manager run servizi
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
bk-manager run servizi --dry-run
```

---

## Scheduler

BK Manager uses a systemd timer that executes:

```bash
bk-manager run --scheduled
```

every 5 minutes.

The scheduler decides whether a group must be executed according to its configured schedule.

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

---

## License

MIT
