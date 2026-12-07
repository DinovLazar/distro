// Who is calling (EXT-V01, SEC-13): the program behind a call to one of
// Wisp's D-Bus objects. desktop.js answers only Will's engine, link.js only
// the Wisp app (and, for Ask, the Wisp Store). GNOME Shell limits its own
// Screenshot and Screencast objects for the same reason.
//
// This keeps other programs from casually driving Wisp. It is not a wall
// against one that is set on it and already runs as you: it can open a bus
// connection and then become the real Wisp app (exec keeps the connection),
// or hand its connection on and wait for a Wisp app to get its old pid.

import GLib from 'gi://GLib';
import Gio from 'gi://Gio';

function readLink(path) {
    try {
        return GLib.file_read_link(path);
    } catch {
        return '';
    }
}

/** The program a process runs, or '' if it can't be read. */
export function exeOf(pid) {
    return readLink(`/proc/${pid}/exe`);
}

let ownMounts = null;

/**
 * Does this process see the same files as the shell? /proc/<pid>/exe names
 * the program as the process itself sees it, and a program in a mount
 * namespace of its own (bwrap, as Flatpak uses) can put any file at
 * /usr/bin/wisp-chat there. So its path counts only when it shares the
 * shell's mounts and root.
 */
export function seesOurFiles(pid) {
    ownMounts ??= readLink('/proc/self/ns/mnt');
    return ownMounts !== '' &&
        readLink(`/proc/${pid}/ns/mnt`) === ownMounts &&
        readLink(`/proc/${pid}/root`) === '/';
}

export function parentOf(pid) {
    try {
        const [ok, bytes] = GLib.file_get_contents(`/proc/${pid}/stat`);
        if (!ok)
            return 0;
        const text = new TextDecoder().decode(bytes);
        // "pid (name) state ppid ...": the name may hold spaces and brackets
        const rest = text.slice(text.lastIndexOf(')') + 2).split(' ');
        return Number(rest[1]) || 0;
    } catch {
        return 0;
    }
}

/** The process id behind the bus connection that sent this call. */
export async function senderPid(invocation) {
    const reply = await Gio.DBus.session.call(
        'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
        'GetConnectionUnixProcessID', new GLib.Variant('(s)', [invocation.get_sender()]),
        new GLib.VariantType('(u)'), Gio.DBusCallFlags.NONE, 2000, null);
    return reply.deepUnpack()[0];
}
