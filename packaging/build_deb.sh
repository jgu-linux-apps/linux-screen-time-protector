#!/usr/bin/env bash
# Builds dist/linux-screen-time-protector_<version>_all.deb and copies it to
# ~/Pobrane/apki_claude/linux-screen-time-protector/ (never overwrites a package there).
# Usage: packaging/build_deb.sh                 (version below)
#        REVISION=2 packaging/build_deb.sh      → 0.0.4-2, a rebuilt test package
#        DIST_ONLY=1 packaging/build_deb.sh     → only dist/ (release asset), no copy
set -euo pipefail
cd "$(dirname "$0")/.."
PKG=linux-screen-time-protector
APP_ID=pl.jgu.LinuxScreenTimeProtector
UUID=linux-screen-time-protector@jgu
VERSION=0.0.4
DEBVER="$VERSION${REVISION:+-$REVISION}"
DEST="$HOME/Pobrane/apki_claude/$PKG"
OUT_NAME="${PKG}_${DEBVER}_all.deb"
if [ -z "${DIST_ONLY:-}" ] && [ -e "$DEST/$OUT_NAME" ]; then
    echo "$DEST/$OUT_NAME already exists; use REVISION=<n> for a new test package." >&2
    exit 1
fi

echo "== checks"
python3 -m py_compile src/main.py src/pin_manager.py src/theme_sync.py src/i18n.py
if command -v node >/dev/null; then node --check gnome-extension/extension.js; fi
glib-compile-schemas --strict --dry-run gnome-extension/schemas
desktop-file-validate data/$APP_ID.desktop
cmp -s src/pin_manager.py gnome-extension/pin-bridge/pin_manager.py \
    || { echo "pin-bridge/pin_manager.py differs from src/pin_manager.py" >&2; exit 1; }

ROOT=$(mktemp -d)
trap 'rm -rf "$ROOT"' EXIT
SHARE="$ROOT/usr/share"
EXT="$SHARE/gnome-shell/extensions/$UUID"
install -d "$ROOT/DEBIAN" "$ROOT/usr/bin" "$SHARE/$PKG" "$SHARE/applications" \
    "$SHARE/doc/$PKG" "$EXT/schemas" "$EXT/pin-bridge"
install -m 644 src/main.py src/pin_manager.py src/theme_sync.py src/i18n.py "$SHARE/$PKG/"
cat > "$ROOT/usr/bin/$PKG" <<SH
#!/bin/sh
exec python3 /usr/share/$PKG/main.py "\$@"
SH
chmod 755 "$ROOT/usr/bin/$PKG"
install -m 644 data/$APP_ID.desktop "$SHARE/applications/"
(cd data/icons && find hicolor -name '*.svg' | while read -r f; do
    install -D -m 644 "$f" "$SHARE/icons/$f"; done)
install -m 644 gnome-extension/extension.js gnome-extension/stylesheet.css "$EXT/"
install -D -m 644 gnome-extension/icons/linux-screen-time-protector-symbolic.svg \
    "$EXT/icons/linux-screen-time-protector-symbolic.svg"
sed "s/\"version\": 1,/\"version\": 1,\n  \"version-name\": \"$VERSION\",/" gnome-extension/metadata.json > "$EXT/metadata.json"
install -m 644 gnome-extension/schemas/*.gschema.xml "$EXT/schemas/"
glib-compile-schemas --strict --targetdir="$EXT/schemas" gnome-extension/schemas
install -m 644 gnome-extension/pin-bridge/pin_manager.py gnome-extension/pin-bridge/verify_pin.py "$EXT/pin-bridge/"
install -m 644 README.md "$SHARE/doc/$PKG/"
chmod -R u=rwX,go=rX "$SHARE"
chmod 755 "$ROOT" "$ROOT/usr" "$ROOT/usr/bin"
python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$EXT/metadata.json"

SIZE=$(du -sk "$ROOT/usr" | awk '{print $1}')
cat > "$ROOT/DEBIAN/control" <<CTL
Package: $PKG
Version: $DEBVER
Section: utils
Priority: optional
Architecture: all
Installed-Size: $SIZE
Maintainer: JGu <jaroslawguza83@gmail.com>
Homepage: https://github.com/jgu-linux-apps/$PKG
Depends: python3 (>= 3.12), python3-gi, gir1.2-glib-2.0, gir1.2-gtk-4.0, gir1.2-adw-1, libglib2.0-bin
Recommends: gnome-shell (>= 51)
Description: Linux Screen Time Protector – screen time control for GNOME
 A screen time timer that locks the GNOME screen when time is up, a window
 lock that keeps the focus on one chosen window, and a parent panel in
 GNOME Shell (Super+Shift+P) protected by a six-digit parent PIN.
 Aurora Light and Aurora Dark theme. Not a tamper-resistant parental
 control system.
CTL
cat > "$ROOT/DEBIAN/postinst" <<'SH'
#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
  command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -f /usr/share/icons/hicolor || true
  command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
fi
exit 0
SH
chmod 755 "$ROOT/DEBIAN/postinst"
mkdir -p dist
dpkg-deb --root-owner-group --build "$ROOT" "dist/$OUT_NAME" >/dev/null
if [ -n "${DIST_ONLY:-}" ]; then
    echo "dist/$OUT_NAME"
    exit 0
fi
mkdir -p "$DEST"
cp -n "dist/$OUT_NAME" "$DEST/$OUT_NAME"
echo "$DEST/$OUT_NAME"
