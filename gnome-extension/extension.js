import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as ModalDialog from 'resource:///org/gnome/shell/ui/modalDialog.js';

import { Extension } from
    'resource:///org/gnome/shell/extensions/extension.js';

const OBJECT_PATH =
    '/org/gnome/Shell/Extensions/LinuxScreenTimeProtector';

const DBUS_INTERFACE = `
<node>
  <interface name="org.gnome.Shell.Extensions.LinuxScreenTimeProtector">

    <method name="GetFocusedWindow">
      <arg type="s" direction="out" name="window"/>
    </method>

    <method name="ListWindows">
      <arg type="s" direction="out" name="windows"/>
    </method>

    <method name="LockWindow">
      <arg type="s" direction="in" name="token"/>
      <arg type="u" direction="in" name="window_id"/>
    </method>

    <method name="UnlockWindow">
      <arg type="s" direction="in" name="token"/>
    </method>

    <method name="GetLockState">
      <arg type="s" direction="out" name="state"/>
    </method>

    <signal name="FocusedWindowChanged">
      <arg type="s" name="window"/>
    </signal>

  </interface>
</node>`;

export default class LinuxScreenTimeProtectorExtension
    extends Extension {

    enable() {
        this._lockedWindow = null;
        this._lockToken = null;
        this._restoreSource = 0;
        this._lockWindowSignalId = 0;

        this._dbus = Gio.DBusExportedObject.wrapJSObject(
            DBUS_INTERFACE,
            this
        );

        this._dbus.export(Gio.DBus.session, OBJECT_PATH);

        this._settings = this.getSettings();
        Main.wm.addKeybinding(
            'unlock-shortcut',
            this._settings,
            Meta.KeyBindingFlags.NONE,
            Shell.ActionMode.NORMAL,
            () => this._showParentPanel()
        );

        this._focusSignalId = global.display.connect(
            'notify::focus-window',
            () => this._onFocusChanged()
        );

        console.log(
            '[Linux Screen Time Protector] Extension enabled'
        );
    }

    disable() {
        Main.wm.removeKeybinding('unlock-shortcut');

        if (this._parentDialog) {
            this._parentDialog.close();
            this._parentDialog = null;
        }

        this._clearLock();

        if (this._focusSignalId) {
            global.display.disconnect(this._focusSignalId);
            this._focusSignalId = 0;
        }

        if (this._dbus) {
            this._dbus.unexport();
            this._dbus = null;
        }

        console.log(
            '[Linux Screen Time Protector] Extension disabled'
        );
    }

    _showParentPanel() {
        if (this._parentDialog) {
            this._parentDialog.open(global.get_current_time());
            return;
        }

        const dialog = new ModalDialog.ModalDialog({
            styleClass: 'screen-time-protector-parent-dialog',
            destroyOnClose: true
        });

        const title = new St.Label({
            text: 'Panel rodzica',
            style_class: 'title-2'
        });

        const description = new St.Label({
            text: 'Wprowadź sześciocyfrowy PIN rodzica.',
            style_class: 'screen-time-protector-description'
        });

        const pinEntry = new St.PasswordEntry({
            hint_text: '6-cyfrowy PIN',
            can_focus: true,
            show_peek_icon: false
        });

        const status = new St.Label({
            text: '',
            style_class: 'screen-time-protector-description'
        });

        dialog.contentLayout.add_child(title);
        dialog.contentLayout.add_child(description);
        dialog.contentLayout.add_child(pinEntry);
        dialog.contentLayout.add_child(status);

        dialog.addButton({
            label: 'Zatwierdź PIN',
            isDefault: true,
            action: () => this._verifyParentPin(
                pinEntry,
                status,
                dialog
            )
        });

        dialog.addButton({
            label: 'Anuluj',
            action: () => dialog.close()
        });

        this._parentDialog = dialog;

        dialog.connect('closed', () => {
            if (this._parentDialog === dialog)
                this._parentDialog = null;
        });

        dialog.open(global.get_current_time());
    }

    _verifyParentPin(pinEntry, status, dialog) {
        const pin = pinEntry.get_text();

        if (!/^[0-9]{6}$/.test(pin)) {
            status.set_text('Wprowadź dokładnie 6 cyfr.');
            return;
        }

        if (this._pinVerificationRunning)
            return;

        this._pinVerificationRunning = true;
        status.set_text('Weryfikacja PIN-u...');

        const helper = GLib.build_filenamev([
            this.path,
            'pin-bridge',
            'verify_pin.py'
        ]);

        try {
            const process = Gio.Subprocess.new(
                [
                    GLib.find_program_in_path('python3') ?? 'python3',
                    helper
                ],
                Gio.SubprocessFlags.STDIN_PIPE |
                Gio.SubprocessFlags.STDOUT_PIPE |
                Gio.SubprocessFlags.STDERR_PIPE
            );

            process.communicate_utf8_async(
                JSON.stringify({pin: pin}),
                null,
                (proc, result) => {
                    this._pinVerificationRunning = false;

                    try {
                        const [, stdout] =
                            proc.communicate_utf8_finish(result);

                        const response = JSON.parse(stdout || '{}');

                        if (!response.configured) {
                            status.set_text(
                                'PIN nie jest skonfigurowany. Ustaw go w aplikacji.'
                            );
                            return;
                        }

                        if (!response.verified) {
                            status.set_text(
                                response.error || 'Nieprawidłowy PIN.'
                            );
                            pinEntry.set_text('');
                            return;
                        }

                        console.log(
                            '[Linux Screen Time Protector] Parent PIN accepted'
                        );

                        dialog.close();

                        // Poczekaj na zamknięcie dialogu PIN-u.
                        // Następnie otwórz właściwy panel rodzica.
                        GLib.idle_add(GLib.PRIORITY_DEFAULT, () => {
                            this._showAuthenticatedParentPanel();
                            return GLib.SOURCE_REMOVE;
                        });

                    } catch (error) {
                        status.set_text(
                            `Błąd weryfikacji: ${error.message}`
                        );
                    }
                }
            );

        } catch (error) {
            this._pinVerificationRunning = false;
            status.set_text(
                `Nie można uruchomić weryfikacji: ${error.message}`
            );
        }
    }

    _showAuthenticatedParentPanel() {
        const dialog = new ModalDialog.ModalDialog({
            styleClass: 'screen-time-protector-parent-dialog',
            destroyOnClose: true
        });

        const title = new St.Label({
            text: 'Panel rodzica',
            style_class: 'title-2'
        });

        const description = new St.Label({
            text: 'Zarządzaj blokadami aplikacji i ekranu.',
            style_class: 'screen-time-protector-description'
        });

        const lockStatus = new St.Label({
            text: '',
            style_class: 'screen-time-protector-description'
        });

        const selectionStatus = new St.Label({
            text: 'Wybierz okno z listy:',
            style_class: 'screen-time-protector-description'
        });

        const windowRows = [];

        const windows = global.display.list_all_windows()
            .filter(window =>
                !window.is_override_redirect() &&
                window.get_window_type() === Meta.WindowType.NORMAL
            );

        const focusedWindow = global.display.focus_window;
        this._parentSelectedWindowId = windows.some(
            window => window === focusedWindow
        ) ? focusedWindow.get_id() : null;

        if (windows.length === 0) {
            windowRows.push(new St.Label({
                text: 'Nie znaleziono otwartych okien.',
                style_class: 'screen-time-protector-description'
            }));
        }

        for (const window of windows) {
            const windowId = window.get_id();
            const windowTitle = window.get_title() || 'Okno bez tytułu';
            const wmClass = window.get_wm_class() || '';

            const row = new St.Button({
                style_class: 'screen-time-protector-window-row',
                can_focus: true,
                x_expand: true
            });

            row.set_child(new St.Label({
                text: wmClass
                    ? `${windowTitle} (${wmClass})`
                    : windowTitle,
                x_expand: true,
                style_class: 'screen-time-protector-description'
            }));

            row.connect('clicked', () => {
                this._parentSelectedWindowId = windowId;
                selectionStatus.set_text(
                    `Wybrane okno: ${windowTitle}`
                );
            });

            windowRows.push(row);
        }

        dialog.contentLayout.add_child(title);
        dialog.contentLayout.add_child(description);
        dialog.contentLayout.add_child(lockStatus);
        dialog.contentLayout.add_child(selectionStatus);

        for (const row of windowRows)
            dialog.contentLayout.add_child(row);

        const refreshStatus = () => {
            if (this._lockedWindow) {
                lockStatus.set_text(
                    `Aktywna blokada: ${this._lockedWindow.get_title() || 'wybrane okno'}`
                );
            } else {
                lockStatus.set_text('Brak aktywnej blokady okna.');
            }
        };

        refreshStatus();

        dialog.addButton({
            label: 'Zablokuj wybrane okno',
            action: () => {
                if (this._parentSelectedWindowId === null) {
                    selectionStatus.set_text(
                        'Najpierw wybierz okno z listy.'
                    );
                    return;
                }

                try {
                    const token = GLib.uuid_string_random();
                    this.LockWindow(
                        token,
                        this._parentSelectedWindowId
                    );

                    refreshStatus();
                    selectionStatus.set_text(
                        'Wybrane okno zostało zablokowane.'
                    );
                } catch (error) {
                    selectionStatus.set_text(
                        `Nie można zablokować okna: ${error.message}`
                    );
                }
            }
        });

        dialog.addButton({
            label: 'Odblokuj okno',
            action: () => {
                if (!this._lockedWindow) {
                    lockStatus.set_text('Nie ma aktywnej blokady.');
                    return;
                }

                this._clearLock();
                refreshStatus();
                selectionStatus.set_text('Blokada okna została zdjęta.');
            }
        });

        dialog.addButton({
            label: 'Zablokuj cały ekran',
            action: () => {
                dialog.close();

                try {
                    Main.screenShield.lock(true);
                } catch (error) {
                    console.error(
                        `[Linux Screen Time Protector] Screen lock failed: ${error.message}`
                    );
                }
            }
        });

        dialog.addButton({
            label: 'Zamknij',
            action: () => dialog.close()
        });

        this._parentDialog = dialog;

        dialog.connect('closed', () => {
            if (this._parentDialog === dialog)
                this._parentDialog = null;
        });

        dialog.open(global.get_current_time());
    }

    GetFocusedWindow() {
        return this._getFocusedWindowJson();
    }

    ListWindows() {
        const windows = global.display.list_all_windows();

        const result = windows
            .filter(window =>
                !window.is_override_redirect() &&
                window.get_window_type() === Meta.WindowType.NORMAL
            )
            .map(window => ({
                id: window.get_id(),
                pid: window.get_pid(),
                title: window.get_title() ?? '',
                wm_class: window.get_wm_class() ?? ''
            }));

        return JSON.stringify(result);
    }

    LockWindow(token, windowId) {
        if (typeof token !== 'string' || token.length < 16)
            throw new Error('Invalid session token');

        if (this._lockedWindow) {
            if (this._lockToken === token)
                throw new Error('A window is already locked');

            throw new Error('Another session owns the lock');
        }

        const window = global.display.list_all_windows()
            .find(item => item.get_id() === windowId);

        if (!window)
            throw new Error('Selected window no longer exists');

        if (window.get_window_type() !== Meta.WindowType.NORMAL)
            throw new Error('Unsupported window type');

        this._lockedWindow = window;
        this._lockToken = token;

        this._lockWindowSignalId = window.connect(
            'unmanaged',
            () => {
                console.log(
                    '[Linux Screen Time Protector] Locked window closed'
                );
                this._clearLock();
            }
        );

        this._scheduleFocusRestore();

        console.log(
            `[Linux Screen Time Protector] Window locked: ${window.get_title()}`
        );
    }

    UnlockWindow(token) {
        if (!this._lockedWindow || token !== this._lockToken)
            throw new Error('Invalid token or no active lock');

        this._clearLock();

        console.log(
            '[Linux Screen Time Protector] Window unlocked'
        );
    }

    GetLockState() {
        return JSON.stringify({
            locked: this._lockedWindow !== null,
            window_id: this._lockedWindow
                ? this._lockedWindow.get_id()
                : null,
            title: this._lockedWindow
                ? this._lockedWindow.get_title()
                : null
        });
    }

    _getFocusedWindowJson() {
        const window = global.display.focus_window;

        if (!window) {
            return JSON.stringify({
                focused: false
            });
        }

        return JSON.stringify({
            focused: true,
            id: window.get_id(),
            pid: window.get_pid(),
            title: window.get_title() ?? '',
            wm_class: window.get_wm_class() ?? ''
        });
    }

    _onFocusChanged() {
        const window = global.display.focus_window;

        if (!this._lockedWindow || window === this._lockedWindow)
            return;

        this._scheduleFocusRestore();

        if (this._dbus) {
            this._dbus.emit_signal(
                'FocusedWindowChanged',
                new GLib.Variant(
                    '(s)',
                    [this._getFocusedWindowJson()]
                )
            );
        }
    }

    _scheduleFocusRestore() {
        if (this._restoreSource)
            return;

        this._restoreSource = GLib.idle_add(
            GLib.PRIORITY_DEFAULT_IDLE,
            () => {
                this._restoreSource = 0;

                const target = this._lockedWindow;

                if (!target)
                    return GLib.SOURCE_REMOVE;

                const focused = global.display.focus_window;

                if (focused === target)
                    return GLib.SOURCE_REMOVE;

                const timestamp = global.get_current_time();
                const workspace = target.get_workspace();

                if (workspace) {
                    workspace.activate_with_focus(
                        target,
                        timestamp
                    );
                } else {
                    target.activate(timestamp);
                }

                return GLib.SOURCE_REMOVE;
            }
        );
    }

    _clearLock() {
        if (this._restoreSource) {
            GLib.source_remove(this._restoreSource);
            this._restoreSource = 0;
        }

        if (this._lockedWindow && this._lockWindowSignalId) {
            try {
                this._lockedWindow.disconnect(
                    this._lockWindowSignalId
                );
            } catch (error) {
                console.debug(error.message);
            }
        }

        this._lockedWindow = null;
        this._lockToken = null;
        this._lockWindowSignalId = 0;
    }
}
