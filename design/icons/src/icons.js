// Wisp icon pack previews v1: three styles, five apps each. Every icon is a 512x512 SVG string.
const APPS = [
  { id: 'files', label: 'Files' },
  { id: 'terminal', label: 'Terminal' },
  { id: 'browser', label: 'Web browser' },
  { id: 'settings', label: 'Settings' },
  { id: 'editor', label: 'Text editor' },
];
let uid = 0;
const U = (p) => `${p}${++uid}`;
const svg = (body, defs = '') =>
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512"><defs>${defs}</defs>${body}</svg>`;
const pts = (a) => a.map((p) => p.map((v) => +v.toFixed(2)).join(',')).join(' ');
const poly = (a, fill, extra = '') => `<polygon points="${pts(a)}" fill="${fill}" ${extra}/>`;

function gearPts(cx, cy, ro, ri, n, tip = 0.42, base = 0.62) {
  const out = [];
  const step = (Math.PI * 2) / n;
  for (let i = 0; i < n; i++) {
    const a = i * step - Math.PI / 2;
    const bh = (step * base) / 2, th = (step * tip) / 2;
    out.push([cx + ri * Math.cos(a - bh), cy + ri * Math.sin(a - bh)]);
    out.push([cx + ro * Math.cos(a - th), cy + ro * Math.sin(a - th)]);
    out.push([cx + ro * Math.cos(a + th), cy + ro * Math.sin(a + th)]);
    out.push([cx + ri * Math.cos(a + bh), cy + ri * Math.sin(a + bh)]);
  }
  return out;
}
function ngon(cx, cy, r, n, rot = 0) {
  return Array.from({ length: n }, (_, i) => {
    const a = rot + (i / n) * Math.PI * 2;
    return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  });
}
function squircle(cx, cy, half, n = 5, steps = 240) {
  const p = [];
  for (let i = 0; i < steps; i++) {
    const t = (i / steps) * Math.PI * 2, c = Math.cos(t), s = Math.sin(t);
    p.push([cx + half * Math.sign(c) * Math.abs(c) ** (2 / n), cy + half * Math.sign(s) * Math.abs(s) ** (2 / n)]);
  }
  return 'M' + p.map((q) => q.map((v) => v.toFixed(2)).join(' ')).join(' L') + ' Z';
}

/* ---------- Pack A: Flat ---------- */
const flat = {
  files: () => svg(`
    <path d="M96 152 q0-18 18-18 h96 q12 0 19 9 l20 25 h155 q18 0 18 18 v190 q0 18-18 18 H114 q-18 0-18-18Z" fill="#3D56D6"/>
    <rect x="124" y="186" width="264" height="80" rx="10" fill="#F1F2F6"/>
    <path d="M96 226 q0-16 16-16 h288 q16 0 16 16 v152 q0 18-18 18 H114 q-18 0-18-18Z" fill="#5D78FF"/>
    <rect x="96" y="210" width="320" height="10" fill="#7D93FF"/>`),
  terminal: () => svg(`
    <rect x="80" y="112" width="352" height="288" rx="34" fill="#383D4A"/>
    <path d="M80 146 q0-34 34-34 h284 q34 0 34 34 v14 H80Z" fill="#2B2F39"/>
    <path d="M148 212 L216 262 L148 312" fill="none" stroke="#F1F2F6" stroke-width="30" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M250 312 H334" stroke="#7D90FF" stroke-width="30" stroke-linecap="round"/>`),
  browser: () => {
    const c = U('c');
    return svg(`
    <circle cx="256" cy="256" r="156" fill="#2E9BF0"/>
    <circle cx="256" cy="256" r="156" fill="#1F7FD6" opacity=".0"/>
    <g clip-path="url(#${c})"><g fill="none" stroke="#FFFFFF" stroke-width="16" stroke-linecap="round" opacity=".95">
      <ellipse cx="256" cy="256" rx="66" ry="156"/>
      <path d="M100 256 H412"/><path d="M128 178 H384"/><path d="M128 334 H384"/>
    </g></g>`, `<clipPath id="${c}"><circle cx="256" cy="256" r="146"/></clipPath>`);
  },
  settings: () => svg(`
    ${poly(gearPts(256, 256, 166, 132, 9), '#5D6474', 'stroke="#5D6474" stroke-width="14" stroke-linejoin="round"')}
    <circle cx="256" cy="256" r="88" fill="#D3D6DE"/>
    <circle cx="256" cy="256" r="40" fill="#4F6BFF"/>`),
  editor: () => svg(`
    <path d="M142 92 h166 l82 82 v226 q0 18-18 18 H142 q-18 0-18-18 V110 q0-18 18-18Z" fill="#EEEFF2"/>
    <path d="M308 92 v64 q0 18 18 18 h64Z" fill="#C6C9D2"/>
    <g fill="#A7ABB7"><rect x="166" y="214" width="180" height="18" rx="9"/><rect x="166" y="256" width="180" height="18" rx="9"/><rect x="166" y="298" width="120" height="18" rx="9"/></g>
    <circle cx="372" cy="378" r="78" fill="#F5A524"/>
    <g transform="translate(366 384) rotate(-45)" fill="#FFFFFF">
      <rect x="-46" y="-13" width="70" height="26" rx="4"/><polygon points="28,-13 28,13 50,0"/>
    </g>`),
};

/* ---------- Pack B: Glossy tile ---------- */
function tile(fillA, fillB, inner, dir = 'v') {
  const g = U('g'), h = U('h'), cl = U('cl'), sh = U('sh');
  const sq = squircle(256, 256, 224);
  const [x2, y2] = dir === 'd' ? [1, 1] : [0, 1];
  const defs = `
    <linearGradient id="${g}" x1="0" y1="0" x2="${x2}" y2="${y2}"><stop offset="0" stop-color="${fillA}"/><stop offset="1" stop-color="${fillB}"/></linearGradient>
    <linearGradient id="${h}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".38"/><stop offset=".45" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <clipPath id="${cl}"><path d="${sq}"/></clipPath>
    <filter id="${sh}" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="10" stdDeviation="11" flood-color="#0b0d14" flood-opacity=".28"/></filter>`;
  const body = `
    <g filter="url(#${sh})"><path d="${sq}" fill="url(#${g})"/></g>
    <g clip-path="url(#${cl})">${inner}<path d="${sq}" fill="url(#${h})"/></g>
    <path d="${sq}" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width="3"/>`;
  return { defs, body };
}
const gsh = (id) => `<filter id="${id}" x="-30%" y="-30%" width="160%" height="170%"><feDropShadow dx="0" dy="7" stdDeviation="7" flood-color="#0b0d14" flood-opacity=".3"/></filter>`;
const lg = (id, a, b, x2 = 0, y2 = 1) => `<linearGradient id="${id}" x1="0" y1="0" x2="${x2}" y2="${y2}"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient>`;
const glossy = {
  files: () => {
    const s = U('s'), b = U('b'), f = U('f');
    const t = tile('#FBFBFD', '#D9DDE8', `
      <g filter="url(#${s})">
        <path d="M100 168 q0-20 20-20 h94 q13 0 21 10 l18 22 h139 q20 0 20 20 v176 q0 20-20 20 H120 q-20 0-20-20Z" fill="url(#${b})"/>
        <rect x="126" y="196" width="260" height="70" rx="10" fill="#FFFFFF"/>
        <rect x="140" y="212" width="232" height="58" rx="8" fill="#EDF0FA"/>
        <path d="M100 238 q0-18 18-18 h276 q18 0 18 18 v138 q0 20-20 20 H120 q-20 0-20-20Z" fill="url(#${f})"/>
        <path d="M118 222 h276" stroke="#fff" stroke-opacity=".7" stroke-width="3" stroke-linecap="round"/>
      </g>`);
    return svg(t.body, t.defs + gsh(s) + lg(b, '#5F7BFF', '#2F45C9') + lg(f, '#A6B8FF', '#5470FF'));
  },
  terminal: () => {
    const s = U('s'), gl = U('gl'), scr = U('scr');
    const t = tile('#454B5C', '#111318', `
      <g filter="url(#${s})"><rect x="90" y="104" width="332" height="304" rx="40" fill="url(#${scr})" stroke="#000" stroke-opacity=".6" stroke-width="3"/></g>
      <path d="M138 194 L196 240 L138 286" fill="none" stroke="#EEF0F6" stroke-width="26" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M226 286 H300" stroke="#7D90FF" stroke-width="26" stroke-linecap="round" filter="url(#${gl})"/>
      <path d="M226 286 H300" stroke="#9AA9FF" stroke-width="26" stroke-linecap="round"/>`);
    return svg(t.body, t.defs + gsh(s) + lg(scr, '#1A1D25', '#07080B') +
      `<filter id="${gl}" x="-50%" y="-200%" width="200%" height="500%"><feGaussianBlur stdDeviation="10"/></filter>`);
  },
  browser: () => {
    const s = U('s'), r = U('r'), c = U('c');
    const t = tile('#73D8FF', '#2E55F5', `
      <g filter="url(#${s})"><circle cx="256" cy="256" r="146" fill="url(#${r})"/></g>
      <g clip-path="url(#${c})" fill="none" stroke="#4F6BFF" stroke-opacity=".55" stroke-width="10">
        <ellipse cx="256" cy="256" rx="62" ry="146"/><ellipse cx="256" cy="256" rx="120" ry="146"/>
        <path d="M100 256 H412"/><path d="M110 180 H402"/><path d="M110 332 H402"/>
      </g>
      <ellipse cx="206" cy="176" rx="58" ry="30" fill="#fff" opacity=".55" transform="rotate(-30 206 176)"/>`, 'd');
    return svg(t.body, t.defs + gsh(s) + `<radialGradient id="${r}" cx=".35" cy=".3" r=".8"><stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#C7D6FF"/></radialGradient><clipPath id="${c}"><circle cx="256" cy="256" r="146"/></clipPath>`);
  },
  settings: () => {
    const s = U('s'), m = U('m'), r1 = U('r1'), hub = U('hub');
    const t = tile('#F4F5F8', '#BCC0CA', `
      <g filter="url(#${s})">${poly(gearPts(256, 256, 160, 130, 12), `url(#${m})`, 'stroke="#80858F" stroke-width="3" stroke-linejoin="round"')}</g>
      <circle cx="256" cy="256" r="96" fill="url(#${r1})"/>
      <circle cx="256" cy="256" r="76" fill="#DADDE4"/>
      <circle cx="256" cy="256" r="34" fill="url(#${hub})"/>
      <circle cx="246" cy="244" r="9" fill="#fff" opacity=".8"/>`);
    return svg(t.body, t.defs + gsh(s) + lg(m, '#EEF0F4', '#878C98', 1, 1) + lg(r1, '#8D929E', '#F2F3F6', 1, 1) +
      `<radialGradient id="${hub}" cx=".35" cy=".3" r=".8"><stop offset="0" stop-color="#9FB0FF"/><stop offset="1" stop-color="#3048D8"/></radialGradient>`);
  },
  editor: () => {
    const s = U('s'), band = U('band'), body = U('body'), tip = U('tip');
    const t = tile('#FFFFFF', '#EFEDE7', `
      <rect x="0" y="0" width="512" height="128" fill="url(#${band})"/>
      <rect x="0" y="122" width="512" height="6" fill="#000" opacity=".08"/>
      <g stroke="#C7D2F4" stroke-width="4">${[190, 232, 274, 316, 358, 400].map((y) => `<path d="M80 ${y} H432"/>`).join('')}</g>
      <g filter="url(#${s})" transform="translate(178 412) rotate(-48)">
        <rect x="-34" y="-24" width="36" height="48" rx="8" fill="#4F6BFF"/>
        <rect x="0" y="-24" width="26" height="48" fill="#C5C9D3"/>
        <rect x="26" y="-24" width="200" height="48" fill="url(#${body})"/>
        <polygon points="226,-24 226,24 282,0" fill="url(#${tip})"/>
        <polygon points="262,-9 262,9 282,0" fill="#15171E"/>
      </g>`);
    return svg(t.body, t.defs + gsh(s) + lg(band, '#FFD873', '#F5A524') + lg(body, '#FFC160', '#E07A00') + lg(tip, '#FBE3BC', '#E4B97C'));
  },
};

/* ---------- Pack C: Facet (low-poly, like Will) ---------- */
const L = (() => { const x = -1, y = -1.25, m = Math.hypot(x, y); return [x / m, y / m]; })();
const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const mix = (a, b, t) => { const A = hex(a), B = hex(b); return '#' + A.map((v, i) => Math.round(v + (B[i] - v) * t).toString(16).padStart(2, '0')).join(''); };
const ramp3 = (r, t) => (t < 0.5 ? mix(r[0], r[1], t * 2) : mix(r[1], r[2], (t - 0.5) * 2));
function gem(points, ramp, center, gamma = 1) {
  const c = center || points.reduce((a, p) => [a[0] + p[0] / points.length, a[1] + p[1] / points.length], [0, 0]);
  let out = '';
  for (let i = 0; i < points.length; i++) {
    const p = points[i], q = points[(i + 1) % points.length];
    const mx = (p[0] + q[0]) / 2 - c[0], my = (p[1] + q[1]) / 2 - c[1], m = Math.hypot(mx, my) || 1;
    let t = ((mx / m) * L[0] + (my / m) * L[1] + 1) / 2;
    t = Math.pow(t, gamma);
    const col = ramp3(ramp, t);
    out += poly([c, p, q], col, `stroke="${col}" stroke-width="1.2" stroke-linejoin="round"`);
  }
  return out;
}
const R = {
  blue: ['#2F3A9E', '#4F6BFF', '#AAB6FF'],
  blueLight: ['#4E62E8', '#8C9CFF', '#DDE3FF'],
  navy: ['#10122A', '#1F2457', '#3A45AD'],
  cyan: ['#0A5F86', '#1BA3D6', '#9BE6FA'],
  slate: ['#3E4459', '#7C849E', '#D7DBE6'],
  slateDark: ['#262B3B', '#4A5068', '#8C93AA'],
  paper: ['#B9C1E6', '#E3E7F8', '#FFFFFF'],
  amber: ['#B86A00', '#F5A524', '#FFE1A0'],
};
const facet = {
  files: () => svg(`
    ${gem([[100, 140], [214, 140], [244, 172], [412, 172], [412, 380], [100, 380]], R.blue, [230, 250])}
    ${poly([[126, 196], [386, 196], [386, 260], [126, 260]], '#F4F6FF')}
    ${poly([[126, 196], [386, 196], [256, 228]], '#FFFFFF')}
    ${gem([[88, 226], [424, 226], [402, 392], [110, 392]], R.blueLight, [220, 280])}`),
  terminal: () => svg(`
    ${gem([[112, 104], [400, 104], [432, 136], [432, 376], [400, 408], [112, 408], [80, 376], [80, 136]], R.navy, [230, 230])}
    ${poly([[140, 190], [172, 172], [236, 248], [210, 270]], '#FFFFFF')}
    ${poly([[210, 270], [236, 248], [172, 324], [140, 306]], '#C9D0F5')}
    ${poly([[252, 300], [336, 300], [326, 332], [242, 332]], '#7D90FF')}
    ${poly([[252, 300], [336, 300], [289, 316]], '#AAB6FF')}`),
  browser: () => {
    const ring = ngon(256, 256, 150, 14, -Math.PI / 2);
    const merid = Array.from({ length: 9 }, (_, i) => { const a = -Math.PI / 2 + (i / 8) * Math.PI; return [256 + 62 * Math.cos(a), 256 + 150 * Math.sin(a)]; });
    return svg(`
    ${gem(ring, R.cyan, [236, 236])}
    <g fill="none" stroke="#FFFFFF" stroke-opacity=".9" stroke-width="12" stroke-linejoin="round" stroke-linecap="round">
      <polyline points="${pts(merid)}"/><polyline points="${pts(merid.map(([x, y]) => [512 - x, y]))}"/>
      <path d="M116 256 H396"/><path d="M142 186 H370"/><path d="M142 326 H370"/>
    </g>`);
  },
  settings: () => svg(`
    ${gem(gearPts(256, 256, 166, 128, 9), R.slate, [240, 240])}
    ${gem(ngon(256, 256, 84, 8, Math.PI / 8), R.slateDark, [270, 270])}
    ${gem(ngon(256, 256, 38, 6), ['#2F45C9', '#4F6BFF', '#AAB6FF'], [248, 248])}`),
  editor: () => svg(`
    ${gem([[140, 92], [306, 92], [372, 158], [372, 412], [140, 412]], R.paper, [240, 230])}
    ${poly([[306, 92], [306, 158], [372, 158]], '#9AA6DA')}
    <g fill="#5566D8">${[204, 246, 288].map((y, i) => `<rect x="172" y="${y}" width="${i === 2 ? 110 : 168}" height="16"/>`).join('')}</g>
    <g transform="translate(270 430) rotate(-45)">
      ${poly([[-26, -22], [0, -22], [0, 0], [-26, 0]], '#7D90FF')}${poly([[-26, 0], [0, 0], [0, 22], [-26, 22]], '#3A45AD')}
      ${poly([[0, -22], [160, -22], [160, 0], [0, 0]], '#FFC15C')}${poly([[0, 0], [160, 0], [160, 22], [0, 22]], '#D98300')}
      ${poly([[160, -22], [160, 0], [210, 0]], '#FFE9C2')}${poly([[160, 0], [160, 22], [210, 0]], '#E8C48E')}
      ${poly([[192, -7], [192, 7], [210, 0]], '#15171E')}
    </g>`),
};

const PACKS = [
  { key: 'flat', letter: 'A', name: 'Flat', blurb: 'Flat colours, no gradients. Each icon takes the shape of its object: a folder, a page, a gear.', after: 'From your first image', make: flat },
  { key: 'glossy', letter: 'B', name: 'Glossy tile', blurb: 'Every icon sits on the same rounded tile, with soft gradients, a light sheen and a shadow.', after: 'From your second image', make: glossy },
  { key: 'facet', letter: 'C', name: 'Facet', blurb: 'Low-poly shapes cut into flat facets lit from the top left, the same way Will is drawn.', after: 'Wisp’s own, from Will', make: facet },
];
if (typeof module !== 'undefined') module.exports = { APPS, PACKS, flat, facet, glossy, gem, gearPts, ngon, poly, pts, svg, mix, R };
