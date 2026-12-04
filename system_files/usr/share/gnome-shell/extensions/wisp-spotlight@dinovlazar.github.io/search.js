// Finds apps and files for the spotlight.
// Apps come from GNOME's own app index; files come from the file manager's
// search provider (Files / localsearch), the same source the GNOME overview uses.

import Gio from 'gi://Gio';
import Shell from 'gi://Shell';

import * as RemoteSearch from 'resource:///org/gnome/shell/ui/remoteSearch.js';

const FILE_PROVIDER_ID = 'org.gnome.Nautilus.desktop';
const MAX_APPS = 5;
const MAX_FILES = 4;
const ICON_SIZE = 24;

export class Searcher {
    constructor() {
        this._appSystem = Shell.AppSystem.get_default();
        this._usage = Shell.AppUsage.get_default();
        this._fileProvider = null;
        try {
            const settings = new Gio.Settings({schema_id: 'org.gnome.desktop.search-providers'});
            const providers = RemoteSearch.loadRemoteSearchProviders(settings);
            this._fileProvider = providers.find(p => p.appInfo?.get_id() === FILE_PROVIDER_ID) ?? null;
        } catch (e) {
            console.warn(`Wisp spotlight: no file search (${e.message})`);
        }
    }

    /** @returns {object[]} app results, best first */
    searchApps(query) {
        const results = [];
        for (const group of Shell.AppSystem.search(query)) {
            const sorted = group.slice().sort((a, b) => this._usage.compare(a, b));
            for (const id of sorted) {
                const app = this._appSystem.lookup_app(id);
                if (!app || !app.app_info?.should_show())
                    continue;
                results.push({
                    kind: 'app',
                    title: app.get_name(),
                    subtitle: 'App',
                    createIcon: () => app.create_icon_texture(ICON_SIZE),
                    activate: () => app.activate(),
                });
                if (results.length >= MAX_APPS)
                    return results;
            }
        }
        return results;
    }

    /** @returns {Promise<object[]>} file results */
    async searchFiles(query, cancellable) {
        if (!this._fileProvider || query.trim().length < 2)
            return [];
        const terms = query.trim().split(/\s+/);
        const ids = await this._fileProvider.getInitialResultSet(terms, cancellable);
        if (cancellable.is_cancelled() || ids.length === 0)
            return [];
        const metas = await this._fileProvider.getResultMetas(ids.slice(0, MAX_FILES), cancellable);
        return metas.map(meta => ({
            kind: 'file',
            title: meta.name,
            subtitle: meta.description || 'File',
            createIcon: () => meta.createIcon(ICON_SIZE),
            activate: () => this._fileProvider.activateResult(meta.id, terms),
        }));
    }
}
