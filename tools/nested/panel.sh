#!/usr/bin/env bash
# Parent panel scenario, inside the private D-Bus session started by run.sh. Do not run directly.
set -uo pipefail
OUT=$1; ROOT=$2
UUID=linux-screen-time-protector@jgu
SCHEMA=org.gnome.shell.extensions.linux-screen-time-protector
GS="gsettings --schemadir $XDG_DATA_HOME/gnome-shell/extensions/$UUID/schemas"
export NO_AT_BRIDGE=1 GTK_A11Y=none LANG=pl_PL.UTF-8

gsettings set org.gnome.shell disable-user-extensions false
gsettings set org.gnome.shell enabled-extensions "['stp-test-helper@jgu', '$UUID']"
gsettings set org.gnome.desktop.interface color-scheme default
$GS set $SCHEMA theme light

gnome-shell --headless --virtual-monitor 1366x768 > "$OUT/shell.log" 2>&1 &
cleanup() { kill $(jobs -p) 2>/dev/null; wait 2>/dev/null; }
trap cleanup EXIT
for _ in $(seq 60); do
    gdbus introspect --session -d org.jgu.StpTest -o /org/jgu/StpTest >/dev/null 2>&1 && break
    sleep 0.5
done
ev() { gdbus call --session -d org.jgu.StpTest -o /org/jgu/StpTest -m org.jgu.StpTest.Eval "$1" | sed -e "s/^('//" -e "s/',)$//"; }
shot() { gdbus call --session -d org.jgu.StpTest -o /org/jgu/StpTest -m org.jgu.StpTest.Screenshot "$OUT/shots/$1.png" >/dev/null; echo "shot $1"; }
PTR='global._stpPointer ??= global.stage.context.get_backend().get_default_seat().create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE); const d = global._stpPointer; const t = GLib.get_monotonic_time();'
KB='global._stpKeyboard ??= global.stage.context.get_backend().get_default_seat().create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE); const k = global._stpKeyboard; const t = GLib.get_monotonic_time();'
move() { ev "$PTR d.notify_absolute_motion(t, $1, $2); return true" >/dev/null; sleep 0.3; }
click() {
    move "$1" "$2"
    ev "$PTR d.notify_button(t, Clutter.BUTTON_PRIMARY, Clutter.ButtonState.PRESSED); return true" >/dev/null; sleep 0.1
    ev "$PTR d.notify_button(t, Clutter.BUTTON_PRIMARY, Clutter.ButtonState.RELEASED); return true" >/dev/null; sleep 0.4
}
key() {
    ev "$KB k.notify_keyval(t, $1, Clutter.KeyState.PRESSED); return true" >/dev/null
    ev "$KB k.notify_keyval(t, $1, Clutter.KeyState.RELEASED); return true" >/dev/null; sleep 0.1
}
EXT="const e = Main.extensionManager.lookup('$UUID'); const x = e?.stateObj;"
at() { ev "$EXT const a = $1; const [px, py] = a.get_transformed_position(); const [w, h] = a.get_transformed_size(); return Math.round(px + w / 2) + ' ' + Math.round(py + h / 2)" | tr -d '"'; }
lockstate() { gdbus call --session -d org.gnome.Shell -o /org/gnome/Shell/Extensions/LinuxScreenTimeProtector -m org.gnome.Shell.Extensions.LinuxScreenTimeProtector.GetLockState; }
surface() { ev "$EXT const s = x._parentDialog?.contentLayout.get_parent(); return s ? s.get_style_class_name() : null"; }
type_pin() {
    for digit in $(grep -o . "$OUT/test-pin"); do key "Clutter.KEY_$digit"; done
    key Clutter.KEY_Return; sleep 3
}
open_panel() { ev "$EXT x._showParentPanel(); return true" >/dev/null; sleep 1.5; }

ev "Main.overview.hide(); return true" >/dev/null; sleep 1
USER_ICON="$XDG_DATA_HOME/icons/hicolor/scalable/apps/pl.jgu.LinuxScreenTimeProtector.svg"
ICONS="$OUT/sysdata/icons/hicolor/scalable/apps/pl.jgu.LinuxScreenTimeProtector"
icon_variant() { cmp -s "$USER_ICON" "$ICONS-dark.svg" && echo dark || { cmp -s "$USER_ICON" "$ICONS-light.svg" && echo light || echo none; }; }
echo "icon (system default style): $(icon_variant)"
gsettings set org.gnome.desktop.interface color-scheme prefer-dark; sleep 1
echo "icon (system prefer-dark): $(icon_variant)"
gsettings set org.gnome.desktop.interface color-scheme default; sleep 1
echo "icon (system default again): $(icon_variant)"
gsettings set org.gnome.shell favorite-apps "['pl.jgu.LinuxScreenTimeProtector.desktop', 'org.gnome.Calculator.desktop']"
ev "Main.overview.show(); return true" >/dev/null; sleep 2; shot 00a-dock-light-icon
gsettings set org.gnome.desktop.interface color-scheme prefer-dark; sleep 3; shot 00b-dock-dark-icon
echo "icon in dock after switch: $(icon_variant)"
gsettings set org.gnome.desktop.interface color-scheme default; sleep 2
ev "Main.overview.hide(); return true" >/dev/null; sleep 1
echo "extension: $(ev "$EXT return [e?.state, e?.error ? String(e.error) : null]")"

export WAYLAND_DISPLAY=$(ls "$XDG_RUNTIME_DIR" | grep -E '^wayland-[0-9]+$' | head -1)
GDK_BACKEND=wayland python3 "$ROOT/src/main.py" > "$OUT/app.log" 2>&1 &
APP_PID=$!
GDK_BACKEND=wayland gnome-calculator > /dev/null 2>&1 &
GDK_BACKEND=wayland gnome-text-editor --standalone > /dev/null 2>&1 &
sleep 8
echo "windows: $(ev "return global.get_window_actors().map(a => a.meta_window.title)")"
shot 00-desktop-app-light

# 1. PIN dialog (Aurora Light), PIN typed into the entry that has the initial focus
open_panel;                                       shot 01-pin-light
echo "pin dialog classes: $(surface)"
type_pin
echo "after PIN: $(surface)"
shot 02-panel-light

# 2. hover and select a tile
move $(at "x._parentPanelTiles[1].button"); sleep 0.3; shot 03-hover-light
click $(at "x._parentPanelTiles[0].button");      shot 04-selected-light
echo "checked: $(ev "$EXT return x._parentPanelTiles.map(t => [t.appName, t.button.checked])")"

# 3. lock the selected window
BTN='x._parentDialog.contentLayout.get_children()'
click $(at "$BTN.find(c => c.has_style_class_name('stp-actions')).get_child_at_index(0)")
echo "lock state: $(lockstate)";                  shot 05-locked-light

# 4. switch the theme with the panel open
click $(at "$BTN[0].get_last_child()")
echo "theme now: $($GS get $SCHEMA theme), classes: $(surface)"
shot 06-locked-dark
move $(at "x._parentPanelTiles[2].button"); sleep 0.3; shot 07-hover-dark

# 5. unlock, then close with Escape
click $(at "$BTN.find(c => c.has_style_class_name('stp-actions')).get_child_at_index(1)")
echo "lock state after unlock: $(lockstate)";     shot 08-unlocked-dark
key Clutter.KEY_Escape; sleep 1
echo "panel open after Escape: $(ev "$EXT return x._parentDialog !== null && x._parentDialog !== undefined")"
shot 09-app-dark

# 6. without the app: switch theme from the PIN dialog, restart the extension, check it is read back
kill $APP_PID; sleep 2
echo "app running: $(kill -0 $APP_PID 2>/dev/null && echo yes || echo no)"
open_panel
click $(at "$BTN[0].get_last_child()")
echo "theme after toggle without app: $($GS get $SCHEMA theme), classes: $(surface)"
shot 10-pin-light-noapp
key Clutter.KEY_Escape; sleep 1
gnome-extensions disable $UUID; sleep 1; gnome-extensions enable $UUID; sleep 2
$GS set $SCHEMA theme dark; sleep 0.5
gnome-extensions disable $UUID; sleep 1; gnome-extensions enable $UUID; sleep 2
open_panel
echo "after extension restart (stored dark): $(surface)"
shot 11-pin-dark-restart

# 7. wrong PIN message, then the right PIN; screen lock from the panel
for _ in 1 2 3 4 5 6; do key Clutter.KEY_9; done; key Clutter.KEY_Return; sleep 3
echo "wrong PIN message: $(ev "$EXT return x._parentDialog.contentLayout.get_last_child().text")"
shot 12-pin-wrong-dark
type_pin
echo "panel after right PIN: $(surface)"
shot 13-panel-dark-noapp
echo "screen locked before: $(ev "return Main.screenShield.locked")"
click $(at "$BTN.find(c => c.has_style_class_name('stp-screen-card')).get_last_child()"); sleep 3
echo "screen locked after: $(ev "return Main.screenShield.locked")"
shot 14-screen-locked

echo "== shell log (extension)"; grep -i -E "screen time|stp-|JS ERROR|TypeError|ReferenceError|stylesheet|Gjs-WARNING|St-WARNING" "$OUT/shell.log" | head -30
echo "== app log"; head -20 "$OUT/app.log"
