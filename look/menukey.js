// The Windows key of the Start menu, kept while the menu's applet loads again (a change of look swaps its code).
//
// Cinnamenu gives the key up when it is taken off the panel and takes it anew when it is ready. A press in between was
// lost, or worse: Muffin frees the key's handler at once but makes its table of keys again only when it is idle, so a
// press that waited behind the loading called a handler that was gone, and Cinnamon crashed. Here the key stays where it
// is: it does not belong to one menu but looks for the one running under its id at each press, and waits for it.
const Main = imports.ui.main;
const AppletManager = imports.ui.appletManager;
const GLib = imports.gi.GLib;

const STEP = 100;
const WAIT = 5000;  // no menu came back after this many ms: the key is let go

const keyName = id => 'overlay-key-' + id;

function running(uuid, id) {
    return (AppletManager.getRunningInstancesForUuid(uuid) || [])
        .find(a => a && a.instance_id === id && !a.caramosGone && a.menu && a.settings);
}

function open(applet) {
    if (applet.caramosPress) {
        applet.caramosPress();
        return;
    }
    // The classic look's: the system's Cinnamenu as it is. Its own handler is not taken while the key is still held here.
    if (Main.overview.visible || Main.expo.visible) return;
    if (!applet.menu.isOpen) {
        applet.panel.peekPanel();
    }
    applet.menu.toggle_with_options(applet.settings.enableAnimation);
}

// Instead of keybindingManager.addHotKey(): the same name and key again leave what is there alone.
function takeKey(applet, press) {
    applet.caramosPress = press;
    const uuid = applet.metadata.uuid, id = applet.instance_id;
    let waiting = 0;
    Main.keybindingManager.addHotKey(keyName(id), applet.settings.overlayKey, () => {
        const now = running(uuid, id);
        if (now) {
            open(now);
            return;
        }
        if (waiting) return;
        let left = WAIT / STEP;
        waiting = GLib.timeout_add(GLib.PRIORITY_DEFAULT, STEP, () => {
            const back = running(uuid, id);
            if (!back && --left > 0) return GLib.SOURCE_CONTINUE;
            waiting = 0;
            if (back) open(back);
            return GLib.SOURCE_REMOVE;
        });
    });
}

// Instead of keybindingManager.removeHotKey(): only when this applet does not come back (enabled-applets has it no more).
function leaveKey(applet) {
    applet.caramosGone = true;
    const uuid = applet.metadata.uuid, id = applet.instance_id;
    const comesBack = global.settings.get_strv('enabled-applets').some(a => (a + ':').includes(`:${uuid}:${id}:`));
    if (!comesBack) {
        Main.keybindingManager.removeHotKey(keyName(id));
        return;
    }
    GLib.timeout_add(GLib.PRIORITY_DEFAULT, WAIT, () => {
        if (!running(uuid, id)) Main.keybindingManager.removeHotKey(keyName(id));
        return GLib.SOURCE_REMOVE;
    });
}

module.exports = {takeKey, leaveKey};
