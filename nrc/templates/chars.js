// NRC CHARACTER BIBLE v1 (locked 17 Dec 2026) — Ramesh (driver, ~45) and Chhotu (his khalasi, ~20).
// DO NOT change proportions or colours between videos. Same functions, same palette, every time.
// drawRamesh(g, x, y, s, o) / drawChhotu(g, x, y, s, o): (x, y) = centre of the chest bottom (bust is cut there), s = scale
// (s = 1 → head ≈ 210 px tall, bust ≈ 520 px tall). o = { t, mouth 0..1, blink 0..1, look -1..1, brow -1 worried / 0 / 1 serious,
// tilt (rad), dir 1 faces right / -1 faces left, arm: 'none'|'point'|'stop'|'thumb'|'think'|'shock'|'wheel', smile 0..1, sweat 0..1 }
(function () {
  const INK = '#1E130C';
  const RAMESH = { skin: '#B5774B', skinD: '#8E5634', hair: '#17110E', grey: '#8F8984', kurta: '#EFE3C6', kurtaD: '#CDBC98',
    gamchha: '#C8322B', gamchhaL: '#F2E6D8', mustache: '#120C09', lip: '#6E2E22' };
  const CHHOTU = { skin: '#C98B5E', skinD: '#A06A42', hair: '#231A14', tee: '#2F86D6', teeD: '#1F64A8', stripe: '#F5C43C',
    cap: '#F08A24', capD: '#C2661A', lip: '#7A3526' };
  window.NRC_PAL = { RAMESH, CHHOTU };

  function sh(g, path, fill, lw) { g.beginPath(); path(); if (fill) { g.fillStyle = fill; g.fill(); } if (lw) { g.lineWidth = lw; g.strokeStyle = INK; g.lineJoin = 'round'; g.lineCap = 'round'; g.stroke(); } }
  const ell = (g, x, y, rx, ry, r = 0) => () => g.ellipse(x, y, rx, ry, r, 0, Math.PI * 2);

  function eyes(g, P, o, ex, ey, rx, ry, gap, lw) {
    const look = (o.look || 0) * rx * 0.35, bl = Math.min(1, o.blink || 0);
    for (const s of [-1, 1]) {
      const x = ex + s * gap;
      sh(g, ell(g, x, ey, rx, ry * (1 - bl * 0.92)), '#FFFDF6', lw * 0.8);
      if (bl < 0.7) { g.save(); g.beginPath(); g.ellipse(x, ey, rx, ry * (1 - bl * 0.92), 0, 0, 7); g.clip();
        sh(g, ell(g, x + look + 3, ey + 2, rx * 0.52, ry * 0.62), '#2A1A12');
        sh(g, ell(g, x + look + rx * 0.2, ey - ry * 0.25, rx * 0.16, ry * 0.16), '#FFFFFF'); g.restore(); }
    }
  }
  function brows(g, o, ex, ey, gap, w, lw, col) {
    const b = o.brow || 0;
    for (const s of [-1, 1]) {
      const x = ex + s * gap, inner = b > 0 ? 10 * b : -12 * -b;           // serious: inner end down; worried: inner up
      g.beginPath(); g.moveTo(x - s * w * 0.1 - w * 0.5 * s * -1 * 0, ey);
      const xi = x - s * w * 0.45, xo = x + s * w * 0.5;
      g.moveTo(xo, ey - 4); g.quadraticCurveTo(x, ey - 14, xi, ey + (b > 0 ? inner : -(-inner)));
      g.lineWidth = lw; g.strokeStyle = col; g.lineCap = 'round'; g.stroke();
    }
  }
  function mouthDraw(g, o, mx, my, w, lw, lip) {
    const m = Math.max(0, Math.min(1, o.mouth || 0)), sm = o.smile || 0;
    if (m < 0.08) { g.beginPath(); g.moveTo(mx - w / 2, my - sm * 6); g.quadraticCurveTo(mx, my + 8 + sm * 14, mx + w / 2, my - sm * 6); g.lineWidth = lw; g.strokeStyle = INK; g.lineCap = 'round'; g.stroke(); return; }
    const h = 8 + m * 30;
    sh(g, () => { g.moveTo(mx - w / 2, my - sm * 4); g.quadraticCurveTo(mx, my - h * 0.25, mx + w / 2, my - sm * 4); g.quadraticCurveTo(mx, my + h, mx - w / 2, my - sm * 4); }, lip, lw);
    g.save(); g.beginPath(); g.moveTo(mx - w / 2, my); g.quadraticCurveTo(mx, my + h, mx + w / 2, my); g.clip();
    sh(g, ell(g, mx, my + h * 0.75, w * 0.28, h * 0.32), '#E0796A'); g.restore();
    g.fillStyle = '#FFFDF6'; g.fillRect(mx - w * 0.3, my - h * 0.18, w * 0.6, Math.min(8, h * 0.25));
  }
  function hand(g, x, y, r, skin, pose, lw) {
    sh(g, ell(g, x, y, r, r * 0.9), skin, lw);
    if (pose === 'thumb') sh(g, () => g.roundRect(x - r * 0.25, y - r * 1.9, r * 0.5, r * 1.2, r * 0.25), skin, lw);
    if (pose === 'point') sh(g, () => g.roundRect(x - r * 0.2, y - r * 2.1, r * 0.42, r * 1.3, r * 0.2), skin, lw);
    if (pose === 'stop') for (let i = 0; i < 4; i++) sh(g, () => g.roundRect(x - r * 0.85 + i * r * 0.45, y - r * 1.75, r * 0.38, r * 1.0, r * 0.19), skin, lw);
  }
  function arm(g, sx, sy, s, o, P, sleeve, sleeveD, dirX) {
    const a = o.arm || 'none', t = o.t || 0, lw = 5 * s; if (a === 'none') return;
    let hx, hy, pose = 'fist';
    const wob = Math.sin(t * 2.2) * 6 * s;
    if (a === 'point') { hx = sx + dirX * 240 * s; hy = sy - 180 * s + wob; pose = 'point'; }
    if (a === 'stop') { hx = sx + dirX * 190 * s; hy = sy - 210 * s + wob; pose = 'stop'; }
    if (a === 'thumb') { hx = sx + dirX * 150 * s; hy = sy - 140 * s + wob; pose = 'thumb'; }
    if (a === 'think') { hx = sx - dirX * 90 * s; hy = sy - 150 * s; pose = 'point'; }
    if (a === 'shock') { hx = sx + dirX * 120 * s; hy = sy - 320 * s + wob * 2; pose = 'stop'; }
    if (a === 'wheel') { hx = sx + dirX * 170 * s; hy = sy + 10 * s + Math.sin(t * 1.3) * 10 * s; pose = 'fist'; }
    const ex = (sx + hx) / 2 + dirX * 70 * s, ey = (sy + hy) / 2 + 70 * s;
    g.lineCap = 'round';
    g.beginPath(); g.moveTo(sx, sy); g.quadraticCurveTo(ex, ey, hx, hy); g.lineWidth = 56 * s; g.strokeStyle = INK; g.stroke();
    g.lineWidth = 46 * s; g.strokeStyle = sleeve; g.stroke();
    // forearm skin (last 40 %)
    g.beginPath(); const k = 0.55; const px = (1 - k) * (1 - k) * sx + 2 * (1 - k) * k * ex + k * k * hx, py = (1 - k) * (1 - k) * sy + 2 * (1 - k) * k * ey + k * k * hy;
    g.moveTo(px, py); g.quadraticCurveTo((ex + hx) / 2, (ey + hy) / 2, hx, hy); g.lineWidth = 42 * s; g.strokeStyle = INK; g.stroke(); g.lineWidth = 32 * s; g.strokeStyle = P.skin; g.stroke();
    hand(g, hx, hy, 30 * s, P.skin, pose, lw);
  }
  function breathe(o) { return Math.sin((o.t || 0) * 2.1) * 4; }

  window.drawRamesh = function (g, x, y, s, o = {}) {
    const P = RAMESH, lw = 5 * s, d = o.dir || 1;
    g.save(); g.translate(x, y + breathe(o) * s); g.scale(d * s, s);
    // torso / kurta
    sh(g, () => { g.moveTo(-250, 0); g.bezierCurveTo(-250, -200, -200, -270, -95, -285); g.lineTo(95, -285); g.bezierCurveTo(200, -270, 250, -200, 250, 0); g.closePath(); }, P.kurta, 5);
    sh(g, () => { g.moveTo(120, -280); g.bezierCurveTo(210, -250, 240, -160, 245, 0); g.lineTo(200, 0); g.bezierCurveTo(195, -150, 170, -230, 110, -270); }, P.kurtaD);
    // placket + buttons
    sh(g, () => { g.moveTo(-40, -285); g.lineTo(0, -195); g.lineTo(40, -285); }, '#E4D5B3', 5);
    sh(g, () => g.rect(-8, -195, 16, 120), null, 0); g.fillStyle = P.kurtaD; g.fillRect(-6, -190, 12, 110);
    for (const by of [-170, -130, -90]) sh(g, ell(g, 0, by, 7, 7), '#B9A27A', 3);
    // gamchha over the left shoulder (viewer's left), red/white check
    g.save(); g.beginPath(); g.moveTo(-200, -258); g.bezierCurveTo(-120, -300, -60, -292, -30, -270); g.lineTo(-70, 0); g.lineTo(-170, 0); g.bezierCurveTo(-180, -120, -200, -200, -200, -258); g.closePath();
    g.fillStyle = P.gamchha; g.fill(); g.clip();
    g.fillStyle = P.gamchhaL; for (let i = -300; i < 20; i += 44) g.fillRect(-220, i, 240, 10); for (let i = -220; i < 0; i += 44) g.fillRect(i, -320, 10, 340);
    g.restore(); sh(g, () => { g.moveTo(-200, -258); g.bezierCurveTo(-120, -300, -60, -292, -30, -270); g.lineTo(-70, 0); g.lineTo(-170, 0); g.bezierCurveTo(-180, -120, -200, -200, -200, -258); }, null, 5);
    // neck
    sh(g, () => g.roundRect(-46, -330, 92, 70, 20), P.skinD, 5);
    g.restore();
    // head (separate transform for tilt)
    g.save(); g.translate(x, y + breathe(o) * s - 330 * s); g.rotate(o.tilt || 0); g.scale(d * s, s);
    const hy = -105;
    // ears
    for (const sx of [-1, 1]) sh(g, ell(g, sx * 92, hy + 10, 18, 26), P.skin, 5);
    // face: rounded square
    sh(g, () => g.roundRect(-92, hy - 105, 184, 212, [70, 70, 80, 80]), P.skin, 5);
    // stubble / jaw shade
    g.fillStyle = 'rgba(60,30,15,0.18)'; g.beginPath(); g.roundRect(-84, hy + 30, 168, 74, [10, 10, 70, 70]); g.fill();
    // hair: short, side parting, grey temples
    sh(g, () => { g.moveTo(-96, hy - 10); g.bezierCurveTo(-110, hy - 120, -30, hy - 140, 40, hy - 125); g.bezierCurveTo(100, hy - 115, 110, hy - 60, 96, hy - 10); g.bezierCurveTo(80, hy - 60, 40, hy - 70, -20, hy - 72); g.bezierCurveTo(-60, hy - 70, -80, hy - 50, -96, hy - 10); }, P.hair, 5);
    for (const sx of [-1, 1]) sh(g, () => g.roundRect(sx * 92 - (sx > 0 ? 10 : 0), hy - 40, 10, 40, 4), P.grey);
    // brows, eyes
    brows(g, o, 0, hy - 30, 40, 52, 11, P.hair);
    eyes(g, P, o, 0, hy - 4, 19, 21, 40, 5);
    // nose
    sh(g, () => { g.moveTo(4, hy + 4); g.quadraticCurveTo(22, hy + 40, 2, hy + 46); }, null, 5);
    // mustache (thick, signature)
    sh(g, () => { g.moveTo(-58, hy + 68); g.bezierCurveTo(-40, hy + 44, -10, hy + 50, 0, hy + 56); g.bezierCurveTo(10, hy + 50, 40, hy + 44, 58, hy + 68); g.bezierCurveTo(40, hy + 64, 20, hy + 66, 0, hy + 66); g.bezierCurveTo(-20, hy + 66, -40, hy + 64, -58, hy + 68); }, P.mustache, 4);
    mouthDraw(g, o, 0, hy + 80, 54, 5, P.lip);
    if (o.sweat) { g.globalAlpha = o.sweat; sh(g, () => { g.moveTo(80, hy - 40); g.quadraticCurveTo(92, hy - 18, 80, hy - 10); g.quadraticCurveTo(68, hy - 18, 80, hy - 40); }, '#9FD8FF', 3); g.globalAlpha = 1; }
    g.restore();
    // arm in front (right arm, toward facing direction)
    g.save(); g.translate(x, y + breathe(o) * s); g.scale(s, s); g.translate(-x / s * 0, 0);
    g.restore();
    g.save(); arm(g, x + d * 170 * s, y - 230 * s + breathe(o) * s, s, o, P, P.kurta, P.kurtaD, d); g.restore();
  };

  window.drawChhotu = function (g, x, y, s, o = {}) {
    const P = CHHOTU, d = o.dir || 1;
    g.save(); g.translate(x, y + breathe(o) * s); g.scale(d * s, s);
    // slim torso, blue tee with yellow chest stripe
    sh(g, () => { g.moveTo(-200, 0); g.bezierCurveTo(-200, -180, -170, -245, -80, -262); g.lineTo(80, -262); g.bezierCurveTo(170, -245, 200, -180, 200, 0); g.closePath(); }, P.tee, 5);
    sh(g, () => { g.moveTo(100, -258); g.bezierCurveTo(170, -235, 196, -160, 198, 0); g.lineTo(160, 0); g.bezierCurveTo(158, -140, 140, -215, 92, -250); }, P.teeD);
    g.save(); g.beginPath(); g.moveTo(-200, 0); g.bezierCurveTo(-200, -180, -170, -245, -80, -262); g.lineTo(80, -262); g.bezierCurveTo(170, -245, 200, -180, 200, 0); g.closePath(); g.clip();
    g.fillStyle = P.stripe; g.fillRect(-220, -165, 440, 34); g.restore();
    sh(g, () => { g.moveTo(-200, 0); g.bezierCurveTo(-200, -180, -170, -245, -80, -262); g.lineTo(80, -262); g.bezierCurveTo(170, -245, 200, -180, 200, 0); }, null, 5);
    // round collar
    sh(g, () => { g.moveTo(-58, -262); g.quadraticCurveTo(0, -215, 58, -262); }, null, 6);
    sh(g, () => g.roundRect(-38, -305, 76, 60, 18), P.skinD, 5);
    g.restore();
    g.save(); g.translate(x, y + breathe(o) * s - 300 * s); g.rotate(o.tilt || 0); g.scale(d * s, s);
    const hy = -100;
    for (const sx of [-1, 1]) sh(g, ell(g, sx * 80, hy + 12, 16, 24), P.skin, 5);
    // oval face
    sh(g, ell(g, 0, hy + 2, 82, 104), P.skin, 5);
    // puffy hair poking under the cap + front tuft
    sh(g, () => { g.moveTo(-86, hy - 20); g.bezierCurveTo(-110, hy - 60, -96, hy - 96, -70, hy - 96); g.lineTo(70, hy - 96); g.bezierCurveTo(98, hy - 96, 110, hy - 60, 86, hy - 20); g.bezierCurveTo(70, hy - 50, -70, hy - 50, -86, hy - 20); }, P.hair, 5);
    // cap worn BACKWARDS: dome + strap window at front, peak sticking out behind (left when facing right)
    sh(g, () => { g.moveTo(-84, hy - 56); g.bezierCurveTo(-84, hy - 150, 84, hy - 150, 84, hy - 56); g.closePath(); }, P.cap, 5);
    sh(g, () => { g.moveTo(-84, hy - 66); g.bezierCurveTo(-130, hy - 70, -150, hy - 56, -150, hy - 46); g.lineTo(-84, hy - 52); }, P.capD, 5);
    sh(g, () => g.roundRect(-26, hy - 82, 52, 26, 10), P.hair, 4);
    sh(g, () => { g.moveTo(20, hy - 62); g.quadraticCurveTo(40, hy - 40, 16, hy - 30); }, P.hair, 4); // tuft
    brows(g, o, 0, hy - 22, 36, 40, 8, P.hair);
    eyes(g, P, o, 0, hy + 6, 23, 26, 36, 5);       // bigger eyes than Ramesh
    sh(g, () => { g.moveTo(2, hy + 18); g.quadraticCurveTo(16, hy + 44, 0, hy + 48); }, null, 4);
    mouthDraw(g, o, 0, hy + 68, 48, 5, P.lip);
    // freckle-like cheek blush
    g.fillStyle = 'rgba(220,90,70,0.25)'; for (const sx of [-1, 1]) { g.beginPath(); g.ellipse(sx * 52, hy + 44, 16, 9, 0, 0, 7); g.fill(); }
    if (o.sweat) { g.globalAlpha = o.sweat; sh(g, () => { g.moveTo(70, hy - 30); g.quadraticCurveTo(82, hy - 8, 70, hy); g.quadraticCurveTo(58, hy - 8, 70, hy - 30); }, '#9FD8FF', 3); g.globalAlpha = 1; }
    g.restore();
    g.save(); arm(g, x + d * 140 * s, y - 215 * s + breathe(o) * s, s * 0.92, o, P, P.tee, P.teeD, d); g.restore();
  };
})();

// NARAYAN — Ramesh's truck (locked design): side view facing right, yellow decorated cab, maroon body, "NARAYAN" on the side.
// drawTruck(g, x, y, s, o): (x, y) = ground under the rear end; length ≈ 900*s px. o = { roll (wheel angle), light 0..1, brakeGlow 0..1, tilt }
(function () {
  const INK = '#1E130C';
  window.NRC_TRUCK = { cab: '#F5B82E', cabD: '#D18F16', body: '#9E2B25', bodyD: '#7A1E1A', trim: '#2E7D4F', chrome: '#C9CED6' };
  window.drawTruck = function (g, x, y, s, o = {}) {
    const C = window.NRC_TRUCK;
    g.save(); g.translate(x, y); g.rotate(o.tilt || 0); g.scale(s, s); g.lineJoin = 'round'; g.lineCap = 'round';
    const S = (f, fill, lw = 6) => { g.beginPath(); f(); if (fill) { g.fillStyle = fill; g.fill(); } if (lw) { g.lineWidth = lw; g.strokeStyle = INK; g.stroke(); } };
    // chassis
    S(() => g.rect(0, -110, 880, 34), '#2B2B30');
    // body
    S(() => g.roundRect(0, -370, 640, 262, 10), C.body);
    g.fillStyle = C.bodyD; g.fillRect(4, -150, 632, 38);
    g.fillStyle = C.trim; g.fillRect(4, -360, 632, 22);
    for (let i = 0; i < 12; i++) { g.fillStyle = i % 2 ? '#F5B82E' : '#FFFFFF'; g.beginPath(); g.arc(30 + i * 53, -349, 8, 0, 7); g.fill(); }
    g.font = '800 92px "Baloo 2"'; g.fillStyle = '#FFE7A8'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('NARAYAN', 320, -258);
    g.font = '700 30px "Baloo 2"'; g.fillStyle = '#FFFFFF'; g.fillText('ROAD CARRIERS', 320, -196);
    // cab
    S(() => { g.moveTo(660, -110); g.lineTo(660, -380); g.quadraticCurveTo(662, -410, 700, -410); g.lineTo(800, -410); g.quadraticCurveTo(850, -405, 868, -330); g.lineTo(888, -230); g.lineTo(888, -110); g.closePath(); }, C.cab);
    S(() => { g.moveTo(690, -380); g.lineTo(800, -380); g.quadraticCurveTo(835, -372, 848, -300); g.lineTo(690, -300); g.closePath(); }, '#8FD3F0', 5);
    g.fillStyle = 'rgba(255,255,255,.5)'; g.beginPath(); g.moveTo(710, -372); g.lineTo(740, -372); g.lineTo(712, -310); g.lineTo(700, -310); g.fill();
    g.fillStyle = C.cabD; g.fillRect(664, -200, 222, 20);
    for (let i = 0; i < 6; i++) { g.fillStyle = ['#E2463A', '#2E7D4F', '#3B82F6'][i % 3]; g.beginPath(); g.moveTo(668 + i * 36, -180); g.lineTo(686 + i * 36, -180); g.lineTo(677 + i * 36, -160); g.fill(); }
    // bumper + headlight
    S(() => g.roundRect(870, -150, 30, 50, 6), C.chrome, 5);
    S(() => g.arc(884, -250, 14, 0, 7), o.light ? '#FFF3B0' : '#FFFFFF', 5);
    if (o.light) { g.save(); g.globalCompositeOperation = 'lighter'; const gr = g.createRadialGradient(884, -250, 0, 884, -250, 260); gr.addColorStop(0, `rgba(255,240,170,${.6 * o.light})`); gr.addColorStop(1, 'rgba(255,240,170,0)'); g.fillStyle = gr; g.fillRect(884, -510, 520, 520); g.restore(); }
    // wheels: 3 rear axles + front
    for (const wx of [110, 220, 520, 780]) {
      S(() => g.arc(wx, -62, 58, 0, 7), '#1C1C20', 6);
      S(() => g.arc(wx, -62, 26, 0, 7), C.chrome, 4);
      g.save(); g.translate(wx, -62); g.rotate(o.roll || 0); g.strokeStyle = INK; g.lineWidth = 5; for (let i = 0; i < 5; i++) { g.rotate(Math.PI * 2 / 5); g.beginPath(); g.moveTo(0, 6); g.lineTo(0, 24); g.stroke(); } g.restore();
      if (o.brakeGlow) { g.save(); g.globalCompositeOperation = 'lighter'; const gr = g.createRadialGradient(wx, -62, 0, wx, -62, 110); gr.addColorStop(0, `rgba(255,120,40,${.9 * o.brakeGlow})`); gr.addColorStop(1, 'rgba(255,60,20,0)'); g.fillStyle = gr; g.fillRect(wx - 110, -172, 220, 220); g.restore(); }
    }
    g.restore();
  };
})();
