// Which runs in auto-runs.json are new (D-3.01-9): plain sums with no GNOME
// imports, so the tests can run them with node. autoruns.js watches the file.

const PLAIN_ID = /^[A-Za-z0-9_.:@-]{1,200}$/;

/**
 * The runs in the file that are new since `since` (seconds) and not in
 * `seen`, oldest first. Plain so the tests can run it.
 *
 * @param {string} text - the file's contents
 * @param {number} since - runs listed before this time are old news
 * @param {Set<string>} seen - run ids already given a dot
 * @returns {{session: string, run: string, title: string}[]}
 */
export function newRuns(text, since, seen) {
    let data;
    try {
        data = JSON.parse(text);
    } catch {
        return [];
    }
    const runs = Array.isArray(data?.runs) ? data.runs : [];
    return runs
        .filter(r => r && typeof r === 'object')
        .filter(r => PLAIN_ID.test(String(r.session ?? '')) && PLAIN_ID.test(String(r.run ?? '')))
        .filter(r => Number(r.at) >= since && !seen.has(r.run))
        .map(r => ({session: r.session, run: r.run, title: String(r.title ?? '').slice(0, 80)}));
}

