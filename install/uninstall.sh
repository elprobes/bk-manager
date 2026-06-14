#!/usr/bin/env bash

set -euo pipefail

USER_MODE=false
PURGE=false

for arg in "$@"; do

    case "$arg" in

        --user)
            USER_MODE=true
            ;;

        --purge)
            PURGE=true
            ;;

        *)
            echo "Unknown option: $arg"
            exit 1
            ;;

    esac

done

if ! $USER_MODE && [ "$EUID" -ne 0 ]; then

    echo "Please run as root"
    exit 1

fi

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

echo
echo "Removing BK Manager..."
echo

echo "Stopping services..."

if $USER_MODE; then

    systemctl --user disable --now \
        bk-manager.timer \
        >/dev/null 2>&1 || true

    systemctl --user disable \
        bk-manager.service \
        >/dev/null 2>&1 || true

else

    systemctl disable --now \
        bk-manager.timer \
        >/dev/null 2>&1 || true

    systemctl disable \
        bk-manager.service \
        >/dev/null 2>&1 || true

fi

echo "Removing executable..."

rm -f \
    "$BIN_DIR/bk-manager"

echo "Removing systemd units..."

rm -f \
    "$SYSTEMD_DIR/bk-manager.service"

rm -f \
    "$SYSTEMD_DIR/bk-manager.timer"

echo "Removing state..."

rm -rf \
    "$STATE_DIR"

if $PURGE; then

    echo
    echo "WARNING"
    echo
    echo "This will permanently delete:"
    echo "  $CONFIG_DIR"
    echo

    read -rp \
        "Continue? [y/N] " \
        answer

    if [[ "$answer" =~ ^[Yy]$ ]]; then

        echo "Removing configuration..."

        rm -rf \
            "$CONFIG_DIR"

    else

        echo "Configuration preserved."

    fi

fi

echo "Reloading systemd..."

if $USER_MODE; then

    systemctl --user daemon-reload

else

    systemctl daemon-reload

fi

echo
echo "BK Manager successfully removed."

if ! $PURGE; then

    echo
    echo "Configuration preserved in:"
    echo "  $CONFIG_DIR"
fi

echo
