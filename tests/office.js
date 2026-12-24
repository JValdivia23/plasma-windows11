// Run with gjs -m in a graphical session. No window or D-Bus preview is created.
import Adw from 'gi://Adw?version=1';
import Gio from 'gi://Gio';
import 'gi://GioUnix';
import GLib from 'gi://GLib';
import Gettext from 'gettext';

const base = GLib.get_system_data_dirs().find(dir =>
    GLib.file_test(`${dir}/sushi/org.gnome.NautilusPreviewer.src.gresource`, GLib.FileTest.IS_REGULAR));
if (!base)
    throw new Error('Sushi 51 required');
for (const part of ['src', 'data']) {
    const path = `${base}/sushi/org.gnome.NautilusPreviewer.${part}.gresource`;
    Gio.resources_register(Gio.Resource.load(path));
}
globalThis._ = Gettext.gettext;
Adw.init();
const {Klass, contentTypes} = await import('../desktop/office.js');
const {stopRenderer} = await import('resource:///org/gnome/NautilusPreviewer/js/core/renderer.js');

async function checkNonLocal(type, app) {
    const info = new Gio.FileInfo();
    info.set_file_type(Gio.FileType.REGULAR);
    info.set_content_type(type);
    const renderer = new Klass(Gio.File.new_for_uri('resource:///test'), info);
    const message = await new Promise((resolve, reject) => {
        renderer.connect('ready', () => reject(new Error('Unexpected non-local preview')));
        renderer.connect('failed', (_, error) => resolve(error.message));
    });
    const expected = GLib.get_language_names()[0].startsWith('es') ? 'no pudo' : 'could not';
    if (!message.startsWith(`${app} ${expected}`) || renderer._stream || renderer._process)
        throw new Error(`Unexpected non-local error: ${message}`);
}

async function preview(path) {
    const file = Gio.File.new_for_path(path);
    const info = file.query_info('standard::*', Gio.FileQueryInfoFlags.NONE, null);
    if (!contentTypes.includes(info.get_content_type()))
        throw new Error(`Unsupported type: ${info.get_content_type()}`);
    const renderer = new Klass(file, info);
    try {
        await new Promise((resolve, reject) => {
            renderer.connect('ready', resolve);
            renderer.connect('failed', (_, error) => reject(error));
        });
        const pages = renderer.child._model.document.get_n_pages();
        if (!renderer.toolbar || pages < 1)
            throw new Error('Empty office preview');
        print(`${info.get_content_type()}: ${pages} · OK`);
        return pages;
    } finally {
        stopRenderer(renderer);
    }
}

const available = name => GLib.file_test(`/usr/bin/${name}`, GLib.FileTest.IS_EXECUTABLE);
const samples = [
    ['wordcraft-cli', 'docx', 'application/msword', 'wordprocessingml.document', ['convert', 'source.txt']],
    ['gridcraft-cli', 'xlsx', 'application/vnd.ms-excel', 'spreadsheetml.sheet',
        ['run', '--sample', 'budget', '--out']],
    ['deckcraft-cli', 'pptx', 'application/vnd.ms-powerpoint', 'presentationml.presentation',
        ['run', '--sample', '--save']],
];
for (const [cli, extension, legacy, type] of samples) {
    const expected = [cli, 'prlimit', 'bwrap'].every(available);
    for (const mime of [legacy, `application/vnd.openxmlformats-officedocument.${type}`]) {
        if (contentTypes.includes(mime) !== expected)
            throw new Error(`Unexpected renderer for ${mime}`);
    }
    if (!expected)
        print(`OK · ${cli}: se conservan los visores de Sushi`);
    else
        await checkNonLocal(legacy, {docx: 'WordCraft', xlsx: 'GridCraft', pptx: 'DeckCraft'}[extension]);
}
if (ARGV.length) {
    for (const path of ARGV)
        await preview(path);
} else {
    const dir = GLib.dir_make_tmp('plasma-w11-office-XXXXXX');
    const source = `${dir}/source.txt`;
    try {
        GLib.file_set_contents(source, 'Prueba de vista previa · áéíóú');
        for (const [cli, extension, legacy, , args] of samples) {
            if (!contentTypes.includes(legacy))
                continue;
            const doc = `${dir}/prueba con 'espacios' á $1.${extension}`;
            const launcher = new Gio.SubprocessLauncher({flags: Gio.SubprocessFlags.STDOUT_SILENCE});
            launcher.set_cwd(dir);
            try {
                launcher.spawnv([`/usr/bin/${cli}`, ...args, doc]).wait_check(null);
                const original = GLib.file_get_contents(doc)[1];
                const pages = await preview(doc);
                if (extension === 'pptx' && pages < 2)
                    throw new Error('Missing slides');
                if (!GLib.Bytes.new(original).equal(GLib.Bytes.new(GLib.file_get_contents(doc)[1])))
                    throw new Error('The document changed during preview');
            } finally {
                launcher.close();
                GLib.unlink(doc);
            }
        }
    } finally {
        GLib.unlink(source);
        GLib.rmdir(dir);
    }
}
