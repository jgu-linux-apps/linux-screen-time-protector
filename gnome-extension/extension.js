import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as ModalDialog from 'resource:///org/gnome/shell/ui/modalDialog.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

import { Extension } from
    'resource:///org/gnome/shell/extensions/extension.js';

const APP_ID = 'pl.jgu.LinuxScreenTimeProtector';

// Interface texts: Polish source, English translation. The language comes from
// the shared GSettings key "language" (system, pl, en), also set in the app.
const EN = {
    'Otwórz aplikację': 'Open the app',
    'Panel rodzica…': 'Parent panel…',
    'Zakończ': 'Quit',
    'Pozostały czas: {time}': 'Time left: {time}',
    'Odliczanie nieaktywne': 'No countdown running',
    'Zablokowane okno: {window}': 'Locked window: {window}',
    'Odliczanie trwa. Podaj PIN rodzica, aby je zatrzymać i zamknąć aplikację.':
        'The countdown is running. Enter the parent PIN to stop it and quit the app.',
    'Motyw Aurora Dark. Przełącz na Aurora Light': 'Aurora Dark theme. Switch to Aurora Light',
    'Motyw Aurora Light. Przełącz na Aurora Dark': 'Aurora Light theme. Switch to Aurora Dark',
    'Okno bez tytułu': 'Untitled window',
    'Aplikacja': 'App',
    'Panel rodzica': 'Parent panel',
    'Wprowadź sześciocyfrowy PIN rodzica.': 'Enter the six-digit parent PIN.',
    '6-cyfrowy PIN': '6-digit PIN',
    'Anuluj': 'Cancel',
    'Zatwierdź PIN': 'Confirm PIN',
    'Wprowadź dokładnie 6 cyfr.': 'Enter exactly 6 digits.',
    'Weryfikacja PIN-u...': 'Checking the PIN...',
    'PIN nie jest skonfigurowany. Ustaw go w aplikacji.': 'No PIN is set. Set it in the app.',
    'Nieprawidłowy PIN.': 'Wrong PIN.',
    'Błąd weryfikacji: {error}': 'PIN check error: {error}',
    'Nie można uruchomić weryfikacji: {error}': 'Cannot start the PIN check: {error}',
    'Zarządzaj blokadami aplikacji i ekranu': 'Manage app and screen locks',
    'OTWARTE OKNA': 'OPEN WINDOWS',
    'Wybrano: {app} — {title}': 'Chosen: {app} — {title}',
    'Nie wybrano okna. Kliknij kafelek, aby go wybrać.': 'No window chosen. Click a tile to choose it.',
    'Nie znaleziono otwartych okien.': 'No open windows found.',
    'ZABLOKOWANE': 'LOCKED',
    'Zablokowane okno: {app} — {title}': 'Locked window: {app} — {title}',
    'Brak aktywnej blokady': 'No active lock',
    'Ekran: blokada ekranu niedostępna': 'Screen: screen lock not available',
    'Ekran: zablokowany': 'Screen: locked',
    'Ekran: odblokowany': 'Screen: unlocked',
    'Zablokuj wybrane okno': 'Lock the chosen window',
    'Najpierw wybierz okno z listy.': 'Choose a window from the list first.',
    'Wybrane okno zostało zablokowane.': 'The chosen window is locked.',
    'Nie można zablokować okna: {error}': 'Cannot lock the window: {error}',
    'Odblokuj okno': 'Unlock the window',
    'Nie ma aktywnej blokady.': 'There is no active lock.',
    'Blokada okna została zdjęta.': 'The window lock is released.',
    'Cały ekran': 'Whole screen',
    'Zamyka panel i blokuje całą sesję.': 'Closes the panel and locks the whole session.',
    'Zablokuj cały ekran': 'Lock the whole screen',
    'Zamknij': 'Close',
    // Messages of pin_manager.py (always Polish)
    'PIN musi składać się z dokładnie 6 cyfr': 'The PIN must have exactly 6 digits',
    'PIN nie został jeszcze skonfigurowany': 'The PIN is not set yet',
    'Nieprawidłowa konfiguracja PIN-u': 'Invalid PIN setup',
    'Plik PIN-u nie może być dowiązaniem symbolicznym': 'The PIN file must not be a symbolic link',
    'Nieprawidłowy typ pliku PIN-u': 'Invalid PIN file type',
    'Plik PIN-u należy do innego użytkownika': 'The PIN file belongs to another user',
    'Katalog konfiguracji nie może być dowiązaniem symbolicznym':
        'The settings folder must not be a symbolic link',
};

let language = 'pl';

function setLanguage(setting) {
    if (setting === 'pl' || setting === 'en') {
        language = setting;
    } else {
        const name = GLib.get_language_names()[0] ?? '';
        language = name.toLowerCase().startsWith('pl') ? 'pl' : 'en';
    }
}

function _(text, values = null) {
    let result = language === 'en' ? (EN[text] ?? text) : text;
    if (values) {
        result = result.replace(/\{(\w+)\}/g,
            (match, key) => key in values ? String(values[key]) : match);
    }
    return result;
}

// A pin_manager message (Polish) in the current language.
function pinErrorText(text) {
    if (language !== 'en')
        return text;
    const wait = /^Zbyt wiele błędnych prób\. Spróbuj ponownie za (\d+) s\.$/.exec(text);
    if (wait)
        return `Too many wrong attempts. Try again in ${wait[1]} s.`;
    return EN[text] ?? text;
}
const APP_OBJECT_PATH = '/pl/jgu/LinuxScreenTimeProtector';

const RELOCK_LAUNCH_DELAY_MS = 600;
const RELOCK_TIMEOUT_S = 10;
const RELOCK_POLL_MS = 250;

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
        this._themeTargets = new Set();
        this._themeChangedId = this._settings.connect(
            'changed::theme',
            () => this._applyTheme()
        );
        setLanguage(this._settings.get_string('language'));
        this._languageChangedId = this._settings.connect(
            'changed::language',
            () => this._onLanguageChanged()
        );
        Main.wm.addKeybinding(
            'unlock-shortcut',
            this._settings,
            Meta.KeyBindingFlags.NONE,
            Shell.ActionMode.NORMAL,
            () => this._showParentPanel()
        );

        // Dock / app grid icon: light or dark variant, following the system style.
        this._interfaceSettings = new Gio.Settings({
            schema_id: 'org.gnome.desktop.interface'
        });
        this._interfaceChangedId = this._interfaceSettings.connect(
            'changed',
            (settings, key) => {
                if (key === 'color-scheme' || key === 'gtk-theme')
                    this._syncAppIcon();
            }
        );
        this._syncAppIcon();

        // Panel icon while the app runs (status, open, parent panel, quit).
        this._appStatus = {};
        this._appWatchId = Gio.bus_watch_name(
            Gio.BusType.SESSION,
            APP_ID,
            Gio.BusNameWatcherFlags.NONE,
            () => this._onAppAppeared(),
            () => this._onAppVanished()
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

        if (this._appWatchId) {
            Gio.bus_unwatch_name(this._appWatchId);
            this._appWatchId = 0;
        }
        this._onAppVanished();

        if (this._parentDialog) {
            this._parentDialog.close();
            this._parentDialog = null;
        }

        if (this._themeChangedId) {
            this._settings.disconnect(this._themeChangedId);
            this._themeChangedId = 0;
        }

        if (this._languageChangedId) {
            this._settings.disconnect(this._languageChangedId);
            this._languageChangedId = 0;
        }

        this._themeTargets = null;
        this._settings = null;

        if (this._interfaceChangedId) {
            this._interfaceSettings.disconnect(this._interfaceChangedId);
            this._interfaceChangedId = 0;
        }
        this._interfaceSettings = null;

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

    // ---------------------------------------------------------
    // Panel icon (shown while the app runs)
    // ---------------------------------------------------------

    _onAppAppeared() {
        if (!this._indicator)
            this._createIndicator();

        this._appActions = Gio.DBusActionGroup.get(
            Gio.DBus.session,
            APP_ID,
            APP_OBJECT_PATH
        );
        this._appActionsIds = [
            this._appActions.connect('action-added', (group, name) => {
                if (name === 'status')
                    this._setAppStatus(group.get_action_state('status'));
            }),
            this._appActions.connect(
                'action-state-changed',
                (group, name, value) => {
                    if (name === 'status')
                        this._setAppStatus(value);
                }
            )
        ];
        // The first query makes the group load the app's actions.
        this._appActions.list_actions();
    }

    _onAppVanished() {
        if (this._appActions) {
            for (const id of this._appActionsIds ?? [])
                this._appActions.disconnect(id);
            this._appActionsIds = null;
            this._appActions = null;
        }

        this._appStatus = {};
        this._indicator?.destroy();
        this._indicator = null;
    }

    // Panels are built in the new language when opened again; the top bar menu
    // is rebuilt at once.
    _onLanguageChanged() {
        const before = language;
        setLanguage(this._settings.get_string('language'));
        if (language === before)
            return;

        if (this._parentDialog) {
            this._parentDialog.close();
            this._parentDialog = null;
        }

        if (this._indicator) {
            this._indicator.destroy();
            this._indicator = null;
            this._createIndicator();
        }
    }

    _createIndicator() {
        const indicator = new PanelMenu.Button(
            0.0,
            'Linux Screen Time Protector',
            false
        );

        const box = new St.BoxLayout({style_class: 'panel-status-menu-box'});
        box.add_child(new St.Icon({
            gicon: Gio.FileIcon.new(this.dir.get_child('icons')
                .get_child('linux-screen-time-protector-symbolic.svg')),
            style_class: 'system-status-icon'
        }));
        this._panelTime = new St.Label({
            text: '',
            style_class: 'stp-panel-time',
            y_align: Clutter.ActorAlign.CENTER,
            visible: false
        });
        box.add_child(this._panelTime);
        indicator.add_child(box);

        const menu = indicator.menu;

        const header = new PopupMenu.PopupBaseMenuItem({
            activate: false,
            hover: false,
            can_focus: false,
            style_class: 'stp-menu-header'
        });
        const headerBox = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            x_expand: true
        });
        headerBox.add_child(new St.Label({
            text: 'Linux Screen Time Protector',
            style_class: 'stp-menu-title'
        }));
        this._menuStatus = new St.Label({
            text: '',
            style_class: 'stp-menu-status'
        });
        this._menuLocked = new St.Label({
            text: '',
            style_class: 'stp-menu-status',
            visible: false
        });
        headerBox.add_child(this._menuStatus);
        headerBox.add_child(this._menuLocked);
        header.add_child(headerBox);
        menu.addMenuItem(header);

        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        menu.addAction(_('Otwórz aplikację'), () => {
            Shell.AppSystem.get_default()
                .lookup_app(`${APP_ID}.desktop`)
                ?.activate();
        });
        menu.addAction(_('Panel rodzica…'), () => this._showParentPanel());
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        menu.addAction(_('Zakończ'), () => this._requestAppQuit());

        Main.panel.addToStatusArea(this.uuid, indicator);
        this._indicator = indicator;
        this._renderAppStatus();
    }

    _setAppStatus(variant) {
        try {
            this._appStatus = variant ? JSON.parse(variant.unpack()) : {};
        } catch (error) {
            this._appStatus = {};
        }

        this._renderAppStatus();
    }

    _renderAppStatus() {
        if (!this._indicator)
            return;

        const status = this._appStatus ?? {};
        const seconds = Math.max(0, status.remaining ?? 0);
        const time = `${String(Math.floor(seconds / 60)).padStart(2, '0')}:` +
            `${String(seconds % 60).padStart(2, '0')}`;

        this._panelTime.text = time;
        this._panelTime.visible = Boolean(status.running);
        this._menuStatus.text = status.running
            ? _('Pozostały czas: {time}', {time})
            : _('Odliczanie nieaktywne');
        this._menuLocked.text = status.locked_window
            ? _('Zablokowane okno: {window}', {window: status.locked_window})
            : '';
        this._menuLocked.visible = Boolean(status.locked_window);
    }

    // While the countdown runs, closing the app needs the parent PIN.
    _requestAppQuit() {
        const quit = () => this._appActions?.activate_action('quit', null);
        const status = this._appStatus ?? {};

        if (!status.running && !status.locked_window) {
            quit();
            return;
        }

        this._showParentPanel({
            description: _('Odliczanie trwa. Podaj PIN rodzica, ' +
                'aby je zatrzymać i zamknąć aplikację.'),
            onVerified: quit
        });
    }

    // ---------------------------------------------------------
    // App icon: light / dark variant (installed by the .deb)
    // ---------------------------------------------------------

    _isSystemDark() {
        const settings = this._interfaceSettings;

        // color-scheme first; gtk-theme only where color-scheme is missing.
        if (settings.settings_schema.has_key('color-scheme'))
            return settings.get_string('color-scheme') === 'prefer-dark';

        return /-dark$/i.test(settings.get_string('gtk-theme'));
    }

    // Copies the matching variant to ~/.local/share/icons (it wins over
    // the system copy), so the dock icon follows the system style even while
    // the app is closed. Does nothing when the package is not installed.
    _syncAppIcon() {
        try {
            const variant = this._isSystemDark() ? 'dark' : 'light';
            const source = GLib.get_system_data_dirs()
                .map(dir => Gio.File.new_for_path(GLib.build_filenamev([
                    dir, 'icons', 'hicolor', 'scalable', 'apps',
                    `${APP_ID}-${variant}.svg`
                ])))
                .find(file => file.query_exists(null));

            if (!source)
                return;

            const dir = GLib.build_filenamev([
                GLib.get_user_data_dir(),
                'icons', 'hicolor', 'scalable', 'apps'
            ]);
            const target = Gio.File.new_for_path(`${dir}/${APP_ID}.svg`);

            const [, wanted] = source.load_contents(null);
            if (target.query_exists(null)) {
                const [, current] = target.load_contents(null);
                if (GLib.compute_checksum_for_data(GLib.ChecksumType.SHA256, current) ===
                    GLib.compute_checksum_for_data(GLib.ChecksumType.SHA256, wanted))
                    return;
            }

            GLib.mkdir_with_parents(dir, 0o755);
            const temp = Gio.File.new_for_path(`${dir}/${APP_ID}.svg.tmp`);
            temp.replace_contents(
                wanted, null, false,
                Gio.FileCreateFlags.REPLACE_DESTINATION, null
            );
            temp.move(target, Gio.FileCopyFlags.OVERWRITE, null, null);

            // A newer folder time makes the Shell re-read the icon theme.
            const now = Math.floor(GLib.get_real_time() / 1000000);
            for (const path of [dir, GLib.path_get_dirname(dir),
                GLib.path_get_dirname(GLib.path_get_dirname(dir))]) {
                try {
                    Gio.File.new_for_path(path).set_attribute_uint64(
                        'time::modified', now,
                        Gio.FileQueryInfoFlags.NONE, null
                    );
                } catch (error) {
                    console.debug(error.message);
                }
            }
        } catch (error) {
            console.warn(
                `[Linux Screen Time Protector] App icon sync failed: ${error.message}`
            );
        }
    }

    // ---------------------------------------------------------
    // Aurora theme (GSettings key "theme", shared with the app)
    // ---------------------------------------------------------

    _currentTheme() {
        return this._settings?.get_string('theme') === 'dark'
            ? 'dark'
            : 'light';
    }

    _applyTheme() {
        const theme = this._currentTheme();

        for (const target of this._themeTargets ?? []) {
            target.surface.remove_style_class_name('stp-light');
            target.surface.remove_style_class_name('stp-dark');
            target.surface.add_style_class_name(`stp-${theme}`);

            target.toggleIcon.icon_name = theme === 'dark'
                ? 'weather-clear-night-symbolic'
                : 'weather-clear-symbolic';
            target.toggle.accessible_name = theme === 'dark'
                ? _('Motyw Aurora Dark. Przełącz na Aurora Light')
                : _('Motyw Aurora Light. Przełącz na Aurora Dark');
        }
    }

    _toggleTheme() {
        this._settings.set_string(
            'theme',
            this._currentTheme() === 'dark' ? 'light' : 'dark'
        );
    }

    // Styles the dialog surface and builds the header with the theme switch.
    _createThemedDialog(sizeClass, titleText, subtitleText) {
        const dialog = new ModalDialog.ModalDialog({
            styleClass: 'screen-time-protector-parent-dialog',
            destroyOnClose: true
        });

        const surface = dialog.contentLayout.get_parent();
        surface.add_style_class_name('stp-dialog');
        surface.add_style_class_name(sizeClass);

        const header = new St.BoxLayout({
            style_class: 'stp-header',
            x_expand: true
        });

        header.add_child(new St.Bin({
            style_class: 'stp-brand',
            y_align: Clutter.ActorAlign.CENTER,
            child: new St.Icon({
                icon_name: 'system-lock-screen-symbolic',
                style_class: 'stp-brand-icon'
            })
        }));

        const headerText = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            style_class: 'stp-header-text',
            x_expand: true,
            y_align: Clutter.ActorAlign.CENTER
        });
        headerText.add_child(new St.Label({
            text: titleText,
            style_class: 'stp-title'
        }));
        headerText.add_child(new St.Label({
            text: subtitleText,
            style_class: 'stp-subtitle'
        }));
        header.add_child(headerText);

        const toggleIcon = new St.Icon({
            style_class: 'stp-theme-toggle-icon'
        });
        const toggle = new St.Button({
            style_class: 'stp-theme-toggle',
            can_focus: true,
            y_align: Clutter.ActorAlign.CENTER,
            child: toggleIcon
        });
        toggle.connect('clicked', () => this._toggleTheme());
        header.add_child(toggle);

        dialog.contentLayout.add_child(header);
        dialog.contentLayout.add_child(new St.Widget({
            style_class: 'stp-aurora-line',
            x_expand: true
        }));

        const target = {surface, toggle, toggleIcon};
        this._themeTargets.add(target);
        surface.connect('destroy', () => this._themeTargets?.delete(target));
        this._applyTheme();

        return dialog;
    }

    _createActionButton(label, iconName, styleClass) {
        const box = new St.BoxLayout({
            style_class: 'stp-button-box',
            x_align: Clutter.ActorAlign.CENTER
        });
        box.add_child(new St.Icon({
            icon_name: iconName,
            style_class: 'stp-button-icon',
            y_align: Clutter.ActorAlign.CENTER
        }));
        box.add_child(new St.Label({
            text: label,
            y_align: Clutter.ActorAlign.CENTER
        }));

        return new St.Button({
            style_class: `stp-button ${styleClass}`,
            can_focus: true,
            child: box
        });
    }

    _describeWindow(window) {
        const app = Shell.WindowTracker.get_default().get_window_app(window);
        const wmClass = window.get_wm_class() || '';
        const title = window.get_title() || _('Okno bez tytułu');

        // A window without a .desktop file gets a "window-backed" app whose
        // name is only its technical id: show the window title instead.
        if (!app || app.is_window_backed()) {
            return {
                app,
                appName: window.get_title() || wmClass || _('Aplikacja'),
                title: wmClass || title
            };
        }

        // "Document — Text Editor": the app name is already on the tile.
        const appName = app.get_name();
        const escaped = appName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        const shortTitle = title
            .replace(new RegExp(`\\s+[—–-]\\s+${escaped}$`), '')
            .trim();

        return {app, appName, title: shortTitle || title};
    }

    // ---------------------------------------------------------
    // Parent panel
    // ---------------------------------------------------------

    _showParentPanel(options = {}) {
        if (this._parentDialog && options.onVerified) {
            this._parentDialog.close();
            this._parentDialog = null;
        }

        if (this._parentDialog) {
            this._parentDialog.open(global.get_current_time());
            return;
        }

        const dialog = this._createThemedDialog(
            'stp-pin',
            _('Panel rodzica'),
            'Linux Screen Time Protector'
        );

        const description = new St.Label({
            text: options.description ??
                _('Wprowadź sześciocyfrowy PIN rodzica.'),
            style_class: 'stp-pin-description'
        });
        description.clutter_text.line_wrap = true;

        const pinEntry = new St.PasswordEntry({
            hint_text: _('6-cyfrowy PIN'),
            can_focus: true,
            show_peek_icon: false,
            style_class: 'stp-entry',
            x_expand: true
        });

        const status = new St.Label({
            text: '',
            style_class: 'stp-feedback'
        });

        dialog.contentLayout.add_child(description);
        dialog.contentLayout.add_child(pinEntry);
        dialog.contentLayout.add_child(status);

        dialog.addButton({
            label: _('Anuluj'),
            action: () => dialog.close(),
            key: Clutter.KEY_Escape
        });

        const verify = () => this._verifyParentPin(
            pinEntry,
            status,
            dialog,
            options.onVerified
        );

        const confirm = dialog.addButton({
            label: _('Zatwierdź PIN'),
            default: true,
            action: verify
        });
        confirm.add_style_class_name('stp-confirm');

        // Enter in the PIN field submits the PIN.
        pinEntry.clutter_text.connect('activate', verify);

        dialog.setInitialKeyFocus(pinEntry);

        this._parentDialog = dialog;

        dialog.connect('closed', () => {
            if (this._parentDialog === dialog)
                this._parentDialog = null;
        });

        dialog.open(global.get_current_time());
    }

    _verifyParentPin(pinEntry, status, dialog, onVerified = null) {
        const pin = pinEntry.get_text();

        if (!/^[0-9]{6}$/.test(pin)) {
            status.set_text(_('Wprowadź dokładnie 6 cyfr.'));
            return;
        }

        if (this._pinVerificationRunning)
            return;

        this._pinVerificationRunning = true;
        status.set_text(_('Weryfikacja PIN-u...'));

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
                                _('PIN nie jest skonfigurowany. Ustaw go w aplikacji.')
                            );
                            return;
                        }

                        if (!response.verified) {
                            status.set_text(
                                response.error
                                    ? pinErrorText(response.error)
                                    : _('Nieprawidłowy PIN.')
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
                            if (onVerified)
                                onVerified();
                            else
                                this._showAuthenticatedParentPanel();
                            return GLib.SOURCE_REMOVE;
                        });

                    } catch (error) {
                        status.set_text(
                            _('Błąd weryfikacji: {error}', {error: error.message})
                        );
                    }
                }
            );

        } catch (error) {
            this._pinVerificationRunning = false;
            status.set_text(
                _('Nie można uruchomić weryfikacji: {error}', {error: error.message})
            );
        }
    }

    _showAuthenticatedParentPanel() {
        const dialog = this._createThemedDialog(
            'stp-panel',
            _('Panel rodzica'),
            _('Zarządzaj blokadami aplikacji i ekranu')
        );

        // --- Lock status ---

        const statusCard = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            style_class: 'stp-status',
            x_expand: true
        });

        const statusRow = new St.BoxLayout({style_class: 'stp-status-row'});
        statusRow.add_child(new St.Widget({
            style_class: 'stp-status-dot',
            y_align: Clutter.ActorAlign.CENTER
        }));
        const lockStatus = new St.Label({
            text: '',
            style_class: 'stp-status-main',
            x_expand: true,
            y_align: Clutter.ActorAlign.CENTER
        });
        statusRow.add_child(lockStatus);
        statusCard.add_child(statusRow);

        const screenRow = new St.BoxLayout({style_class: 'stp-status-row'});
        screenRow.add_child(new St.Icon({
            icon_name: 'video-display-symbolic',
            style_class: 'stp-status-icon',
            y_align: Clutter.ActorAlign.CENTER
        }));
        const screenStatus = new St.Label({
            text: '',
            style_class: 'stp-status-screen',
            y_align: Clutter.ActorAlign.CENTER
        });
        screenRow.add_child(screenStatus);
        statusCard.add_child(screenRow);

        // --- Window tiles ---

        const windows = global.display.list_all_windows()
            .filter(window =>
                !window.is_override_redirect() &&
                window.get_window_type() === Meta.WindowType.NORMAL
            );

        const focusedWindow = global.display.focus_window;
        this._parentSelectedWindowId = windows.some(
            window => window === focusedWindow
        ) ? focusedWindow.get_id() : null;

        const sectionHead = new St.BoxLayout({style_class: 'stp-section-head'});
        sectionHead.add_child(new St.Label({
            text: _('OTWARTE OKNA'),
            style_class: 'stp-section-title',
            y_align: Clutter.ActorAlign.CENTER
        }));
        sectionHead.add_child(new St.Label({
            text: String(windows.length),
            style_class: 'stp-count',
            y_align: Clutter.ActorAlign.CENTER
        }));

        const selectionStatus = new St.Label({
            text: '',
            style_class: 'stp-selection'
        });

        const feedback = new St.Label({
            text: '',
            style_class: 'stp-feedback',
            visible: false
        });

        const showFeedback = (text, isError = false) => {
            feedback.text = text;
            feedback.visible = text !== '';
            if (isError)
                feedback.add_style_class_name('stp-error');
            else
                feedback.remove_style_class_name('stp-error');
        };

        const tiles = [];

        const refreshSelection = () => {
            const selected = tiles.find(
                tile => tile.windowId === this._parentSelectedWindowId
            );

            for (const tile of tiles) {
                tile.button.checked = tile === selected;
                tile.check.opacity = tile === selected ? 255 : 0;
            }

            if (selected) {
                selectionStatus.text =
                    _('Wybrano: {app} — {title}',
                        {app: selected.appName, title: selected.title});
                selectionStatus.remove_style_class_name('stp-muted');
            } else {
                selectionStatus.text = _('Nie wybrano okna. Kliknij kafelek, aby go wybrać.');
                selectionStatus.add_style_class_name('stp-muted');
            }
        };

        const windowList = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            style_class: 'stp-window-list',
            x_expand: true
        });

        if (windows.length === 0) {
            windowList.add_child(new St.Label({
                text: _('Nie znaleziono otwartych okien.'),
                style_class: 'stp-empty',
                x_expand: true
            }));
        }

        for (const window of windows) {
            const windowId = window.get_id();
            const {app, appName, title} = this._describeWindow(window);

            const box = new St.BoxLayout({
                style_class: 'stp-tile-box',
                x_expand: true
            });

            box.add_child(new St.Bin({
                style_class: 'stp-tile-icon-bin',
                y_align: Clutter.ActorAlign.CENTER,
                child: app
                    ? app.create_icon_texture(26)
                    : new St.Icon({
                        icon_name: 'application-x-executable-symbolic',
                        icon_size: 22
                    })
            }));

            const text = new St.BoxLayout({
                orientation: Clutter.Orientation.VERTICAL,
                style_class: 'stp-tile-text',
                x_expand: true,
                y_align: Clutter.ActorAlign.CENTER
            });
            text.add_child(new St.Label({
                text: appName,
                style_class: 'stp-tile-app'
            }));
            text.add_child(new St.Label({
                text: title,
                style_class: 'stp-tile-title'
            }));
            box.add_child(text);

            const chip = new St.Label({
                text: _('ZABLOKOWANE'),
                style_class: 'stp-tile-chip',
                y_align: Clutter.ActorAlign.CENTER,
                visible: false
            });
            box.add_child(chip);

            const check = new St.Label({
                text: '✓',
                style_class: 'stp-tile-check',
                y_align: Clutter.ActorAlign.CENTER,
                opacity: 0
            });
            box.add_child(check);

            const button = new St.Button({
                style_class: 'stp-tile',
                can_focus: true,
                x_expand: true,
                child: box
            });

            const tile = {window, windowId, appName, title, button, chip, check};
            tiles.push(tile);

            button.connect('clicked', () => {
                this._parentSelectedWindowId = windowId;
                showFeedback('');
                refreshSelection();
            });

            windowList.add_child(button);
        }

        const scroll = new St.ScrollView({
            style_class: 'stp-window-scroll',
            hscrollbar_policy: St.PolicyType.NEVER,
            vscrollbar_policy: St.PolicyType.AUTOMATIC,
            overlay_scrollbars: true,
            x_expand: true
        });
        scroll.child = windowList;

        const refreshStatus = () => {
            if (this._lockedWindow) {
                const {appName, title} =
                    this._describeWindow(this._lockedWindow);
                lockStatus.text = _('Zablokowane okno: {app} — {title}', {app: appName, title});
                statusCard.add_style_class_name('stp-locked');
            } else {
                lockStatus.text = _('Brak aktywnej blokady');
                statusCard.remove_style_class_name('stp-locked');
            }

            const shield = Main.screenShield;
            if (!shield)
                screenStatus.text = _('Ekran: blokada ekranu niedostępna');
            else if (shield.locked)
                screenStatus.text = _('Ekran: zablokowany');
            else
                screenStatus.text = _('Ekran: odblokowany');

            for (const tile of tiles)
                tile.chip.visible = tile.window === this._lockedWindow;
        };

        // --- Actions ---

        const lockButton = this._createActionButton(
            _('Zablokuj wybrane okno'),
            'changes-prevent-symbolic',
            'stp-primary'
        );
        lockButton.x_expand = true;

        lockButton.connect('clicked', () => {
            if (this._parentSelectedWindowId === null) {
                showFeedback(_('Najpierw wybierz okno z listy.'), true);
                return;
            }

            try {
                const token = GLib.uuid_string_random();
                this.LockWindow(
                    token,
                    this._parentSelectedWindowId
                );

                refreshStatus();
                showFeedback(_('Wybrane okno zostało zablokowane.'));
            } catch (error) {
                showFeedback(
                    _('Nie można zablokować okna: {error}', {error: error.message}),
                    true
                );
            }
        });

        const unlockButton = this._createActionButton(
            _('Odblokuj okno'),
            'changes-allow-symbolic',
            'stp-secondary'
        );

        unlockButton.connect('clicked', () => {
            if (!this._lockedWindow && !this._relockApp) {
                showFeedback(_('Nie ma aktywnej blokady.'), true);
                return;
            }

            this._clearLock();
            refreshStatus();
            showFeedback(_('Blokada okna została zdjęta.'));
        });

        const actions = new St.BoxLayout({
            style_class: 'stp-actions',
            x_expand: true
        });
        actions.add_child(lockButton);
        actions.add_child(unlockButton);

        const screenCard = new St.BoxLayout({
            style_class: 'stp-screen-card',
            x_expand: true
        });
        const screenText = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            style_class: 'stp-screen-text',
            x_expand: true,
            y_align: Clutter.ActorAlign.CENTER
        });
        screenText.add_child(new St.Label({
            text: _('Cały ekran'),
            style_class: 'stp-screen-title'
        }));
        screenText.add_child(new St.Label({
            text: _('Zamyka panel i blokuje całą sesję.'),
            style_class: 'stp-screen-desc'
        }));
        screenCard.add_child(screenText);

        const screenButton = this._createActionButton(
            _('Zablokuj cały ekran'),
            'system-lock-screen-symbolic',
            'stp-danger'
        );
        screenButton.y_align = Clutter.ActorAlign.CENTER;

        screenButton.connect('clicked', () => {
            dialog.close();

            try {
                Main.screenShield.lock(true);
            } catch (error) {
                console.error(
                    `[Linux Screen Time Protector] Screen lock failed: ${error.message}`
                );
            }
        });
        screenCard.add_child(screenButton);

        dialog.contentLayout.add_child(statusCard);
        dialog.contentLayout.add_child(sectionHead);
        dialog.contentLayout.add_child(scroll);
        dialog.contentLayout.add_child(selectionStatus);
        dialog.contentLayout.add_child(actions);
        dialog.contentLayout.add_child(feedback);
        dialog.contentLayout.add_child(screenCard);

        dialog.addButton({
            label: _('Zamknij'),
            action: () => dialog.close(),
            key: Clutter.KEY_Escape
        });

        refreshSelection();
        refreshStatus();

        const selectedTile = tiles.find(tile => tile.button.checked);
        dialog.setInitialKeyFocus(selectedTile?.button ?? lockButton);

        this._parentDialog = dialog;
        this._parentPanelTiles = tiles;

        dialog.connect('closed', () => {
            if (this._parentDialog === dialog)
                this._parentDialog = null;
            if (this._parentPanelTiles === tiles)
                this._parentPanelTiles = null;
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

        if (this._lockedWindow || this._relockApp) {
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

        this._watchLockedWindow(window);
        this._scheduleFocusRestore();

        console.log(
            `[Linux Screen Time Protector] Window locked: ${window.get_title()}`
        );
    }

    UnlockWindow(token) {
        if ((!this._lockedWindow && !this._relockApp) ||
            token !== this._lockToken)
            throw new Error('Invalid token or no active lock');

        this._clearLock();

        console.log(
            '[Linux Screen Time Protector] Window unlocked'
        );
    }

    GetLockState() {
        return JSON.stringify({
            locked: this._lockedWindow !== null || Boolean(this._relockApp),
            window_id: this._lockedWindow
                ? this._lockedWindow.get_id()
                : null,
            title: this._lockedWindow
                ? this._lockedWindow.get_title()
                : this._relockTitle ?? null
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

    // ---------------------------------------------------------
    // Closing the locked window does not end the lock: the same app
    // is opened again and its new window is locked. If that is not
    // possible within RELOCK_TIMEOUT_S, the whole screen is locked.
    // ---------------------------------------------------------

    _watchLockedWindow(window) {
        // Remember the app now: once the window is gone, the tracker
        // no longer knows which app it belonged to.
        const wmClass = window.get_wm_class();
        this._lockedWindowApp =
            Shell.WindowTracker.get_default().get_window_app(window) ??
            (wmClass
                ? Shell.AppSystem.get_default().lookup_desktop_wmclass(wmClass)
                : null);
        this._lockWindowSignalId = window.connect(
            'unmanaged',
            () => this._onLockedWindowClosed(window)
        );
    }

    _onLockedWindowClosed(window) {
        console.log(
            '[Linux Screen Time Protector] Locked window closed'
        );

        const app = this._lockedWindowApp;
        const wmClass = window.get_wm_class();
        this._lockedWindowApp = null;
        const title = window.get_title();

        try {
            window.disconnect(this._lockWindowSignalId);
        } catch (error) {
            console.debug(error.message);
        }
        this._lockWindowSignalId = 0;
        this._lockedWindow = null;

        if (this._restoreSource) {
            GLib.source_remove(this._restoreSource);
            this._restoreSource = 0;
        }

        if (!app || app.is_window_backed()) {
            this._lockWholeScreen();
            return;
        }

        this._relockApp = app;
        this._relockWmClass = wmClass;
        this._relockTitle = title;

        const isCandidate = candidate =>
            candidate !== window &&
            candidate.get_window_type() === Meta.WindowType.NORMAL &&
            !candidate.is_override_redirect() &&
            (candidate.get_wm_class() === wmClass ||
             Shell.WindowTracker.get_default()
                 .get_window_app(candidate) === app);

        // Another window of the same app is still open: lock that one.
        const existing = global.display.list_all_windows().find(isCandidate);
        if (existing) {
            this._relockWindow(existing);
            return;
        }

        // A new window gets its WM class / app only after it is mapped,
        // so look for it a few times a second instead of on creation.
        this._relockPollId = GLib.timeout_add(
            GLib.PRIORITY_DEFAULT,
            RELOCK_POLL_MS,
            () => {
                const reopened = global.display.list_all_windows()
                    .find(isCandidate);

                if (!reopened)
                    return GLib.SOURCE_CONTINUE;

                this._relockPollId = 0;
                this._relockWindow(reopened);
                return GLib.SOURCE_REMOVE;
            }
        );

        // Let a closing app finish exiting, then open it again.
        this._relockLaunchId = GLib.timeout_add(
            GLib.PRIORITY_DEFAULT,
            RELOCK_LAUNCH_DELAY_MS,
            () => {
                this._relockLaunchId = 0;
                try {
                    app.activate();
                } catch (error) {
                    console.warn(
                        `[Linux Screen Time Protector] Reopen failed: ${error.message}`
                    );
                }
                return GLib.SOURCE_REMOVE;
            }
        );

        this._relockTimeoutId = GLib.timeout_add_seconds(
            GLib.PRIORITY_DEFAULT,
            RELOCK_TIMEOUT_S,
            () => {
                this._relockTimeoutId = 0;
                this._lockWholeScreen();
                return GLib.SOURCE_REMOVE;
            }
        );
    }

    _relockWindow(window) {
        this._clearRelock();
        this._lockedWindow = window;
        this._watchLockedWindow(window);
        this._scheduleFocusRestore();

        console.log(
            `[Linux Screen Time Protector] Window locked again: ${window.get_title()}`
        );
    }

    _lockWholeScreen() {
        console.log(
            '[Linux Screen Time Protector] Locked app not reopened, locking the screen'
        );
        this._clearLock();

        try {
            Main.screenShield.lock(true);
        } catch (error) {
            console.error(
                `[Linux Screen Time Protector] Screen lock failed: ${error.message}`
            );
        }
    }

    _clearRelock() {
        for (const key of ['_relockPollId', '_relockLaunchId', '_relockTimeoutId']) {
            if (this[key]) {
                GLib.source_remove(this[key]);
                this[key] = 0;
            }
        }

        this._relockApp = null;
        this._relockWmClass = null;
        this._relockTitle = null;
    }

    _clearLock() {
        this._clearRelock();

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
        this._lockedWindowApp = null;
        this._lockToken = null;
        this._lockWindowSignalId = 0;
    }
}
