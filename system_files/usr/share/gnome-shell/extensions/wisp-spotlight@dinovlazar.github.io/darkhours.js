// When automatic dark mode is dark (Phase 7.06, D-7.06-4). No GNOME
// imports, so tests/test_wisp_autodark.py can run it with Node.

// Night Light's own hours when GNOME doesn't know the sun's times.
export const DEFAULT_FROM = 20;
export const DEFAULT_TO = 6;

// Whether `hour` (0 to 24, with minutes as a fraction) falls in the dark
// hours from `from` to `to`, which may run past midnight.
export function isDarkHour(hour, from, to) {
    if (!Number.isFinite(from) || !Number.isFinite(to) || from === to)
        return false;
    if (from < to)
        return hour >= from && hour < to;
    return hour >= from || hour < to;
}

// The hours to use: the sun's times when GNOME has them (Night Light on
// "Sunset to Sunrise"), else Night Light's manual hours, else 20:00 to 6:00.
export function darkHours({automatic, sunset, sunrise, from, to}) {
    const ok = h => Number.isFinite(h) && h > 0 && h < 24;
    if (automatic && ok(sunset) && ok(sunrise))
        return [sunset, sunrise];
    if (!automatic && Number.isFinite(from) && Number.isFinite(to) && from !== to)
        return [from, to];
    return [DEFAULT_FROM, DEFAULT_TO];
}

// What to set GNOME's style to: "prefer-dark" in the dark hours, else
// "default" (light).
export function schemeFor(hour, hours) {
    return isDarkHour(hour, hours[0], hours[1]) ? 'prefer-dark' : 'default';
}
