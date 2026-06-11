#!/usr/bin/env bash

set -euo pipefail

USER_MODE=false

if [ "${1:-}" = "--user" ]; then
    USER_MODE=true
fi

if ! $USER_MODE && [ "$EUID" -ne 0 ]; then
    echo "Please run as root"
    exit 1
fi

PROJECT_DIR="$(
    cd "$(dirname "$0")/.." &&
        pwd
)"

if $USER_MODE; then

    BIN_DIR="$HOME/.local/bin"

    CONFIG_DIR="$HOME/.config/bk-manager"

    STATE_DIR="$HOME/.local/state/bk-manager"

    SYSTEMD_DIR="$HOME/.config/systemd/user"

else

    BIN_DIR="/usr/local/bin"

    CONFIG_DIR="/etc/bk-manager"

    STATE_DIR="/var/lib/bk-manager"

    SYSTEMD_DIR="/etc/systemd/system"

fi

echo "Installing BK Manager..."
echo

echo "Installing executable..."
mkdir -p "$BIN_DIR"

ln -sf \
    "$PROJECT_DIR/bk-manager" \
    "$BIN_DIR/bk-manager"

echo "Creating configuration directories..."
mkdir -p \
    "$CONFIG_DIR/groups"

echo "Creating state directories..."
mkdir -p "$STATE_DIR/groups"
mkdir -p "$STATE_DIR/logs"

echo "Installing systemd units..."
mkdir -p "$SYSTEMD_DIR"

if $USER_MODE; then

    SERVICE_FILE="bk-manager-user.service"

else

    SERVICE_FILE="bk-manager.service"

fi

install -m 644 \
    "$PROJECT_DIR/install/$SERVICE_FILE" \
    "$SYSTEMD_DIR/bk-manager.service"

install -m 644 \
    "$PROJECT_DIR/install/bk-manager.timer" \
    "$SYSTEMD_DIR/bk-manager.timer"

echo "Reloading systemd..."
if $USER_MODE; then

    systemctl --user daemon-reload

else

    systemctl daemon-reload

fi

echo
echo "Installation completed."
echo
echo "Enable timer with:"

if $USER_MODE; then

    echo \
      "  systemctl --user enable --now bk-manager.timer"

else

    echo \
      "  systemctl enable --now bk-manager.timer"

fi
