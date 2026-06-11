#!/usr/bin/env bash

set -euo pipefail

if [ "$EUID" -ne 0 ]; then
    echo "Please run as root"
    exit 1
fi

PROJECT_DIR="$(
    cd "$(dirname "$0")/.." &&
        pwd
)"

echo "Installing BK Manager..."
echo

echo "Installing executable..."
ln -sf \
    "$PROJECT_DIR/bk-manager" \
    /usr/local/bin/bk-manager

echo "Creating configuration directories..."
mkdir -p /etc/bk-manager/groups

echo "Creating state directories..."
mkdir -p /var/lib/bk-manager/groups
mkdir -p /var/lib/bk-manager/logs

echo "Installing systemd units..."
install -m 644 \
    "$PROJECT_DIR/install/bk-manager.service" \
    /etc/systemd/system/bk-manager.service

install -m 644 \
    "$PROJECT_DIR/install/bk-manager.timer" \
    /etc/systemd/system/bk-manager.timer

echo "Reloading systemd..."
systemctl daemon-reload

echo
echo "Installation completed."
echo
echo "Enable timer with:"
echo "  systemctl enable --now bk-manager.timer"
