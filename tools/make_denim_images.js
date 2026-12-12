// Draws the shop images for the five styles: a flat lay of each pair and a close up of its fabric.
// They are illustrations made in code, not photographs, so there is no licence or brand question.
// Real product photos, when added to app/static/img as <id>.jpg, take the main place on the page.
//
// Run from the repository root (needs Node and Playwright):
//   node tools/make_denim_images.js
// Output: app/static/img/<id>-flat.jpg and app/static/img/<id>-fabric.jpg

const { chromium } = require('playwright');
const path = require('path');

// One wash per style. base is the main denim colour, light the worn highlight, thread the topstitch.
const STYLES = {
  '501':   { base: '#1f2f52', light: '#3a5480', thread: '#c98a2b', shape: 'straight', backdrop: '#e9e6df' },
  '90s':   { base: '#6f8db5', light: '#a9bfdc', thread: '#d8a25a', shape: 'loose',    backdrop: '#ece8e1' },
  'curve': { base: '#3d5a8a', light: '#6f8fbf', thread: '#c98a2b', shape: 'curve',    backdrop: '#e6e4e0' },
  'ribcage': { base: '#2a2d33', light: '#4a4f58', thread: '#9a9a96', shape: 'ankle', backdrop: '#e9e7e3' },
  '724':   { base: '#2b4673', light: '#4f6f9e', thread: '#c98a2b', shape: 'slim',     backdrop: '#e4e6e8' },
};

// Leg outlines for a flat lay, drawn on a 1000 by 1250 canvas. Each shape changes width, rise and length.
const SHAPES = {
  straight: { waist: [330, 670], hip: [300, 700], knee: 210, hem: 205, crotch: 560, length: 1130 },
  loose:    { waist: [325, 675], hip: [285, 715], knee: 245, hem: 250, crotch: 590, length: 1140 },
  curve:    { waist: [335, 665], hip: [275, 725], knee: 220, hem: 210, crotch: 575, length: 1130 },
  ankle:    { waist: [345, 655], hip: [300, 700], knee: 200, hem: 180, crotch: 600, length: 1020 },
  slim:     { waist: [335, 665], hip: [305, 695], knee: 185, hem: 170, crotch: 560, length: 1130 },
};

function twill(id, s) {
  // A diagonal twill weave: fine light lines over the base colour, plus noise for the slub of real denim.
  return `
  <pattern id="${id}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(-62)">
    <rect width="6" height="6" fill="${s.base}"/>
    <rect width="2.2" height="6" fill="${s.light}" opacity=".55"/>
  </pattern>
  <filter id="${id}-grain" x="0" y="0" width="100%" height="100%">
    <feTurbulence type="fractalNoise" baseFrequency=".9 .08" numOctaves="3" seed="7" result="n"/>
    <feColorMatrix type="saturate" values="0" in="n" result="g"/>
    <feComponentTransfer in="g" result="g2"><feFuncA type="linear" slope=".35"/></feComponentTransfer>
    <feBlend in="SourceGraphic" in2="g2" mode="overlay"/>
  </filter>
  <radialGradient id="${id}-fade" cx="50%" cy="40%" r="70%">
    <stop offset="0" stop-color="#fff" stop-opacity=".22"/>
    <stop offset="1" stop-color="#000" stop-opacity=".25"/>
  </radialGradient>`;
}

function flatLay(id, s) {
  const k = SHAPES[s.shape];
  const [wl, wr] = k.waist, [hl, hr] = k.hip;
  const mid = 500, top = 120, band = 70;
  // Each leg's hem is k.hem wide, measured out from the inside seam.
  const leftHemOut = mid - 30 - k.hem, rightHemOut = mid + 30 + k.hem;
  // The knee control point sets how the outside seam runs from hip to hem.
  const leftKneeOut = mid - 30 - k.knee - 20, rightKneeOut = mid + 30 + k.knee + 20;
  const outline = `M${wl} ${top} L${wr} ${top} L${hr} ${top + 260}
    C${hr} ${top + 420}, ${rightKneeOut} ${top + 640}, ${rightHemOut} ${k.length}
    L${mid + 30} ${k.length + 8} L${mid + 8} ${k.crotch}
    L${mid - 8} ${k.crotch} L${mid - 30} ${k.length + 8} L${leftHemOut} ${k.length}
    C${leftKneeOut} ${top + 640}, ${hl} ${top + 420}, ${hl} ${top + 260} Z`;
  const stitch = `stroke="${s.thread}" stroke-width="3" stroke-dasharray="9 7" fill="none" stroke-linecap="round"`;
  return `
  <svg xmlns="http://www.w3.org/2000/svg" width="1000" height="1250" viewBox="0 0 1000 1250">
    <defs>${twill('t', s)}
      <filter id="shadow" x="-10%" y="-10%" width="120%" height="120%"><feDropShadow dx="0" dy="18" stdDeviation="22" flood-opacity=".22"/></filter>
      <clipPath id="body"><path d="${outline}"/></clipPath>
      <radialGradient id="wear"><stop offset="0" stop-color="#fff" stop-opacity=".16"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
    </defs>
    <rect width="1000" height="1250" fill="${s.backdrop}"/>
    <g filter="url(#shadow)"><path d="${outline}" fill="${s.base}"/></g>
    <g clip-path="url(#body)">
      <rect width="1000" height="1250" fill="url(#t)" filter="url(#t-grain)"/>
      <rect width="1000" height="1250" fill="url(#t-fade)"/>
      <!-- fading down the front of each thigh, as on worn denim -->
      <rect x="${mid - 220}" y="${top + 200}" width="150" height="460" fill="url(#wear)"/>
      <rect x="${mid + 70}" y="${top + 200}" width="150" height="460" fill="url(#wear)"/>
      <rect x="0" y="${top}" width="1000" height="${band}" fill="#000" opacity=".12"/>
    </g>
    <path d="${outline}" fill="none" stroke="#000" stroke-opacity=".25" stroke-width="2"/>
    <!-- waistband, fly and pocket stitching in topstitch thread -->
    <path d="M${wl + 6} ${top + band} L${wr - 6} ${top + band}" ${stitch}/>
    <path d="M${wl + 6} ${top + 14} L${wr - 6} ${top + 14}" ${stitch}/>
    <path d="M${mid + 6} ${top + band} L${mid + 6} ${top + 300} Q${mid + 6} ${top + 340} ${mid - 30} ${top + 345}" ${stitch}/>
    <path d="M${wl + 30} ${top + band + 6} Q${wl + 70} ${top + 200} ${wl + 170} ${top + band + 10}" ${stitch}/>
    <path d="M${wr - 30} ${top + band + 6} Q${wr - 70} ${top + 200} ${wr - 170} ${top + band + 10}" ${stitch}/>
    <!-- belt loops and rivets -->
    ${[wl + 40, mid - 120, mid + 120, wr - 40].map(x => `<rect x="${x - 9}" y="${top - 6}" width="18" height="${band + 14}" rx="3" fill="${s.base}" stroke="${s.thread}" stroke-width="2" stroke-dasharray="6 5"/>`).join('')}
    ${[[wl + 30, top + band + 8], [wr - 30, top + band + 8]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="8" fill="#b88a45" stroke="#6b4c1e" stroke-width="2"/>`).join('')}
    <circle cx="${mid}" cy="${top + band / 2}" r="15" fill="#b9b6ae" stroke="#6d6a63" stroke-width="3"/>
    <!-- hem stitching -->
    <path d="M${leftHemOut + 6} ${k.length - 26} L${mid - 36} ${k.length - 18}" ${stitch}/>
    <path d="M${mid + 36} ${k.length - 18} L${rightHemOut - 6} ${k.length - 26}" ${stitch}/>
  </svg>`;
}

function fabric(id, s) {
  // A close crop of the back pocket: twill, an arc of topstitching and a rivet.
  const stitch = `stroke="${s.thread}" stroke-width="7" stroke-dasharray="20 14" fill="none" stroke-linecap="round"`;
  return `
  <svg xmlns="http://www.w3.org/2000/svg" width="1000" height="1250" viewBox="0 0 1000 1250">
    <defs>
      <pattern id="t" width="16" height="16" patternUnits="userSpaceOnUse" patternTransform="rotate(-62)">
        <rect width="16" height="16" fill="${s.base}"/><rect width="6" height="16" fill="${s.light}" opacity=".5"/>
      </pattern>
      <filter id="g"><feTurbulence type="fractalNoise" baseFrequency=".5 .03" numOctaves="4" seed="3"/><feColorMatrix type="saturate" values="0"/><feComponentTransfer><feFuncA type="linear" slope=".45"/></feComponentTransfer><feBlend in="SourceGraphic" mode="overlay"/></filter>
      <radialGradient id="v" cx="45%" cy="40%" r="75%"><stop offset="0" stop-color="#fff" stop-opacity=".18"/><stop offset="1" stop-color="#000" stop-opacity=".45"/></radialGradient>
      <filter id="lift" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="10" stdDeviation="10" flood-opacity=".35"/></filter>
      <clipPath id="pocket"><path d="M220 330 L800 300 L760 900 L510 1010 L270 900 Z"/></clipPath>
    </defs>
    <rect width="1000" height="1250" fill="url(#t)" filter="url(#g)"/>
    <path d="M220 330 L800 300 L760 900 L510 1010 L270 900 Z" fill="${s.base}" filter="url(#lift)"/>
    <g clip-path="url(#pocket)"><rect width="1000" height="1250" fill="url(#t)" filter="url(#g)"/></g>
    <path d="M240 355 L780 325 L742 885 L510 985 L288 885 Z" ${stitch}/>
    <path d="M268 380 L754 352 L718 866 L510 958 L314 866 Z" ${stitch}/>
    <path d="M330 560 Q510 470 690 545" ${stitch}/>
    <path d="M330 610 Q510 520 690 595" ${stitch}/>
    <circle cx="245" cy="345" r="26" fill="#b88a45" stroke="#6b4c1e" stroke-width="6"/>
    <circle cx="785" cy="315" r="26" fill="#b88a45" stroke="#6b4c1e" stroke-width="6"/>
    <rect width="1000" height="1250" fill="url(#v)"/>
  </svg>`;
}

(async () => {
  const out = path.join(__dirname, '..', 'app', 'static', 'img');
  require('fs').mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1000, height: 1250 } });
  for (const [id, s] of Object.entries(STYLES)) {
    for (const [kind, draw] of [['flat', flatLay], ['fabric', fabric]]) {
      await page.setContent(`<body style="margin:0">${draw(id, s)}</body>`);
      await page.screenshot({ path: path.join(out, `${id}-${kind}.jpg`), type: 'jpeg', quality: 82 });
    }
  }
  await browser.close();
  console.log('Images written to', out);
})();
