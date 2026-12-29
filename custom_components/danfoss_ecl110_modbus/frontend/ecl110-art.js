/* ECL110 overview drawing by Juulsen, in the same design language as the Nilan CTS602 card:
 * a cabinet with broad flow lines, large temperature cards, one gauge and value cards.
 * The portrait layout is a separate, simpler drawing and not a scaled-down plant.
 * values = { id: { text, bind, alarm, state, ratio } }; patch() updates them in place. */
(function (root) {
  const FONT = 'Roboto, -apple-system, Segoe UI, Arial, sans-serif';
  const DASH = '–';

  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
  const item = (values, id) => (values && values[id]) || {};
  const shown = (values, id) => {
    const text = item(values, id).text;
    return text == null || text === '' ? DASH : String(text);
  };

  function fontSize(text, width, preferred) {
    const len = Math.max(1, Array.from(String(text)).length);
    const size = (width - 8) / (len * 0.56);
    return Math.max(8, Math.min(preferred, Math.round(size * 10) / 10));
  }

  function variant(plant) {
    return {
      connection: plant && plant.connection === 'direkte' ? 'direkte' : 'veksler',
      valve: plant && plant.valve === '2vejs' ? '2vejs' : '3vejs',
    };
  }

  /* A live text node. `anchor` picks which edge of the slot the text hangs from. */
  function value(values, id, x, y, w, size, anchor = 'middle') {
    const text = shown(values, id);
    const at = anchor === 'start' ? x : anchor === 'end' ? x + w : x + w / 2;
    const bind = item(values, id).bind;
    return `<text class='nd-value' data-live='${id}'${bind ? ` data-bind='${esc(bind)}'` : ''} data-max='${w}' data-size='${size}' x='${at}' y='${y}' text-anchor='${anchor}' dominant-baseline='central' font-size='${fontSize(text, w, size)}'>${esc(text)}</text>`;
  }

  /* Everything inside shares one history target, alarm colour and animation state. */
  function group(values, id, body) {
    const { bind, alarm, state } = item(values, id);
    return `<g data-group='${id}'${bind ? ` data-bind='${esc(bind)}'` : ''} data-alarm='${alarm ? 'on' : 'off'}' data-state='${esc(state || '')}'>${body}</g>`;
  }

  const label = (x, y, text, cls = 'nd-label', anchor = 'start') => `<text x='${x}' y='${y}' class='${cls}' text-anchor='${anchor}'>${text}</text>`;
  const rect = (x, y, w, h, cls, rx = 2) => `<rect x='${x}' y='${y}' width='${w}' height='${h}' rx='${rx}' class='${cls}'/>`;
  const line = (d, cls) => `<path d='${d}' class='${cls}'/>`;
  const ribbon = (d, stroke, width) => `<path d='${d}' fill='none' stroke='${stroke}' stroke-width='${width}' stroke-linecap='round' stroke-linejoin='round'/>`;

  function chevrons(points, direction, r, start = 0) {
    return points.map(([x, y], index) => {
      const dx = direction === 'right' ? r / 2 : -r / 2;
      return `<polyline points='${x - dx},${y - r} ${x + dx},${y} ${x - dx},${y + r}' class='nd-flow ecl-flow' style='animation-delay:${((start + index) * 0.18).toFixed(2)}s'/>`;
    }).join('');
  }

  function gradient(id, from, to, x1, y1, x2, y2) {
    return `<linearGradient id='${id}' gradientUnits='userSpaceOnUse' x1='${x1}' y1='${y1}' x2='${x2}' y2='${y2}'>`
      + `<stop offset='0' style='stop-color:var(--${from})'/><stop offset='1' style='stop-color:var(--${to})'/></linearGradient>`;
  }

  /* The outer group places the pump; only the inner group spins. */
  function pump(x, y, r) {
    const blade = 'M 0,-4 C 12,-8 22,-28 7,-30 -2,-18 -1,-8 0,-4 Z';
    const blades = [0, 120, -120].map((angle) => `<path class='nd-blade' d='${blade}' transform='rotate(${angle})'/>`).join('');
    return `<circle cx='${x}' cy='${y}' r='${r}' class='nd-equip'/>`
      + `<g transform='translate(${x} ${y}) scale(${Math.round(r / 34 * 100) / 100})'><g class='ecl-rotor'><circle r='30' fill='none'/>${blades}<circle r='5.5' class='nd-pivot'/></g></g>`;
  }

  /* Motorised control valve. The third port points down to the bypass. */
  function valve(kind, x, y, s, stem) {
    const tri = (a, b, c, d) => `<path d='M${x},${y} L${a},${b} L${c},${d} Z' class='nd-equip'/>`;
    const h = s * 0.7;
    return `<g data-valve='${kind}'>`
      + line(`M${x},${y} V${y - stem}`, 'nd-strong')
      + tri(x - s, y - h, x - s, y + h)
      + tri(x + s, y - h, x + s, y + h)
      + (kind === '3vejs' ? tri(x - h, y + s, x + h, y + s) : '')
      + `<g class='ecl-motor'>${rect(x - s * 0.8, y - stem - s * 1.3, s * 1.6, s * 1.3, 'nd-equip', 4)}`
      + `<text x='${x}' y='${y - stem - s * 0.65}' text-anchor='middle' dominant-baseline='central' class='nd-motor' font-size='${s * 0.85}'>M</text></g></g>`;
  }

  function ring(values, cx, cy, r, width) {
    const length = Math.round(2 * Math.PI * r * 10) / 10;
    const part = Math.max(0, Math.min(1, Number(item(values, 'ring').ratio) || 0));
    return `<circle cx='${cx}' cy='${cy}' r='${r}' class='nd-ring-bg' stroke-width='${width}'/>`
      + `<circle cx='${cx}' cy='${cy}' r='${r}' class='nd-ring' stroke-width='${width}' transform='rotate(-90 ${cx} ${cy})' stroke-dasharray='${(part * length).toFixed(1)} ${length}' opacity='${part > 0 ? 1 : 0}' data-meter='ring' data-length='${length}'/>`;
  }

  function temperature(values, id, x, y, w, h, title, sub, air, size) {
    return group(values, id, rect(x, y, w, h, 'nd-card', 14)
      + rect(x + 14, y + 12, 34, 5, `nd-${air}`, 2.5)
      + label(x + 14, y + 40, title, 'nd-title')
      + (sub ? label(x + w - 14, y + 20, sub, 'nd-small', 'end') : '')
      + value(values, id, x + 14, y + h - (size > 30 ? 34 : 24), w - 24, size, 'start'));
  }

  function tile(values, id, x, y, w, h, title, kind) {
    const menu = kind === 'menu';
    const step = kind === 'step';
    const card = `<rect x='${x}' y='${y}' width='${w}' height='${h}' rx='12' class='nd-card${menu ? ' nd-menu' : ''}'/>`;
    const chevron = menu ? `<path class='nd-chevron' d='M${x + w - 22},${y + h - 28} l6,6 l6,-6' fill='none' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'/>` : '';
    const buttons = step
      ? `<g data-step='-1' class='nd-step'><circle cx='${x + 28}' cy='${y + h - 24}' r='12'/><text x='${x + 28}' y='${y + h - 23}' text-anchor='middle' dominant-baseline='central'>−</text></g>`
        + `<g data-step='1' class='nd-step'><circle cx='${x + w - 28}' cy='${y + h - 24}' r='12'/><text x='${x + w - 28}' y='${y + h - 23}' text-anchor='middle' dominant-baseline='central'>+</text></g>`
      : '';
    const body = card + label(x + 14, y + 23, title) + buttons
      + value(values, id, step ? x + 44 : x + 14, y + h - 22, step ? w - 88 : w - (menu ? 40 : 24), 24, step ? 'middle' : 'start')
      + chevron;
    const marked = group(values, id, body);
    return menu || step ? marked.replace('<g ', `<g data-control='${menu ? 'menu' : 'step'}' `) : marked;
  }

  function listRow(values, id, x, y, w, title, valueW) {
    return group(values, id, rect(x + w - 44, y - 11, 52, 22, 'nd-flag', 6)
      + value(values, id, x + w - valueW, y, valueW, 17, 'end') + label(x, y + 5, title));
  }

  const roomSub = (values) => esc(item(values, 'val-rum').sub || 'S2');

  const LIGHT = '--bg:#e4e9f0;--card:#ffffff;--well:#eef2f7;--ink:#0b1622;--ink2:#3d4b5c;--edge:#c3ccd8;--metal1:#f9fbfd;--metal2:#e0e6ee;--out:#0b63b6;--sup:#9a4d00;--ext:#b3321f;--exh:#57419e;--good:#0d6b4f;--alarm:#b0001c;--alarm-ink:#ffffff;--shadow:#1b2b4033';
  const DARK = '--bg:#0b1119;--card:#172230;--well:#223043;--ink:#f5f8fc;--ink2:#b8c6d8;--edge:#35475e;--metal1:#26354a;--metal2:#1a2635;--out:#6db8ff;--sup:#ffb454;--ext:#ff8f7a;--exh:#b9a5ff;--good:#4fd6a8;--alarm:#ff7b72;--alarm-ink:#0b1119;--shadow:#00000088';

  const STYLE = `.nd{${LIGHT};font-variant-numeric:tabular-nums}`
    + `:host([data-hmi="dark"]) .nd{${DARK}}`
    + '.nd .nd-bg{fill:var(--bg)}.nd .nd-card{fill:var(--card);filter:drop-shadow(0 2px 5px var(--shadow))}'
    + '.nd .nd-well{fill:var(--well)}.nd .nd-case{fill:url(#eMetal);stroke:var(--edge);stroke-width:1.5;filter:drop-shadow(0 6px 12px var(--shadow))}'
    + '.nd .nd-core-box{fill:var(--card);stroke:var(--edge);stroke-width:2;filter:drop-shadow(0 3px 6px var(--shadow))}'
    + '.nd .nd-plates{fill:none;stroke:var(--edge);stroke-width:2}.nd .nd-dashed{fill:none;stroke:var(--ink2);stroke-width:1.5;stroke-dasharray:6 5}'
    + '.nd .nd-equip{fill:var(--card);stroke:var(--ink2);stroke-width:2;stroke-linejoin:round}'
    + '.nd .nd-strong{fill:none;stroke:var(--ink);stroke-width:2}'
    + '.nd .nd-blade{fill:var(--ink)}.nd .nd-pivot{fill:var(--card);stroke:var(--ink);stroke-width:2}'
    + '.nd .nd-motor{fill:var(--ink);font-weight:700}'
    + '.nd .nd-label{font-size:14px;font-weight:500;fill:var(--ink2)}'
    + '.nd .nd-title{font-size:16px;font-weight:700;fill:var(--ink)}'
    + '.nd .nd-small{font-size:12.5px;font-weight:500;fill:var(--ink2)}'
    + '.nd .nd-value{fill:var(--ink);font-weight:700}'
    + '.nd .nd-menu{stroke:var(--good);stroke-width:1.5}'
    + '.nd .nd-chevron{stroke:var(--good)}'
    + '.nd .nd-step{cursor:pointer}.nd .nd-step circle{fill:var(--well);stroke:var(--edge)}.nd .nd-step text{fill:var(--ink);font-size:16px;font-weight:700}'
    + '.nd [data-control]{cursor:pointer}'
    + '.nd .nd-ring{fill:none;stroke:var(--good);stroke-linecap:round}.nd .nd-ring-bg{fill:var(--card);stroke:var(--well)}'
    + '.nd .nd-flow{fill:none;stroke:var(--card);stroke-width:4;stroke-linecap:round;stroke-linejoin:round}'
    + ['out', 'sup', 'ext', 'exh'].map((k) => `.nd .nd-${k}{fill:var(--${k})}`).join('') + '.nd .nd-ink2{fill:var(--ink2)}'
    + '.nd .nd-flag{fill:none}.nd [data-alarm="on"] .nd-card,.nd [data-alarm="on"] .nd-flag{fill:var(--alarm)}'
    + '.nd [data-alarm="on"] .nd-card~text,.nd [data-alarm="on"] .nd-flag~.nd-value{fill:var(--alarm-ink)}'
    + '.nd [data-alarm="on"] .nd-card~rect:not(.nd-card){fill:var(--alarm-ink)}'
    + '.nd [data-bind]{cursor:pointer}'
    + '.nd .ecl-rotor{transform-box:view-box;transform-origin:0 0}'
    + '.nd [data-state="on"] .ecl-rotor{animation:eclspin 1.8s linear infinite}'
    + '.nd [data-state="opening"] .ecl-motor,.nd [data-state="closing"] .ecl-motor{animation:eclpulse 1s ease-in-out infinite}'
    + '.nd [data-state="opening"] .ecl-motor .nd-equip,.nd [data-state="closing"] .ecl-motor .nd-equip{stroke:var(--good);stroke-width:3}'
    + '@keyframes eclspin{to{transform:rotate(360deg)}}@keyframes eclpulse{50%{opacity:.4}}'
    + '@media (prefers-reduced-motion: reduce){.nd .ecl-rotor,.nd .ecl-motor,.nd .ecl-flow{animation:none !important}}';

  function wrap(width, height, plant, body) {
    const { connection, valve: ways } = variant(plant);
    return `<svg xmlns='http://www.w3.org/2000/svg' class='nd' data-connection='${connection}' data-valve-kind='${ways}' role='img' viewBox='0 0 ${width} ${height}' preserveAspectRatio='xMidYMid meet' width='100%' height='auto' font-family='${FONT}'><style>${STYLE}</style>${body}</svg>`;
  }

  /* Plate exchanger or straight-through connection between x1 and x2. */
  function source(connection, x1, x2, supply, ret, width) {
    const mid = (x1 + x2) / 2;
    if (connection === 'direkte') {
      return `<g data-source='direkte'>`
        + rect(x1, supply + width, x2 - x1, ret - supply - width * 2, 'nd-dashed', 12)
        + ribbon(`M${x1},${supply} H${x2}`, 'url(#eSupply)', width)
        + ribbon(`M${x2},${ret} H${x1}`, 'url(#eReturn)', width) + '</g>';
    }
    const top = supply - width - 4;
    const plates = [0.3, 0.5, 0.7].map((f) => `M${x1 + (x2 - x1) * f},${top + 14} V${ret + width - 10}`).join(' ');
    const inner = width * 0.6;
    return `<g data-source='veksler'>`
      + rect(x1, top, x2 - x1, ret - supply + width * 2 + 8, 'nd-core-box', 12)
      + line(plates, 'nd-plates')
      + ribbon(`M${x1},${supply} H${mid - width * 0.6} V${ret} H${x1}`, 'url(#ePrimary)', inner)
      + ribbon(`M${x2},${ret} H${mid + width * 0.6} V${supply} H${x2}`, 'url(#eSecondary)', inner) + '</g>';
  }

  function defs(x1, x2, supply, ret) {
    return `<defs><linearGradient id='eMetal' x1='0' y1='0' x2='0' y2='1'><stop offset='0' style='stop-color:var(--metal1)'/><stop offset='1' style='stop-color:var(--metal2)'/></linearGradient>`
      + gradient('eSupply', 'ext', 'sup', x1, 0, x2, 0)
      + gradient('eReturn', 'out', 'exh', x1, 0, x2, 0)
      + gradient('ePrimary', 'ext', 'out', 0, supply, 0, ret)
      + gradient('eSecondary', 'sup', 'exh', 0, supply, 0, ret)
      + '</defs>';
  }

  function landscape(plant, values) {
    const { connection, valve: ways } = variant(plant);
    const estimate = !!(plant && plant.estimate_valve);
    const supply = 152;
    const ret = 348;
    const o = [defs(420, 520, supply, ret), rect(0, 0, 1200, 600, 'nd-bg', 16)];

    o.push(rect(16, 12, 1168, 52, 'nd-card', 14));
    o.push(label(34, 44, 'Fjernvarme – Danfoss ECL110', 'nd-title'));
    o.push(label(470, 43, 'Display', 'nd-label', 'end') + group(values, 'val-display', rect(484, 20, 300, 36, 'nd-well', 10) + value(values, 'val-display', 484, 38, 300, 22)));
    o.push(label(1166, 43, 'Tryk på en værdi for historik', 'nd-small', 'end'));

    o.push(rect(300, 76, 642, 352, 'nd-case', 26));

    o.push(ribbon(`M264,${supply} H420`, 'var(--ext)', 30) + ribbon(`M420,${ret} H264`, 'var(--out)', 30));
    o.push(ribbon(`M520,${supply} H964`, 'var(--sup)', 30) + ribbon(`M964,${ret} H520`, 'var(--exh)', 30));
    if (ways === '3vejs') o.push(ribbon(`M584,${ret} V${supply}`, 'var(--exh)', 14));
    o.push(source(connection, 420, 520, supply, ret, 30));

    o.push(chevrons([[276, supply], [291, supply]], 'right', 7));
    o.push(chevrons([[284, ret], [299, ret]], 'left', 7, 2));
    o.push(chevrons([[938, supply], [953, supply]], 'right', 7, 4));
    o.push(chevrons([[938, ret], [953, ret]], 'left', 7, 6));

    o.push(label(316, 190, 'Fjv. fremløb') + label(316, 318, 'Fjv. retur'));
    o.push(label(924, 190, 'Til boligen', 'nd-label', 'end') + label(924, 318, 'Fra boligen', 'nd-label', 'end'));
    if (connection === 'direkte') {
      o.push(label(470, 244, 'Direkte', 'nd-title', 'middle') + label(470, 264, 'tilslutning', 'nd-title', 'middle') + label(470, 286, 'uden veksler', 'nd-small', 'middle'));
    } else {
      o.push(label(470, 406, 'Pladevarmeveksler', 'nd-title', 'middle'));
    }

    const vx = ways === '2vejs' ? 370 : 584;
    o.push(group(values, 'val-motor', valve(ways, vx, supply, 22, 24)
      + label(vx + 26, 106, ways === '2vejs' ? '2-vejs ventil' : '3-vejs ventil')));
    if (ways === '3vejs') o.push(label(600, 392, 'Bypass', 'nd-label'));

    const gauge = estimate ? 'val-ventil' : 'val-ring';
    o.push(group(values, gauge, ring(values, 676, 250, 60, 11)
      + value(values, gauge, 626, estimate ? 243 : 236, 100, 28)
      + (estimate
        ? label(676, 278, 'ventilåbning', 'nd-small', 'middle')
        : label(676, 262, 'fremløb', 'nd-small', 'middle') + value(values, 'val-ring-sub', 632, 281, 88, 13))));

    o.push(group(values, 'val-pumpe', pump(822, supply, 32)
      + rect(752, 218, 140, 62, 'nd-card', 12) + label(822, 238, 'Cirkulationspumpe', 'nd-small', 'middle')
      + value(values, 'val-pumpe', 756, 261, 132, 24)));

    o.push(temperature(values, 'val-s1', 16, 84, 210, 136, 'Udetemperatur', 'S1', 'ink2', 48));
    o.push(temperature(values, 'val-rum', 16, 284, 210, 136, 'Rumtemperatur', roomSub(values), 'ink2', 48));
    o.push(temperature(values, 'val-s3', 974, 84, 210, 136, 'Fremløb', 'S3 · til boligen', 'sup', 48));
    o.push(temperature(values, 'val-s5', 974, 284, 210, 136, 'Retur', 'S4 · fra boligen', 'exh', 48));

    [[['val-driftsform', 'Driftsform', 'menu'], ['val-onsket-frem', 'Ønsket fremløb'], ['val-varmekurve', 'Varmekurve'],
      ['val-parallel', 'Parallelforskydning', 'step'], ['val-komfort-spare', 'Komfort / spare'], ['val-sommerstop', 'Sommer-stop']],
    [['val-motor', 'Motorventil M1'], ['val-afv', 'Afvigelse fremløb'], ['val-kredslob', 'Kredsløb'],
      ['val-boost', 'Boost', 'menu'], estimate ? ['val-graense', 'Returgrænse'] : ['val-ventil', 'Ventilstilling'], ['val-alarm', 'Alarmer']]]
      .forEach((items, r) => items.forEach(([id, title, kind], i) => o.push(tile(values, id, 16 + i * 196, 440 + r * 76, 188, 68, title, kind))));

    return wrap(1200, 600, plant, o.join(''));
  }

  function portrait(plant, values) {
    const { connection, valve: ways } = variant(plant);
    const estimate = !!(plant && plant.estimate_valve);
    const supply = 318;
    const ret = 374;
    const o = [defs(104, 164, supply, ret), rect(0, 0, 400, 822, 'nd-bg', 16)];

    o.push(group(values, 'val-display', rect(10, 8, 380, 40, 'nd-card', 14) + label(24, 33, 'Display') + value(values, 'val-display', 96, 28, 278, 19, 'end')));

    o.push(temperature(values, 'val-s1', 10, 56, 186, 92, 'Ude', 'S1', 'ink2', 30));
    o.push(temperature(values, 'val-s3', 204, 56, 186, 92, 'Fremløb', 'S3', 'sup', 30));
    o.push(temperature(values, 'val-rum', 10, 156, 186, 92, 'Rum', roomSub(values), 'ink2', 30));
    o.push(temperature(values, 'val-s5', 204, 156, 186, 92, 'Retur', 'S4', 'exh', 30));

    o.push(rect(10, 256, 380, 160, 'nd-card', 14));
    o.push(ribbon(`M26,${supply} H104`, 'var(--ext)', 14) + ribbon(`M104,${ret} H26`, 'var(--out)', 14));
    o.push(ribbon(`M164,${supply} H374`, 'var(--sup)', 14) + ribbon(`M374,${ret} H164`, 'var(--exh)', 14));
    if (ways === '3vejs') o.push(ribbon(`M222,${ret} V${supply}`, 'var(--exh)', 8));
    o.push(source(connection, 104, 164, supply, ret, 14));
    o.push(chevrons([[30, supply], [38, supply]], 'right', 3.5));
    o.push(chevrons([[32, ret], [40, ret]], 'left', 3.5, 2));
    o.push(chevrons([[362, supply], [370, supply]], 'right', 3.5, 4));
    o.push(chevrons([[362, ret], [370, ret]], 'left', 3.5, 6));
    o.push(label(24, 406, 'Fjernvarme', 'nd-small') + label(376, 406, 'Bolig', 'nd-small', 'end'));
    o.push(label(134, 406, connection === 'direkte' ? 'Direkte' : 'Veksler', 'nd-small', 'middle'));
    o.push(label(222, 406, ways === '2vejs' ? '2-vejs' : '3-vejs', 'nd-small', 'middle'));
    o.push(group(values, 'val-motor', valve(ways, ways === '2vejs' ? 66 : 222, supply, 13, 14)));
    o.push(group(values, 'val-pumpe', pump(306, supply, 20)) + label(306, 406, 'P1', 'nd-small', 'middle'));

    o.push(rect(10, 424, 380, 100, 'nd-card', 14));
    o.push(group(values, 'val-pumpe', rect(18, 444, 112, 60, 'nd-flag', 10) + value(values, 'val-pumpe', 24, 484, 100, 22, 'start') + label(24, 462, 'Pumpe P1')));
    const gauge = estimate ? 'val-ventil' : 'val-ring';
    o.push(group(values, gauge, ring(values, 200, 474, 40, 8)
      + value(values, gauge, 166, estimate ? 470 : 465, 68, 18)
      + (estimate
        ? label(200, 493, 'ventil', 'nd-small', 'middle')
        : value(values, 'val-ring-sub', 168, 487, 64, 11))));
    o.push(group(values, 'val-motor', rect(268, 444, 114, 60, 'nd-flag', 10) + value(values, 'val-motor', 266, 484, 110, 22, 'end') + label(376, 462, 'Motorventil', 'nd-label', 'end')));

    o.push(rect(10, 532, 380, 184, 'nd-card', 14) + label(24, 555, 'Drift', 'nd-title'));
    [['val-driftsform', 'Driftsform'], ['val-onsket-frem', 'Ønsket fremløb'], ['val-afv', 'Afvigelse fremløb'],
      estimate ? ['val-graense', 'Returgrænse'] : ['val-ventil', 'Ventilstilling'],
      ['val-kredslob', 'Kredsløb'], ['val-boost', 'Boost'], ['val-alarm', 'Alarmer']]
      .forEach(([id, title], i) => o.push(listRow(values, id, 24, 574 + i * 21, 352, title, 150).replace('<g ', id === 'val-driftsform' || id === 'val-boost' ? `<g data-control='menu' ` : '<g ')));

    o.push(rect(10, 724, 380, 90, 'nd-card', 14));
    [['val-varmekurve', 'Varmekurve'], ['val-parallel', 'Parallelforsk.'], ['val-komfort-spare', 'Komfort/spare'], ['val-sommerstop', 'Sommer-stop']]
      .forEach(([id, title], i) => {
        const x = 24 + (i % 2) * 190;
        const y = 752 + Math.floor(i / 2) * 36;
        let row = listRow(values, id, x, y, 164, title, 60);
        if (id === 'val-parallel') {
          row = row.replace('<g ', `<g data-control='step' `).replace('</g>',
            `<g data-step='-1' class='nd-step'><circle cx='${x + 78}' cy='${y}' r='8'/><text x='${x + 78}' y='${y}' text-anchor='middle' dominant-baseline='central'>−</text></g>`
            + `<g data-step='1' class='nd-step'><circle cx='${x + 156}' cy='${y}' r='8'/><text x='${x + 156}' y='${y}' text-anchor='middle' dominant-baseline='central'>+</text></g></g>`);
        }
        o.push(row);
      });

    return wrap(400, 822, plant, o.join(''));
  }

  function markup(plant, values, compact) {
    return compact ? portrait(plant, values || {}) : landscape(plant, values || {});
  }

  function mount(host, options) {
    const { connection, valve: ways } = variant(options.plant);
    host.dataset.art = [options.portrait ? 'mobil' : 'anlaeg', connection, ways].join('|');
    host.innerHTML = markup(options.plant, options.values, options.portrait);
  }

  function patch(host, values) {
    if (!host) return;
    for (const [id, data] of Object.entries(values || {})) {
      const bind = (node) => {
        if (data.bind) node.setAttribute('data-bind', data.bind);
        else node.removeAttribute('data-bind');
      };
      host.querySelectorAll(`[data-group="${id}"]`).forEach((node) => {
        bind(node);
        node.setAttribute('data-alarm', data.alarm ? 'on' : 'off');
        node.setAttribute('data-state', data.state || '');
      });
      host.querySelectorAll(`[data-live="${id}"]`).forEach((node) => {
        const text = data.text == null || data.text === '' ? DASH : String(data.text);
        bind(node);
        node.textContent = text;
        node.setAttribute('font-size', String(fontSize(text, Number(node.getAttribute('data-max')), Number(node.getAttribute('data-size')))));
      });
    }
    const ratio = Math.max(0, Math.min(1, Number(values?.ring?.ratio) || 0));
    host.querySelectorAll('[data-meter="ring"]').forEach((node) => {
      const length = Number(node.getAttribute('data-length'));
      node.setAttribute('stroke-dasharray', `${(ratio * length).toFixed(1)} ${length}`);
      node.setAttribute('opacity', ratio > 0 ? '1' : '0');
    });
  }

  root.Ecl110Art = { markup, mount, patch, DASH };
})(typeof globalThis === 'undefined' ? window : globalThis);
