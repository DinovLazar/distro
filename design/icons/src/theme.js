// Wisp icon themes: the full Flat (default) and Facet packs (D-7.03-4).
// Each icon is drawn once with a "painter" S; the Flat painter fills plain shapes,
// the Facet painter cuts the same shapes into low-poly facets lit from the top left.
const B = require('./icons.js');
const { svg, gem, gearPts, ngon, mix, pts } = B;

const FAM = {
  blue:   { f: ['#5D78FF', '#3D56D6', '#9AACFF'], r: ['#2F3A9E', '#4F6BFF', '#AAB6FF'] },
  sky:    { f: ['#2E9BF0', '#1F7FD6', '#8FCBFA'], r: ['#0A5F86', '#1BA3D6', '#9BE6FA'] },
  navy:   { f: ['#383D4A', '#2B2F39', '#565C6E'], r: ['#10122A', '#1F2457', '#3A45AD'] },
  ink:    { f: ['#1E2129', '#15171E', '#383D4A'], r: ['#0B0C10', '#1A1D26', '#3A3F52'] },
  slate:  { f: ['#5D6474', '#474D5B', '#8A91A3'], r: ['#3E4459', '#7C849E', '#D7DBE6'] },
  gray:   { f: ['#A7ABB7', '#7D8190', '#D3D6DE'], r: ['#5A5F70', '#A7ABB7', '#E6E8EE'] },
  paper:  { f: ['#EEEFF2', '#C6C9D2', '#FFFFFF'], r: ['#B9C1E6', '#E3E7F8', '#FFFFFF'] },
  white:  { f: ['#FFFFFF', '#E4E6EC', '#FFFFFF'], r: ['#D5DAF0', '#F1F3FB', '#FFFFFF'] },
  amber:  { f: ['#F5A524', '#D98B0A', '#FFD27A'], r: ['#B86A00', '#F5A524', '#FFE1A0'] },
  orange: { f: ['#FF8A3D', '#E0661A', '#FFC09A'], r: ['#A3440A', '#FF8A3D', '#FFD2B3'] },
  red:    { f: ['#F0545C', '#C9363F', '#FF9AA0'], r: ['#9E1F2A', '#F0545C', '#FFB3B8'] },
  pink:   { f: ['#F062A8', '#C94284', '#FFB0D6'], r: ['#9C2366', '#F062A8', '#FFC2E0'] },
  purple: { f: ['#8B6CF0', '#6A4BD1', '#C2B3FF'], r: ['#43308F', '#8B6CF0', '#D3C7FF'] },
  green:  { f: ['#3CCB7F', '#24A863', '#8BE5B4'], r: ['#167A47', '#3CCB7F', '#B6F0CF'] },
  teal:   { f: ['#1FB8A6', '#138F81', '#7FE3D6'], r: ['#0B6158', '#1FB8A6', '#A6F0E6'] },
  blurple: { f: ['#5865F2', '#4250D0', '#9AA2FF'], r: ['#2E37A6', '#5865F2', '#B9BFFF'] },
  clay:   { f: ['#D97757', '#B85C3E', '#EFA88F'], r: ['#8F3A22', '#D97757', '#F6C2AE'] },
};
function role(r) { const [n, v] = r.split('-'); return { fam: FAM[n], v: v || 'm' }; }
const flatCol = (r) => { const { fam, v } = role(r); return fam.f[v === 'd' ? 1 : v === 'l' ? 2 : 0]; };
const ramp = (r) => {
  const { fam, v } = role(r), [a, b, c] = fam.r;
  if (v === 'd') return [mix(a, '#000000', 0.35), a, b];
  if (v === 'l') return [b, c, mix(c, '#FFFFFF', 0.6)];
  return [a, b, c];
};
const centroid = (p) => p.reduce((a, q) => [a[0] + q[0] / p.length, a[1] + q[1] / p.length], [0, 0]);
function chamfer(x, y, w, h, c) {
  c = Math.min(c, w / 2 - 1, h / 2 - 1);
  if (c <= 0) return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
  return [[x + c, y], [x + w - c, y], [x + w, y + c], [x + w, y + h - c], [x + w - c, y + h], [x + c, y + h], [x, y + h - c], [x, y + c]];
}
const P = (p) => p.map((q) => q.map((v) => +v.toFixed(1)).join(',')).join(' ');
const FLAT = {
  kind: 'flat', col: flatCol,
  shape: (p, r, round = 14) => { const c = flatCol(r); return `<polygon points="${P(p)}" fill="${c}" stroke="${c}" stroke-width="${round}" stroke-linejoin="round"/>`; },
  circle: (cx, cy, rad, r) => `<circle cx="${cx}" cy="${cy}" r="${rad}" fill="${flatCol(r)}"/>`,
  rect: (x, y, w, h, rx, r) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" fill="${flatCol(r)}"/>`,
};
const FACET = {
  kind: 'facet', col: (r) => ramp(r)[1],
  shape: (p, r) => { const c = centroid(p); return gem(p, ramp(r), [c[0] - 10, c[1] - 12]); },
  circle: (cx, cy, rad, r) => { const n = rad > 110 ? 14 : rad > 50 ? 10 : 7; return gem(ngon(cx, cy, rad, n, -Math.PI / 2), ramp(r), [cx - rad * 0.12, cy - rad * 0.14]); },
  rect: (x, y, w, h, rx, r) => { const p = chamfer(x, y, w, h, rx * 0.7); const c = centroid(p); return gem(p, ramp(r), [c[0] - 10, c[1] - 12]); },
};
const arc = (cx, cy, r, a0, a1, n = 24) => Array.from({ length: n + 1 }, (_, i) => { const a = ((a0 + ((a1 - a0) * i) / n) * Math.PI) / 180; return [cx + r * Math.cos(a), cy + r * Math.sin(a)]; });
const wedge = (cx, cy, r, a0, a1) => [[cx, cy], ...arc(cx, cy, r, a0, a1, Math.max(3, Math.round((a1 - a0) / 15)))];
const st = (d, c, w, extra = '') => `<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${extra}/>`;
const W = '#FFFFFF';

/* ----- shared pieces ----- */
function page(S, r = 'paper', fold = 'paper-d') {
  return S.shape([[140, 72], [310, 72], [380, 142], [380, 432], [140, 432]], r) + S.shape([[310, 72], [310, 142], [380, 142]], fold, 10);
}
function folder(S, emblem = '') {
  const body = S.kind === 'flat'
    ? `<path d="M96 152 q0-18 18-18 h96 q12 0 19 9 l20 25 h155 q18 0 18 18 v190 q0 18-18 18 H114 q-18 0-18-18Z" fill="#3D56D6"/>
       <rect x="124" y="186" width="264" height="80" rx="10" fill="#F1F2F6"/>
       <path d="M96 226 q0-16 16-16 h288 q16 0 16 16 v152 q0 18-18 18 H114 q-18 0-18-18Z" fill="#5D78FF"/>
       <rect x="96" y="210" width="320" height="10" fill="#7D93FF"/>`
    : B.facet.files().replace(/^<svg[^>]*><defs><\/defs>/, '').replace(/<\/svg>$/, '');
  const ec = S.kind === 'flat' ? W : '#2F3A9E';
  return body + (emblem ? `<g transform="translate(256 314)">${emblem(ec)}</g>` : '');
}
const EM = {
  documents: (c) => st('M-26 -40 h34 l20 20 v60 h-54Z', c, 14) + st('M-12 0 h26 M-12 22 h26', c, 10),
  download: (c) => st('M0 -44 V22 M-28 -6 L0 22 L28 -6 M-34 44 H34', c, 16),
  music: (c) => `<circle cx="-16" cy="30" r="20" fill="${c}"/>` + st('M2 30 V-40 L34 -28', c, 14),
  pictures: (c) => `<path d="M-46 42 L-14 -6 L8 22 L22 6 L46 42Z" fill="${c}"/><circle cx="22" cy="-30" r="14" fill="${c}"/>`,
  videos: (c) => `<path d="M-22 -38 L38 0 L-22 38Z" fill="${c}" stroke="${c}" stroke-width="12" stroke-linejoin="round"/>`,
  templates: (c) => st('M-40 -36 h56 v64 h-56Z', c, 12) + st('M-20 -16 h60 v64 h-60', c, 12),
  publicshare: (c) => `<circle cx="-30" cy="0" r="14" fill="${c}"/><circle cx="30" cy="-30" r="14" fill="${c}"/><circle cx="30" cy="30" r="14" fill="${c}"/>` + st('M-30 0 L30 -30 M-30 0 L30 30', c, 10),
  remote: (c) => `<circle r="42" fill="none" stroke="${c}" stroke-width="10"/>` + st('M-42 0 H42 M0 -42 C-26 -14 -26 14 0 42 C26 14 26 -14 0 -42', c, 10),
  home: (c) => `<path d="M-46 -2 L0 -44 L46 -2 V42 H-46Z" fill="${c}" stroke="${c}" stroke-width="8" stroke-linejoin="round"/>`,
  desktop: (c) => st('M-44 -36 h88 v58 h-88Z M-20 44 h40 M0 22 v22', c, 12),
};
function trash(S, full) {
  let s = S.shape([[146, 186], [366, 186], [344, 420], [168, 420]], 'gray');
  s += st('M214 240 L222 370 M256 240 V370 M298 240 L290 370', flatOrDark(S, 'gray'), 14);
  if (full) s = S.shape([[150, 112], [244, 70], [280, 176], [168, 190]], 'blue-l') + S.shape([[262, 120], [360, 88], [372, 186], [270, 186]], 'amber-l') + S.circle(216, 156, 40, 'paper-d') + s;
  s += S.rect(122, 160, 268, 40, 18, 'gray-d');
  if (!full) s = S.rect(212, 128, 88, 44, 14, 'gray-d') + s;
  return s;
}
function flatOrDark(S, r) { return S.kind === 'flat' ? flatCol(r + '-d') : ramp(r)[0]; }
function harddisk(S) {
  return S.rect(104, 88, 304, 336, 40, 'slate') + S.circle(256, 230, 104, 'gray-l') + `<circle cx="256" cy="230" r="70" fill="none" stroke="#B9BECB" stroke-width="6"/><circle cx="256" cy="230" r="22" fill="#5D6474"/>` +
    st('M360 380 L300 262', '#F1F2F6', 18) + `<circle cx="360" cy="380" r="20" fill="#F1F2F6"/><circle cx="148" cy="384" r="12" fill="#3CCB7F"/>`;
}
function monitor(S, screenRole, inner = '') {
  return S.rect(88, 100, 336, 240, 30, screenRole) + inner +
    S.shape([[226, 340], [286, 340], [300, 392], [212, 392]], 'slate') + S.rect(168, 388, 176, 28, 14, 'slate-d');
}
function mime(S, glyph, band) {
  return page(S) + (band ? S.rect(108, 290, 180, 110, 24, band) : '') + glyph;
}
function office(S, band, inner) { return mime(S, `<g>${inner}</g>`, band); }

/* ----- icon definitions: name -> (S) => body ----- */
const D = {};
// GNOME apps
D['org.gnome.Software'] = (S) => st('M196 196 V156 a60 60 0 0 1 120 0 V196', '#C2560F', 24) + S.rect(104, 168, 304, 248, 40, 'orange') + st('M256 236 V338 M212 296 L256 340 L300 296', W, 28);
D['org.gnome.Calculator'] = (S) => S.rect(124, 80, 264, 352, 44, 'slate-d') + S.rect(156, 112, 200, 76, 16, 'teal-l') +
  [176, 256].flatMap((x) => [244, 310, 376].map((y) => `<circle cx="${x}" cy="${y}" r="24" fill="#B9BECB"/>`)).join('') +
  `<rect x="314" y="222" width="44" height="178" rx="22" fill="#F5A524"/>`;
D['org.gnome.Calendar'] = (S) => S.rect(96, 112, 320, 304, 36, 'white') + S.rect(96, 112, 320, 100, 36, 'red') + S.rect(96, 180, 320, 32, 0, 'red') +
  `<rect x="164" y="84" width="28" height="64" rx="14" fill="#2B2F39"/><rect x="320" y="84" width="28" height="64" rx="14" fill="#2B2F39"/>` +
  [0, 1, 2, 3].flatMap((i) => [0, 1, 2].map((j) => `<rect x="${136 + i * 64}" y="${242 + j * 52}" width="40" height="32" rx="8" fill="${i === 2 && j === 1 ? '#4F6BFF' : '#C6C9D2'}"/>`)).join('');
D['org.gnome.clocks'] = (S) => S.circle(256, 256, 164, 'navy') + S.circle(256, 256, 134, 'white') +
  Array.from({ length: 12 }, (_, i) => { const a = (i * Math.PI) / 6; return st(`M${256 + 112 * Math.cos(a)} ${256 + 112 * Math.sin(a)} L${256 + 122 * Math.cos(a)} ${256 + 122 * Math.sin(a)}`, '#8A91A3', 8); }).join('') +
  st('M256 256 V170 M256 256 L318 300', '#15171E', 18) + `<circle cx="256" cy="256" r="16" fill="#4F6BFF"/>`;
D['org.gnome.Weather'] = (S) => S.circle(256, 256, 168, 'sky') + S.circle(306, 196, 70, 'amber') + S.circle(206, 300, 62, 'white') + S.circle(282, 280, 78, 'white') + S.rect(140, 300, 260, 76, 38, 'white');
D['org.gnome.Maps'] = (S) => S.shape([[104, 148], [204, 114], [204, 366], [104, 400]], 'green') + S.shape([[204, 114], [308, 148], [308, 400], [204, 366]], 'green-l') + S.shape([[308, 148], [408, 114], [408, 366], [308, 400]], 'green') +
  S.circle(300, 214, 56, 'red') + S.shape([[252, 240], [348, 240], [300, 322]], 'red', 10) + `<circle cx="300" cy="212" r="22" fill="#fff"/>`;
D['org.gnome.Contacts'] = (S) => S.rect(112, 88, 288, 336, 40, 'teal') + S.circle(256, 210, 58, 'white') + S.shape([...arc(256, 362, 92, 180, 360, 10)], 'white', 10);
D['org.gnome.Snapshot'] = (S) => S.rect(196, 120, 120, 60, 16, 'slate-d') + S.rect(88, 156, 336, 244, 40, 'slate-d') + S.circle(256, 280, 92, 'slate') + S.circle(256, 280, 60, 'sky') + `<circle cx="234" cy="258" r="16" fill="#fff" opacity=".85"/><circle cx="372" cy="200" r="14" fill="#F5B83D"/>`;
D['org.gnome.Loupe'] = (S) => S.rect(88, 112, 336, 288, 36, 'white') + S.rect(116, 140, 280, 232, 18, 'sky') + S.circle(326, 204, 30, 'amber') +
  S.shape([[120, 368], [214, 236], [292, 368]], 'green-d', 8) + S.shape([[236, 368], [306, 276], [392, 368]], 'green', 8);
D['org.gnome.Papers'] = (S) => page(S) + st('M176 200 H276 M176 248 H344 M176 296 H344 M176 344 H300', '#A7ABB7', 18) + S.shape([[310, 60], [356, 60], [356, 170], [333, 150], [310, 170]], 'red', 6);
D['org.gnome.DiskUtility'] = harddisk;
D['org.gnome.SystemMonitor'] = (S) => monitor(S, 'navy', st('M128 236 H196 L224 172 L262 300 L292 210 L312 236 H384', '#3CCB7F', 18));
D['org.gnome.Logs'] = (S) => S.rect(104, 80, 304, 352, 40, 'navy') + [0, 1, 2, 3, 4].map((i) => `<circle cx="160" cy="${148 + i * 54}" r="15" fill="${['#3CCB7F', '#3CCB7F', '#F5A524', '#3CCB7F', '#F0545C'][i]}"/><rect x="194" y="${140 + i * 54}" width="${[168, 120, 150, 100, 140][i]}" height="16" rx="8" fill="#8A91A3"/>`).join('');
D['org.gnome.Characters'] = (S) => S.rect(96, 96, 320, 320, 56, 'purple') + st('M176 356 L256 150 L336 356 M206 290 H306', W, 34);
D['org.gnome.font-viewer'] = (S) => page(S) + st('M186 360 L248 186 L310 360 M210 300 H286', '#4F6BFF', 28);
D['org.gnome.Connections'] = (S) => S.rect(80, 104, 232, 168, 26, 'slate') + S.rect(104, 128, 184, 120, 12, 'navy') + S.rect(200, 220, 232, 168, 26, 'blue') + S.rect(224, 244, 184, 120, 12, 'blue-d') + st('M272 304 H360 M330 276 L360 304 L330 332', W, 16);
D['org.gnome.Yelp'] = (S) => S.circle(256, 256, 164, 'blue') + st('M200 206 a56 56 0 1 1 80 50 c-18 10 -24 22 -24 46', W, 36) + `<circle cx="256" cy="362" r="22" fill="#fff"/>`;
D['org.gnome.Extensions'] = (S) => S.rect(112, 152, 248, 248, 34, 'green') + S.circle(236, 152, 44, 'green') + S.circle(360, 276, 44, 'green');
D['org.gnome.baobab'] = (S) => S.shape(wedge(256, 256, 166, -90, 60), 'blue', 6) + S.shape(wedge(256, 256, 166, 60, 190), 'amber', 6) + S.shape(wedge(256, 256, 166, 190, 270), 'green', 6) + S.circle(256, 256, 70, 'white');
D['org.gnome.SimpleScan'] = (S) => S.rect(156, 72, 200, 170, 10, 'white') + st('M188 112 H324 M188 144 H324 M188 176 H284', '#A7ABB7', 12) +
  S.shape([[80, 226], [432, 226], [418, 186], [94, 186]], 'slate') + S.rect(80, 226, 352, 184, 36, 'gray-l') + `<rect x="80" y="226" width="352" height="16" fill="#1BA3D6"/><rect x="116" y="352" width="120" height="20" rx="10" fill="#A7ABB7"/><circle cx="380" cy="362" r="16" fill="#3CCB7F"/>`;
D['org.gnome.Showtime'] = (S) => S.rect(80, 120, 352, 272, 44, 'red') + `<path d="M222 200 L322 256 L222 312Z" fill="#fff" stroke="#fff" stroke-width="22" stroke-linejoin="round"/>`;
D['org.gnome.Decibels'] = (S) => S.circle(256, 256, 164, 'purple') + `<circle cx="214" cy="330" r="42" fill="#fff"/>` + st('M252 330 V170 L326 194', W, 28);
D['org.gnome.Boxes'] = (S) => S.shape([[256, 96], [408, 172], [256, 248], [104, 172]], 'orange-l') + S.shape([[104, 172], [256, 248], [256, 416], [104, 340]], 'orange') + S.shape([[256, 248], [408, 172], [408, 340], [256, 416]], 'orange-d');
D['org.gnome.FileRoller'] = (S) => S.rect(104, 180, 304, 228, 28, 'amber') + S.rect(88, 124, 336, 80, 24, 'amber-d') + `<rect x="240" y="124" width="32" height="210" fill="#2B2F39" opacity=".85"/><rect x="226" y="290" width="60" height="60" rx="12" fill="#2B2F39"/>`;
D['org.gnome.Tour'] = (S) => S.circle(256, 256, 164, 'blue-l') + B.flat.terminal().replace(/^.*?<path d="M148/s, '<path d="M148').replace(/<\/svg>$/, '').replace('#F1F2F6', '#15171E');
// Popular apps (Wisp's own drawings, not the projects' logos)
// Firefox (Wisp drawing): a flame-orange fox curled around a purple globe, tail over the top.
function bandShapes(S, b, role, round = 6) {
  if (S.kind === 'flat') return S.shape([...b.out, ...b.inn.slice().reverse()], role, round);
  let s = '';
  for (let i = 0; i < b.out.length - 1; i++) s += S.shape([b.inn[i], b.out[i], b.out[i + 1], b.inn[i + 1]], role);
  return s;
}
let pathUid = 0;
function facetPath(d, r, cx, cy) {
  // low-poly fill for any outline: a jittered triangle grid, lit from the top left, clipped to the path
  const id = `fp${++pathUid}`, rp = ramp(r), step = 64;
  let seed = 7 + pathUid * 13; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const P2 = [];
  for (let y = -step; y <= 512 + step; y += step) { const row = []; for (let x = -step; x <= 512 + step; x += step) row.push([x + (rnd() - 0.5) * step * 0.7, y + (rnd() - 0.5) * step * 0.7]); P2.push(row); }
  let tris = '';
  for (let j = 0; j < P2.length - 1; j++) for (let i = 0; i < P2[j].length - 1; i++) {
    const a = P2[j][i], b = P2[j][i + 1], c = P2[j + 1][i], e = P2[j + 1][i + 1];
    for (const t of [[a, b, e], [a, e, c]]) {
      const m = [(t[0][0] + t[1][0] + t[2][0]) / 3, (t[0][1] + t[1][1] + t[2][1]) / 3];
      const vx = m[0] - cx, vy = m[1] - cy, len = Math.hypot(vx, vy) || 1;
      let k = ((vx / len) * -0.62 + (vy / len) * -0.78 + 1) / 2; k = Math.min(1, Math.max(0, k * 0.85 + (rnd() - 0.5) * 0.25 + 0.08));
      const col = k < 0.5 ? mix(rp[0], rp[1], k * 2) : mix(rp[1], rp[2], (k - 0.5) * 2);
      tris += `<polygon points="${P(t)}" fill="${col}" stroke="${col}" stroke-width="1.2"/>`;
    }
  }
  return `<clipPath id="${id}"><path d="${d}"/></clipPath><g clip-path="url(#${id})">${tris}</g>`;
}
const pathOf = (S, d, r, cx = 256, cy = 256) => (S.kind === 'flat' ? `<path d="${d}" fill="${flatCol(r)}"/>` : facetPath(d, r, cx, cy));
D['firefox'] = (S) => {
  const fox = 'M100 150 C70 210 66 290 92 350 C130 432 210 466 290 458 C380 450 450 380 460 290 C466 230 450 170 410 128 C360 86 240 66 150 96 C126 106 110 124 100 150Z';
  const glow = 'M386 330 C372 372 334 404 290 414 C258 422 226 420 200 410 C232 438 300 446 352 416 C390 394 412 352 386 330Z';
  const tail = 'M416 408 C458 344 466 224 412 138 C376 100 330 90 290 94 C266 96 246 104 230 118 C286 120 340 140 372 178 C400 210 410 252 406 292 C404 336 404 372 416 408Z';
  const tailTip = 'M312 94 C284 92 254 100 230 118 C262 116 292 122 318 132 C306 118 304 104 312 94Z';
  const backEar = 'M150 130 L178 40 L216 122Z';
  const head = 'M96 152 L108 50 L172 118 C202 110 240 120 266 140 C282 150 296 158 304 168 C300 180 280 188 256 186 C228 188 200 206 180 232 C172 244 166 254 162 264 C128 242 98 204 96 152Z';
  const earIn = 'M117 132 L123 80 L157 120Z';
  const cheek = 'M176 222 C196 196 226 184 256 186 C232 200 206 216 176 222Z';
  let s = pathOf(S, fox, 'orange-d') + pathOf(S, glow, 'amber');
  s += S.kind === 'flat'
    ? `<clipPath id="ffg"><circle cx="262" cy="268" r="128"/></clipPath><circle cx="262" cy="268" r="128" fill="#6A48E8"/><g clip-path="url(#ffg)"><circle cx="232" cy="236" r="108" fill="#8B67FF"/>` +
      `<path d="M206 214 C232 196 270 200 286 220 C272 240 244 246 222 242 C206 238 198 226 206 214Z M286 288 C314 278 350 290 362 318 C340 344 304 350 286 332 C276 318 276 298 286 288Z" fill="#A98CFF"/></g>`
    : S.circle(262, 268, 128, 'purple') + S.shape([[206, 214], [286, 220], [222, 242]], 'purple-l') + S.shape([[286, 288], [362, 318], [286, 332]], 'purple-l');
  s += pathOf(S, tail, 'orange') + pathOf(S, tailTip, 'amber');
  s += pathOf(S, backEar, 'orange-d') + pathOf(S, head, 'orange', 180, 160) + pathOf(S, earIn, 'red-d') + pathOf(S, cheek, 'orange-l');
  s += `<ellipse cx="216" cy="146" rx="11" ry="8" fill="#2B2F39" transform="rotate(20 216 146)"/><circle cx="300" cy="168" r="9" fill="#2B2F39"/>`;
  return s;
};
const chromeLike = (S, a, b, c, mid) => S.shape(wedge(256, 256, 164, -30, 90), a, 4) + S.shape(wedge(256, 256, 164, 90, 210), b, 4) + S.shape(wedge(256, 256, 164, 210, 330), c, 4) + S.circle(256, 256, 80, 'white') + S.circle(256, 256, 58, mid);
D['chromium'] = (S) => chromeLike(S, 'blue', 'sky', 'blue-d', 'sky');
D['google-chrome'] = (S) => chromeLike(S, 'amber', 'green', 'red', 'blue');
D['vim'] = (S) => { const V = [[164, 172], [236, 172], [236, 198], [218, 198], [262, 300], [306, 198], [290, 198], [290, 172], [356, 172], [356, 198], [340, 198], [272, 354], [244, 354], [180, 198], [164, 198]];
  return S.shape([[256, 70], [442, 256], [256, 442], [70, 256]], 'green-d', 28) + S.shape([[256, 104], [408, 256], [256, 408], [104, 256]], 'green', 20) +
    `<polygon points="${P(V.map(([x, y]) => [x + 8, y + 10]))}" fill="#15171E" opacity=".35"/><polygon points="${P(V)}" fill="#F1F2F6" stroke="#F1F2F6" stroke-width="6" stroke-linejoin="round"/>`; };
D['gimp'] = (S) => S.circle(236, 280, 146, 'paper') + `<circle cx="300" cy="352" r="28" fill="#C6C9D2"/>` +
  [['#F0545C', 170, 230], ['#F5A524', 220, 180], ['#3CCB7F', 290, 186], ['#4F6BFF', 160, 310]].map(([c, x, y]) => `<circle cx="${x}" cy="${y}" r="26" fill="${c}"/>`).join('') +
  `<g transform="translate(300 300) rotate(-45)"><rect x="0" y="-16" width="150" height="32" rx="16" fill="#2B2F39"/><rect x="-26" y="-18" width="30" height="36" fill="#A7ABB7"/><path d="M-26 -18 Q-80 0 -26 18Z" fill="#8B6CF0"/></g>`;
D['vlc'] = (S) => { const hw = (y) => (96 * (y - 84)) / 288;
  const band = (y0, y1) => `<polygon points="${P([[256 - hw(y0), y0], [256 + hw(y0), y0], [256 + hw(y1), y1], [256 - hw(y1), y1]])}" fill="#fff"/>`;
  return S.shape([[256, 84], [352, 372], [160, 372]], 'orange', 24) + band(170, 206) + band(270, 306) + S.rect(104, 356, 304, 60, 22, 'orange-d'); };
D['libreoffice-writer'] = (S) => office(S, 'blue', st('M142 326 H254 M142 364 H224', W, 16));
D['libreoffice-calc'] = (S) => office(S, 'green', st('M140 318 H256 M140 356 H256 M178 304 V380 M218 304 V380', W, 10));
D['libreoffice-impress'] = (S) => office(S, 'orange', `<rect x="146" y="340" width="22" height="36" rx="4" fill="#fff"/><rect x="184" y="320" width="22" height="56" rx="4" fill="#fff"/><rect x="222" y="306" width="22" height="70" rx="4" fill="#fff"/>`);
D['libreoffice-startcenter'] = (S) => office(S, 'slate', st('M198 316 V374 M169 345 H227', W, 18));
D['thunderbird'] = (S) => S.circle(256, 256, 166, 'sky-l') + S.circle(276, 276, 148, 'blue') +
  S.rect(150, 196, 236, 160, 22, 'white') + st('M168 218 L268 292 L368 218', '#1BA3D6', 16);
D['inkscape'] = (S) => S.circle(256, 256, 164, 'navy') + `<path d="M256 112 L332 244 L292 382 H220 L180 244Z" fill="#fff" stroke="#fff" stroke-width="16" stroke-linejoin="round"/>` + st('M256 190 V284', '#383D4A', 14) + `<circle cx="256" cy="296" r="20" fill="#383D4A"/><rect x="214" y="372" width="84" height="28" rx="8" fill="#8A91A3"/>`;
D['blender'] = (S) => S.shape([[84, 238], [210, 170], [230, 210]], 'orange-d', 12) + S.shape([[120, 310], [200, 262], [220, 300]], 'orange-d', 12) + S.circle(286, 270, 130, 'orange') + S.circle(298, 262, 74, 'white') + S.circle(304, 258, 42, 'blue');
D['com.obsproject.Studio'] = (S) => S.circle(256, 256, 164, 'ink') + `<circle cx="256" cy="256" r="104" fill="none" stroke="#fff" stroke-width="18"/><circle cx="256" cy="256" r="54" fill="#F0545C"/>`;
D['steam'] = (S) => S.circle(150, 326, 76, 'slate-d') + S.circle(362, 326, 76, 'slate-d') + S.rect(80, 150, 352, 200, 100, 'slate-d') + st('M168 226 V302 M130 264 H206', W, 24) + `<circle cx="340" cy="226" r="20" fill="#3CCB7F"/><circle cx="382" cy="264" r="20" fill="#F0545C"/><circle cx="298" cy="264" r="20" fill="#4F6BFF"/><circle cx="340" cy="302" r="20" fill="#F5B83D"/>`;
D['discord'] = (S) => S.circle(256, 256, 164, 'blurple') +
  `<rect x="150" y="176" width="212" height="150" rx="66" fill="#fff"/><circle cx="190" cy="304" r="34" fill="#fff"/><circle cx="322" cy="304" r="34" fill="#fff"/>` +
  `<ellipse cx="216" cy="262" rx="20" ry="24" fill="#5865F2"/><ellipse cx="296" cy="262" rx="20" ry="24" fill="#5865F2"/>`;
D['spotify'] = (S) => S.circle(256, 256, 164, 'green') + st('M156 206 C226 180 300 186 362 216 M172 264 C232 244 290 250 342 274 M188 318 C236 304 280 308 320 326', '#15171E', 26);
D['telegram'] = (S) => S.circle(256, 256, 164, 'sky') + `<path d="M134 250 L374 158 L332 360 L258 312 L224 352 L220 292Z" fill="#fff" stroke="#fff" stroke-width="10" stroke-linejoin="round"/><path d="M220 292 L374 158 L258 312Z" fill="#CFE6FA"/>`;
D['code'] = (S) => S.rect(88, 88, 336, 336, 72, 'sky') + st('M216 184 L148 256 L216 328 M296 184 L364 256 L296 328', W, 32);
D['claude'] = (S) => S.circle(256, 256, 164, 'clay') + Array.from({ length: 10 }, (_, i) => { const a = (i * Math.PI) / 5 - Math.PI / 2, r1 = 26, r2 = i % 2 ? 84 : 108; return st(`M${256 + r1 * Math.cos(a)} ${256 + r1 * Math.sin(a)} L${256 + r2 * Math.cos(a)} ${256 + r2 * Math.sin(a)}`, W, 24); }).join('');
D['chatgpt'] = (S) => S.circle(256, 256, 164, 'ink') + [0, 60, 120].map((r) => `<ellipse cx="256" cy="256" rx="44" ry="98" transform="rotate(${r} 256 256)" fill="none" stroke="#fff" stroke-width="20"/>`).join('');
D['krita'] = (S) => S.circle(256, 256, 164, 'pink') + `<g transform="translate(256 256) rotate(-45)"><rect x="-30" y="-18" width="170" height="36" rx="18" fill="#fff"/><path d="M-30 -22 Q-110 0 -30 22Z" fill="#2B2F39"/></g>`;
D['audacity'] = (S) => S.rect(88, 112, 336, 288, 48, 'navy') + [40, 90, 150, 70, 120, 180, 100, 60, 130, 50].map((h, i) => `<rect x="${130 + i * 26}" y="${256 - h / 2}" width="14" height="${h}" rx="7" fill="#FF8A3D"/>`).join('');
D['kdenlive'] = (S) => S.rect(96, 200, 320, 200, 28, 'slate-d') + S.shape([[96, 140], [404, 104], [412, 168], [104, 204]], 'slate', 10) + st('M150 136 L176 196 M226 128 L252 188 M302 118 L328 180', W, 14) + `<path d="M224 252 L310 300 L224 348Z" fill="#fff" stroke="#fff" stroke-width="16" stroke-linejoin="round"/>`;
D['transmission'] = (S) => S.circle(256, 256, 164, 'red') + st('M256 160 V330 M196 272 L256 332 L316 272', W, 34);
D['signal'] = (S) => S.shape([[150, 340], [236, 340], [118, 420]], 'blue', 16) + S.circle(256, 236, 160, 'blue') + `<circle cx="190" cy="236" r="24" fill="#fff"/><circle cx="256" cy="236" r="24" fill="#fff"/><circle cx="322" cy="236" r="24" fill="#fff"/>`;
D['io.github.dinovlazar.Wisp'] = (S) => {
  if (S.kind === 'flat') {
    const k = 6.6, ox = 256 - 32 * k, oy = 44;
    const T = (p) => P(p.map(([x, y]) => [ox + x * k, oy + y * k]));
    const g = (p, c) => `<polygon points="${T(p)}" fill="${c}" stroke="${c}" stroke-width="10" stroke-linejoin="round"/>`;
    return g([[8, 6], [26, 20], [14, 32]], '#8197FF') + g([[56, 6], [38, 20], [50, 32]], '#5D78FF') +
      g([[12, 12], [22, 20], [15, 26]], '#2B2F39') + g([[52, 12], [42, 20], [49, 26]], '#2B2F39') +
      g([[26, 20], [32, 18], [32, 58], [6, 38], [14, 32]], '#8197FF') + g([[38, 20], [32, 18], [32, 58], [58, 38], [50, 32]], '#5D78FF') +
      g([[22, 42], [32, 40], [42, 42], [32, 58]], '#F1F2F6') +
      `<circle cx="${ox + 23 * k}" cy="${oy + 34 * k}" r="20" fill="#15171E"/><circle cx="${ox + 41 * k}" cy="${oy + 34 * k}" r="20" fill="#15171E"/>` +
      `<circle cx="${ox + 21.5 * k}" cy="${oy + 32.5 * k}" r="6" fill="#fff"/><circle cx="${ox + 39.5 * k}" cy="${oy + 32.5 * k}" r="6" fill="#fff"/>` +
      g([[29, 53], [35, 53], [32, 57]], '#15171E') + `<circle cx="408" cy="410" r="32" fill="#4F6BFF"/>`;
  }
  const will = require('fs').readFileSync(require('path').join(__dirname, '../../character/icon/will-icon.svg'), 'utf8')
    .replace(/^[\s\S]*?<svg[^>]*>/, '').replace(/<\/svg>\s*$/, '').replace(/<!--.*?-->/g, '');
  return `<g transform="translate(45 44) scale(6.6)">${will}</g><circle cx="408" cy="410" r="32" fill="#4F6BFF"/>`;
};
// Wisp Store (Phase 5.02): a blue shopping bag with the Prompt mark's chevron and Will's orange dot.
D['io.github.dinovlazar.WispStore'] = (S) => st('M196 196 V156 a60 60 0 0 1 120 0 V196', '#2F43B8', 24) + S.rect(104, 168, 304, 248, 40, 'blue') + st('M196 238 L262 292 L196 346', W, 30) + `<circle cx="322" cy="334" r="21" fill="#FF8A3D"/>`;
// places
D['folder'] = (S) => folder(S);
for (const [k, e] of Object.entries({ 'folder-documents': 'documents', 'folder-download': 'download', 'folder-music': 'music', 'folder-pictures': 'pictures', 'folder-videos': 'videos', 'folder-templates': 'templates', 'folder-publicshare': 'publicshare', 'folder-remote': 'remote', 'user-home': 'home', 'user-desktop': 'desktop' }))
  D[k] = (S) => folder(S, EM[e]);
D['user-trash'] = (S) => trash(S, false);
D['user-trash-full'] = (S) => trash(S, true);
// devices
D['drive-harddisk'] = harddisk;
D['drive-removable-media'] = (S) => S.rect(208, 84, 96, 104, 12, 'gray-l') + `<rect x="230" y="116" width="18" height="18" fill="#5A5F70"/><rect x="266" y="116" width="18" height="18" fill="#5A5F70"/>` + S.rect(168, 176, 176, 252, 36, 'blue') + `<circle cx="256" cy="330" r="22" fill="#fff"/>`;
D['computer'] = (S) => monitor(S, 'blue', '');
// mimetypes
D['text-x-generic'] = (S) => page(S) + st('M176 200 H344 M176 248 H344 M176 296 H344 M176 344 H284', '#A7ABB7', 18);
D['text-x-script'] = (S) => page(S) + st('M184 236 L232 274 L184 312', '#383D4A', 22) + st('M256 316 H324', '#4F6BFF', 22);
D['text-html'] = (S) => page(S) + st('M206 228 L164 274 L206 320 M314 228 L356 274 L314 320 M276 212 L244 336', '#FF8A3D', 20);
D['application-x-executable'] = (S) => page(S) + B.poly(gearPts(260, 286, 82, 62, 8), '#5D6474', 'stroke="#5D6474" stroke-width="10" stroke-linejoin="round"') + `<circle cx="260" cy="286" r="26" fill="#EEEFF2"/>`;
D['image-x-generic'] = (S) => mime(S, `<circle cx="214" cy="322" r="14" fill="#F5B83D"/><path d="M132 392 L184 338 L214 370 L240 344 L268 392Z" fill="#fff"/>`, 'sky');
D['audio-x-generic'] = (S) => mime(S, `<circle cx="186" cy="364" r="20" fill="#fff"/>` + st('M204 364 V314 L238 324', W, 12), 'purple');
D['video-x-generic'] = (S) => mime(S, `<path d="M180 318 L234 345 L180 372Z" fill="#fff" stroke="#fff" stroke-width="10" stroke-linejoin="round"/>`, 'red');
D['package-x-generic'] = D['org.gnome.FileRoller'];
D['application-pdf'] = (S) => mime(S, st('M140 326 H256 M140 364 H220', W, 16) + st('M176 200 H344 M176 248 H344', '#A7ABB7', 18), 'red');
D['x-office-document'] = (S) => D['libreoffice-writer'](S);
D['x-office-spreadsheet'] = (S) => D['libreoffice-calc'](S);
D['x-office-presentation'] = (S) => D['libreoffice-impress'](S);
D['font-x-generic'] = D['org.gnome.font-viewer'];

/* contexts and aliases (alias -> drawn name) */
const CTX = {
  apps: ['org.gnome.Nautilus', 'org.gnome.Ptyxis', 'org.mozilla.firefox', 'org.gnome.Settings', 'org.gnome.TextEditor', 'io.github.dinovlazar.Wisp', 'io.github.dinovlazar.WispStore',
    ...Object.keys(D).filter((k) => /^(org\.gnome|com\.obs)/.test(k)),
    'firefox', 'chromium', 'google-chrome', 'vim', 'gimp', 'vlc', 'libreoffice-writer', 'libreoffice-calc', 'libreoffice-impress', 'libreoffice-startcenter',
    'thunderbird', 'inkscape', 'blender', 'steam', 'discord', 'spotify', 'telegram', 'code', 'claude', 'chatgpt', 'krita', 'audacity', 'kdenlive', 'transmission', 'signal'],
  places: ['folder', 'folder-documents', 'folder-download', 'folder-music', 'folder-pictures', 'folder-videos', 'folder-templates', 'folder-publicshare', 'folder-remote', 'user-home', 'user-desktop', 'user-trash', 'user-trash-full'],
  devices: ['drive-harddisk', 'drive-removable-media', 'computer'],
  mimetypes: ['text-x-generic', 'text-x-script', 'text-html', 'application-x-executable', 'image-x-generic', 'audio-x-generic', 'video-x-generic', 'package-x-generic', 'application-pdf', 'x-office-document', 'x-office-spreadsheet', 'x-office-presentation', 'font-x-generic'],
};
// The five icons from the chosen preview keep their hand-drawn versions.
const HAND = { 'org.gnome.Nautilus': 'files', 'org.gnome.Ptyxis': 'terminal', 'org.mozilla.firefox': null, 'org.gnome.Settings': 'settings', 'org.gnome.TextEditor': 'editor' };
const ALIASES = {
  apps: {
    'org.gnome.Nautilus': ['system-file-manager', 'nautilus', 'org.gnome.Files'],
    'org.gnome.Ptyxis': ['org.gnome.Console', 'utilities-terminal', 'org.gnome.Terminal', 'gnome-terminal', 'ptyxis', 'kitty', 'Alacritty', 'com.mitchellh.ghostty'],
    'org.mozilla.firefox': [],
    'firefox': ['org.mozilla.firefox.alias'],
    'org.gnome.Settings': ['preferences-system', 'gnome-control-center', 'org.gnome.tweaks'],
    'org.gnome.TextEditor': ['accessories-text-editor', 'org.gnome.gedit', 'gedit', 'text-editor'],
    'io.github.dinovlazar.Wisp': ['wisp', 'io.github.dinovlazar.Wisp.Harness'],
    'org.gnome.Software': ['system-software-install', 'gnome-software', 'org.gnome.Software.Devel'],
    'org.gnome.Calculator': ['accessories-calculator', 'gnome-calculator'],
    'org.gnome.Calendar': ['gnome-calendar', 'x-office-calendar'],
    'org.gnome.clocks': ['gnome-clocks'],
    'org.gnome.Weather': ['gnome-weather'],
    'org.gnome.Maps': ['gnome-maps'],
    'org.gnome.Contacts': ['gnome-contacts', 'x-office-address-book'],
    'org.gnome.Snapshot': ['org.gnome.Cheese', 'cheese', 'camera-photo'],
    'org.gnome.Loupe': ['org.gnome.eog', 'eog', 'image-viewer'],
    'org.gnome.Papers': ['org.gnome.Evince', 'evince', 'org.gnome.Documents'],
    'org.gnome.DiskUtility': ['gnome-disks'],
    'org.gnome.SystemMonitor': ['gnome-system-monitor', 'utilities-system-monitor', 'io.missioncenter.MissionCenter'],
    'org.gnome.Logs': ['gnome-logs'],
    'org.gnome.Characters': ['gnome-characters'],
    'org.gnome.font-viewer': ['gnome-font-viewer'],
    'org.gnome.Connections': ['gnome-connections'],
    'org.gnome.Yelp': ['help-browser', 'yelp'],
    'org.gnome.Extensions': ['gnome-extensions', 'com.mattjakeman.ExtensionManager'],
    'org.gnome.baobab': ['baobab'],
    'org.gnome.SimpleScan': ['simple-scan', 'scanner'],
    'org.gnome.Showtime': ['org.gnome.Totem', 'totem', 'multimedia-video-player'],
    'org.gnome.Decibels': ['org.gnome.Music', 'gnome-music', 'multimedia-audio-player', 'org.gnome.Rhythmbox3', 'rhythmbox'],
    'org.gnome.Boxes': ['gnome-boxes'],
    'org.gnome.FileRoller': ['file-roller'],
    'org.gnome.Tour': ['gnome-tour'],
    'com.obsproject.Studio': ['obs'],
    'chromium': ['org.chromium.Chromium', 'chromium-browser', 'io.github.ungoogled_software.ungoogled_chromium'],
    'google-chrome': ['com.google.Chrome'],
    'vim': ['gvim', 'org.vim.Vim', 'nvim', 'io.neovim.nvim'],
    'gimp': ['org.gimp.GIMP'],
    'vlc': ['org.videolan.VLC'],
    'libreoffice-writer': ['org.libreoffice.LibreOffice.writer'],
    'libreoffice-calc': ['org.libreoffice.LibreOffice.calc'],
    'libreoffice-impress': ['org.libreoffice.LibreOffice.impress'],
    'libreoffice-startcenter': ['org.libreoffice.LibreOffice', 'libreoffice-main'],
    'thunderbird': ['org.mozilla.Thunderbird', 'net.thunderbird.Thunderbird', 'org.gnome.Geary', 'geary', 'evolution', 'org.gnome.Evolution', 'mail-client'],
    'inkscape': ['org.inkscape.Inkscape'],
    'blender': ['org.blender.Blender'],
    'steam': ['com.valvesoftware.Steam'],
    'discord': ['com.discordapp.Discord', 'dev.vencord.Vesktop'],
    'spotify': ['spotify-client', 'com.spotify.Client'],
    'telegram': ['org.telegram.desktop', 'telegram-desktop'],
    'code': ['com.visualstudio.code', 'visual-studio-code', 'code-oss', 'com.vscodium.codium', 'vscodium'],
    'claude': ['claude-desktop', 'com.anthropic.Claude'],
    'chatgpt': ['com.openai.ChatGPT', 'openai-chatgpt'],
    'krita': ['org.kde.krita'],
    'audacity': ['org.audacityteam.Audacity'],
    'kdenlive': ['org.kde.kdenlive'],
    'transmission': ['com.transmissionbt.Transmission', 'transmission-gtk', 'org.qbittorrent.qBittorrent', 'qbittorrent'],
    'signal': ['org.signal.Signal', 'signal-desktop'],
  },
  places: { 'folder': ['folder-open', 'folder-drag-accept', 'inode-directory'], 'folder-download': ['folder-downloads'], 'user-trash': ['trash-empty'], 'user-trash-full': ['trash-full'] },
  devices: { 'drive-harddisk': ['drive-harddisk-system', 'drive-multidisk'], 'drive-removable-media': ['drive-removable-media-usb', 'media-removable'], 'computer': ['video-display'] },
  mimetypes: {
    'text-x-generic': ['text-plain', 'application-x-generic', 'unknown'], 'text-x-script': ['application-x-shellscript', 'text-x-python', 'text-x-csrc', 'text-x-javascript', 'application-json'],
    'text-html': ['application-xhtml+xml'], 'application-x-executable': ['application-x-sharedlib', 'application-x-desktop'],
    'package-x-generic': ['application-zip', 'application-x-compressed-tar', 'application-x-tar', 'application-x-7z-compressed', 'application-x-rpm', 'application-vnd.flatpak.ref', 'application-x-xz-compressed-tar'],
    'x-office-document': ['application-vnd.oasis.opendocument.text', 'application-vnd.openxmlformats-officedocument.wordprocessingml.document', 'application-msword'],
    'x-office-spreadsheet': ['application-vnd.oasis.opendocument.spreadsheet', 'application-vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'text-csv'],
    'x-office-presentation': ['application-vnd.oasis.opendocument.presentation', 'application-vnd.openxmlformats-officedocument.presentationml.presentation'],
  },
};
delete ALIASES.apps['firefox'];
ALIASES.apps['org.mozilla.firefox'] = ['firefox', 'web-browser', 'org.gnome.Epiphany', 'epiphany'];
CTX.apps = CTX.apps.filter((n) => n !== 'firefox');

function draw(style, name) {
  const S = style === 'flat' ? FLAT : FACET;
  const pack = style === 'flat' ? B.flat : B.facet;
  if (name === 'org.mozilla.firefox') return svg(D['firefox'](S));
  if (HAND[name]) return pack[HAND[name]]();
  if (name === 'org.gnome.Ptyxis') return pack.terminal();
  return svg(D[name](S));
}
// The generic "web browser" globe from the preview is used by GNOME Web, the default Firefox keeps its own drawing.
ALIASES.apps['org.mozilla.firefox'] = ['firefox'];
ALIASES.apps['org.gnome.Epiphany'] = ['epiphany', 'web-browser'];
CTX.apps.splice(3, 0, 'org.gnome.Epiphany');
const drawAll = (style, name) => (name === 'org.gnome.Epiphany' ? (style === 'flat' ? B.flat : B.facet).browser() : draw(style, name));
module.exports = { CTX, ALIASES, draw: drawAll };
