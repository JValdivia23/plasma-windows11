// Sushi 51 plugin. Leave each application's formats to Sushi if its converter is absent.
import Adw from 'gi://Adw';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';

import {Renderer} from 'resource:///org/gnome/NautilusPreviewer/plugin-api-1.js';
import {Klass as PdfRenderer} from 'resource:///org/gnome/NautilusPreviewer/js/viewers/pdf.js';

const formats = new Map([
    ['application/msword', ['WordCraft', 'doc']],
    ['application/vnd.openxmlformats-officedocument.wordprocessingml.document', ['WordCraft', 'docx']],
    ['application/vnd.ms-excel', ['GridCraft', 'xls']],
    ['application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', ['GridCraft', 'xlsx']],
    ['application/vnd.ms-powerpoint', ['DeckCraft', 'ppt']],
    ['application/vnd.openxmlformats-officedocument.presentationml.presentation', ['DeckCraft', 'pptx']],
]);
const executable = name => GLib.file_test(`/usr/bin/${name}`, GLib.FileTest.IS_EXECUTABLE);
const converter = app => `${app.toLowerCase()}-cli`;
export const contentTypes = ['bwrap', 'prlimit'].every(executable)
    ? [...formats.keys()].filter(type => executable(converter(formats.get(type)[0])))
    : [];

// Some converters save by renaming a file. Keep that work inside a private tmpfs.
// The original path is only a read-only bind source, never part of shell code.
function command(path, [app, extension]) {
    const input = `/document.${extension}`;
    // GridCraft's ordinary "convert" only prints the active sheet.
    const args = app === 'GridCraft'
        ? ['run', '--in', input, '--cmd', 'file.exportPdf={"path":"/tmp/preview.pdf","sheets":"all"}', '--quiet']
        : ['convert', input, '/tmp/preview.pdf'];
    return [
        '/usr/bin/bwrap', '--unshare-all', '--new-session', '--die-with-parent',
        '--ro-bind', '/usr', '/usr', '--symlink', 'usr/lib', '/lib',
        '--symlink', 'usr/lib', '/lib64', '--symlink', 'usr/bin', '/bin',
        '--ro-bind', '/etc/fonts', '/etc/fonts',
        '--ro-bind-try', '/var/cache/fontconfig', '/var/cache/fontconfig',
        '--dev', '/dev', '--proc', '/proc', '--size', '167772160', '--tmpfs', '/tmp',
        '--ro-bind', path, input, '--chdir', '/tmp', '--clearenv',
        '--setenv', 'HOME', '/tmp', '--setenv', 'PATH', '/usr/bin',
        '--setenv', 'LANG', 'C.UTF-8',
        '--', '/usr/bin/prlimit', '--as=1610612736', '--fsize=134217728', '--cpu=12',
        '--', '/bin/sh', '-c',
        '"$@" >/dev/null && exec cat /tmp/preview.pdf',
        'preview', converter(app), ...args,
    ];
}

export const Klass = class ArtCraftOfficeRenderer extends Adw.Bin {
    static {
        GObject.registerClass({Implements: [Renderer]}, this);
    }

    constructor(file, info) {
        super();
        this.markInitialized();
        // Give Sushi time to connect the ready/failed signals before reporting errors.
        GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
            if (!this.cancellable.is_cancelled())
                this._convert(file, info);
            return GLib.SOURCE_REMOVE;
        });
    }

    _convert(file, info) {
        const type = info.get_content_type();
        const format = formats.get(type);
        this._app = format?.[0] ?? 'ArtCraft';
        if (!contentTypes.includes(type) || !file.is_native() || info.get_file_type() !== Gio.FileType.REGULAR) {
            this._fail();
            return;
        }
        const launcher = new Gio.SubprocessLauncher({flags: Gio.SubprocessFlags.STDERR_SILENCE});
        try {
            // Unlink before any bytes are written. Only our open descriptors survive.
            const [fd, path] = GLib.file_open_tmp('artcraft-preview-XXXXXX');
            launcher.take_stdout_fd(fd);
            try {
                this._stream = Gio.File.new_for_path(path).read(null);
            } finally {
                if (GLib.unlink(path) !== 0)
                    throw new Error('unlink');
            }
            this._process = launcher.spawnv(command(file.get_path(), format));
            this._timeout = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 15, () => {
                this._timeout = 0;
                this._process.force_exit();
                return GLib.SOURCE_REMOVE;
            });
            this._process.wait_check_async(null, (process, result) => {
                this._process = null;
                this._clearTimeout();
                if (this.cancellable.is_cancelled())
                    return;
                try {
                    process.wait_check_finish(result);
                    this._showPDF();
                } catch {
                    this._fail();
                }
            });
        } catch {
            this._fail();
        } finally {
            launcher.close();
        }
    }

    _showPDF() {
        const pdf = Gio.File.new_for_path(`/proc/self/fd/${this._stream.get_fd()}`);
        const info = new Gio.FileInfo();
        info.set_content_type('application/pdf');
        this.child = new PdfRenderer(pdf, info);
        this.child.connect('ready', () => this.markReady());
        this.child.connect('failed', () => this._fail());
    }

    get toolbar() {
        return this.child?.toolbar;
    }

    _fail() {
        const spanish = GLib.get_language_names()[0].startsWith('es');
        this.markFailed(new GLib.Error(Gio.IOErrorEnum, Gio.IOErrorEnum.FAILED, spanish
            ? `${this._app} no pudo mostrar este documento. Prueba con una copia local sin contraseña.`
            : `${this._app} could not preview this document. Try a local copy without a password.`));
    }

    _clearTimeout() {
        if (this._timeout)
            GLib.source_remove(this._timeout);
        this._timeout = 0;
    }

    stop() {
        this._clearTimeout();
        this._process?.force_exit();
        if (this.child && !this.child.cancellable.is_cancelled()) {
            this.child.cancellable.cancel();
            this.child.stop();
        }
        this._stream?.close(null);
        this._stream = null;
    }
};
