#!/usr/bin/env bash
# Runs the parent panel in a headless, nested GNOME Shell that cannot touch the real session:
#  - its own D-Bus session bus (dbus-run-session);
#  - its own config/data/cache dirs, so GSettings and the parent PIN stay in the test folder;
#  - a memory-capped systemd scope (2 GB, no swap), started only with >= 4 GB available.
# Usage: tools/nested/run.sh OUTDIR        Screenshots land in OUTDIR/shots.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
OUT=${1:?output dir}
AVAIL_KB=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
if [ "$AVAIL_KB" -lt $((4 * 1024 * 1024)) ]; then
    echo "Only $((AVAIL_KB / 1024)) MB available, need 4096 MB. Not starting." >&2
    exit 2
fi
rm -rf "$OUT"
mkdir -p "$OUT"/{config,data,cache,state,shots}
OUT=$(cd "$OUT" && pwd)
RUNTIME=$(mktemp -d "/run/user/$(id -u)/stp-test.XXXXXX")   # Wayland socket path must stay short
chmod 700 "$RUNTIME"
EXT_DIR="$OUT/data/gnome-shell/extensions"
mkdir -p "$EXT_DIR"
cp -r "$HERE/stp-test-helper@jgu" "$EXT_DIR/"
mkdir -p "$EXT_DIR/linux-screen-time-protector@jgu"
cp -r "$ROOT/gnome-extension/"{extension.js,metadata.json,stylesheet.css,schemas,pin-bridge,icons} \
    "$EXT_DIR/linux-screen-time-protector@jgu/"
rm -rf "$EXT_DIR/linux-screen-time-protector@jgu/pin-bridge/__pycache__"
# the app icons as the .deb installs them, in a test system data dir
mkdir -p "$OUT/sysdata/icons"
cp -r "$ROOT/data/icons/hicolor" "$OUT/sysdata/icons/"
mkdir -p "$OUT/sysdata/applications"
sed "s|^Exec=.*|Exec=python3 $ROOT/src/main.py|" "$ROOT/data/pl.jgu.LinuxScreenTimeProtector.desktop" \
    > "$OUT/sysdata/applications/pl.jgu.LinuxScreenTimeProtector.desktop"
# a random test PIN, only for this test folder
python3 -c 'import secrets; print("".join(secrets.choice("0123456789") for _ in range(6)))' > "$OUT/test-pin"
XDG_CONFIG_HOME="$OUT/config" PYTHONPATH="$ROOT/src" python3 -c \
    'import sys; from pin_manager import PinManager; p = open(sys.argv[1]).read().strip(); PinManager().set_pin(p, p)' \
    "$OUT/test-pin"
trap 'for _ in 1 2 3 4 5; do rm -rf "$RUNTIME" 2>/dev/null && break; sleep 1; done' EXIT
systemd-run --user --scope --quiet -p MemoryMax=2G -p MemorySwapMax=0 \
    env -u WAYLAND_DISPLAY -u DISPLAY \
    XDG_CONFIG_HOME="$OUT/config" XDG_DATA_HOME="$OUT/data" XDG_CACHE_HOME="$OUT/cache" \
    XDG_STATE_HOME="$OUT/state" XDG_RUNTIME_DIR="$RUNTIME" \
    XDG_DATA_DIRS="$OUT/sysdata:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}" \
    dbus-run-session -- bash "$HERE/${SCENARIO:-panel}.sh" "$OUT" "$ROOT"
