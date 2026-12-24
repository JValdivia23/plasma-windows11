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
const {Klass, contentTypes} = await import('../desktop/wordcraft.js');
const {stopRenderer} = await import('resource:///org/gnome/NautilusPreviewer/js/core/renderer.js');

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
            throw new Error('Empty Word preview');
        print(`${info.get_content_type()}: ${pages} · OK`);
    } finally {
        stopRenderer(renderer);
    }
}

if (!GLib.file_test('/usr/bin/wordcraft-cli', GLib.FileTest.IS_EXECUTABLE)) {
    if (contentTypes.length)
        throw new Error('Word types registered without WordCraft');
    print('OK · WordCraft ausente, se conservan los visores de Sushi');
} else if (ARGV.length) {
    for (const path of ARGV)
        await preview(path);
} else {
    const dir = GLib.dir_make_tmp('plasma-w11-test-XXXXXX');
    const source = `${dir}/test.txt`;
    const doc = `${dir}/prueba con 'espacios' $1.docx`;
    try {
        GLib.file_set_contents(source, 'Prueba de vista previa · áéíóú');
        const converter = Gio.Subprocess.new(['/usr/bin/wordcraft-cli', 'convert', source, doc],
            Gio.SubprocessFlags.STDOUT_SILENCE);
        converter.wait_check(null);
        await preview(doc);
    } finally {
        GLib.unlink(doc);
        GLib.unlink(source);
        GLib.rmdir(dir);
    }
}
