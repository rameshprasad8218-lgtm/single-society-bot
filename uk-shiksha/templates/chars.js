// Uttarakhand Shiksha Update mascots: "Bittu" (boy) and "Pari" (girl). Premium flat-vector with cel shading.
// mascot({who:'boy'|'girl', pose:'cheer'|'present'|'shock', mouth:'smile'|'open'|'o'}) -> SVG string, viewBox 0 0 400 560
(function(){
const SK='#f3c19a', SKD='#d9946a', SKL='#ffdcbf', HAIR='#2a1a12', HAIRL='#5a3a28';
const SHIRT='#ffffff', SHIRTD='#d8dee9', VEST='#1f3b7a', VESTD='#152a58', TIE='#e01e37', STRAP='#ff8c1a', STRAPD='#c96a0a';
const defs = id => `<defs>
<linearGradient id="sk${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${SKL}"/><stop offset=".45" stop-color="${SK}"/><stop offset="1" stop-color="${SKD}"/></linearGradient>
<linearGradient id="vs${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2c4f9c"/><stop offset="1" stop-color="${VESTD}"/></linearGradient>
<radialGradient id="ir${id}" cx="40%" cy="35%" r="70%"><stop offset="0" stop-color="#8a5a32"/><stop offset=".7" stop-color="#4a2c16"/><stop offset="1" stop-color="#22130a"/></radialGradient>
<linearGradient id="hr${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${HAIRL}"/><stop offset="1" stop-color="${HAIR}"/></linearGradient>
<filter id="sh${id}" x="-20%" y="-10%" width="140%" height="130%"><feDropShadow dx="0" dy="10" stdDeviation="0" flood-color="#000" flood-opacity=".18"/></filter>
</defs>`;
// open hand: palm + 4 fingers + thumb, all together (no single raised finger). (x,y)=wrist, ang=direction in deg, s=scale, side=1 right/-1 left
const hand = (x,y,ang,s,side,id) => `<g transform="translate(${x} ${y}) rotate(${ang}) scale(${s*side} ${s})">
 <path d="M-14 0 Q-18 -26 -12 -38 L12 -38 Q18 -26 14 0Z" fill="url(#sk${id})" stroke="${SKD}" stroke-width="2"/>
 ${[[-11,-36,-8],[-4,-40,-2],[4,-40,3],[11,-36,9]].map(([fx,fy,a])=>`<rect x="${fx-4}" y="${fy-22}" width="8.5" height="26" rx="4.2" fill="${SK}" stroke="${SKD}" stroke-width="2" transform="rotate(${a} ${fx} ${fy})"/>`).join('')}
 <path d="M12 -14 Q26 -20 30 -34 Q32 -40 26 -40 Q20 -32 12 -28Z" fill="${SK}" stroke="${SKD}" stroke-width="2"/>
 <path d="M-8 -12 Q0 -8 8 -12" stroke="${SKD}" stroke-width="2" fill="none" opacity=".6"/>
</g>`;
// arm from shoulder (sx,sy) to wrist (wx,wy) via elbow bend
const arm = (sx,sy,ex,ey,wx,wy,id) => `<path d="M${sx} ${sy} Q${ex} ${ey} ${wx} ${wy}" stroke="${SHIRT}" stroke-width="34" stroke-linecap="round" fill="none"/>
 <path d="M${sx} ${sy} Q${ex} ${ey} ${wx} ${wy}" stroke="${SHIRTD}" stroke-width="34" stroke-linecap="round" fill="none" stroke-dasharray="0 1000" />
 <path d="M${(ex+wx)/2} ${(ey+wy)/2} L${wx} ${wy}" stroke="url(#sk${id})" stroke-width="24" stroke-linecap="round"/>
 <circle cx="${(ex+wx)/2}" cy="${(ey+wy)/2}" r="18" fill="${SHIRT}" stroke="${SHIRTD}" stroke-width="3"/>`;
// pahadi topi with patterned band
const topi = id => `<g>
 <path d="M112 128 Q116 70 200 62 Q284 70 288 128 Q200 112 112 128Z" fill="#1b1b2e"/>
 <path d="M118 112 Q200 92 282 112" stroke="#34345a" stroke-width="5" fill="none"/>
 <path d="M110 124 Q200 106 290 124 L292 146 Q200 128 108 146Z" fill="#c1121f"/>
 ${Array.from({length:12},(_,i)=>{const x=116+i*15;return `<path d="M${x} ${142-Math.abs(i-5.5)*0.9} l7 -12 l7 12Z" fill="${['#ffd23f','#2ec4b6','#ffffff'][i%3]}"/>`}).join('')}
 <path d="M150 74 Q200 60 250 74" stroke="#fff" stroke-width="4" opacity=".18" fill="none"/>
</g>`;
const face = (o,id) => {
 const m = o.mouth||'smile';
 const mouth = m==='smile' ? `<path d="M166 232 Q200 238 234 232 Q228 272 200 274 Q172 272 166 232Z" fill="#8c1c13"/><path d="M170 234 Q200 240 230 234 L227 245 Q200 250 173 245Z" fill="#fff"/><path d="M184 262 Q200 254 216 262 Q208 272 200 272 Q192 272 184 262Z" fill="#ff6b6b"/>`
  : m==='open' ? `<ellipse cx="200" cy="248" rx="24" ry="20" fill="#8c1c13"/><path d="M182 236 Q200 230 218 236 L216 242 Q200 238 184 242Z" fill="#fff"/><ellipse cx="200" cy="258" rx="14" ry="7" fill="#ff6b6b"/>`
  : `<ellipse cx="200" cy="250" rx="13" ry="16" fill="#8c1c13"/>`;
 const brow = o.pose==='shock' ? -10 : 0;
 return `
 <!-- ears -->
 <ellipse cx="118" cy="196" rx="16" ry="22" fill="url(#sk${id})" stroke="${SKD}" stroke-width="2.5"/><ellipse cx="282" cy="196" rx="16" ry="22" fill="url(#sk${id})" stroke="${SKD}" stroke-width="2.5"/>
 <path d="M114 190 Q120 196 116 204 M286 190 Q280 196 284 204" stroke="${SKD}" stroke-width="3" fill="none"/>
 <!-- head -->
 <path d="M124 160 Q122 250 168 278 Q200 296 232 278 Q278 250 276 160 Q276 110 200 106 Q124 110 124 160Z" fill="url(#sk${id})" stroke="${SKD}" stroke-width="2.5"/>
 <path d="M250 150 Q272 190 252 250 Q266 200 250 150Z" fill="${SKD}" opacity=".35"/>
 <!-- hair -->
 <path d="M122 168 Q118 112 162 100 Q200 88 240 100 Q282 112 278 168 Q268 138 246 132 Q236 150 214 140 Q204 156 182 142 Q166 154 150 140 Q132 146 122 168Z" fill="url(#hr${id})"/>
 <path d="M168 112 Q196 102 226 110" stroke="#8a6248" stroke-width="5" fill="none" stroke-linecap="round" opacity=".7"/>
 <!-- brows -->
 <path d="M152 ${172+brow} Q168 ${162+brow} 184 ${170+brow}" stroke="${HAIR}" stroke-width="7" stroke-linecap="round" fill="none"/>
 <path d="M216 ${170+brow} Q232 ${162+brow} 248 ${172+brow}" stroke="${HAIR}" stroke-width="7" stroke-linecap="round" fill="none"/>
 <!-- eyes -->
 ${[168,232].map(cx=>`<ellipse cx="${cx}" cy="200" rx="17" ry="${o.pose==='shock'?22:19}" fill="#fff" stroke="#3b2a20" stroke-width="2.5"/>
  <circle cx="${cx+1}" cy="203" r="12" fill="url(#ir${id})"/><circle cx="${cx+1}" cy="204" r="6" fill="#120a05"/>
  <circle cx="${cx-4}" cy="198" r="4.5" fill="#fff"/><circle cx="${cx+6}" cy="209" r="2" fill="#fff"/>
  <path d="M${cx-18} 193 Q${cx} ${o.pose==='shock'?172:178} ${cx+18} 193" stroke="#1a110b" stroke-width="5" fill="none" stroke-linecap="round"/>`).join('')}
 <!-- nose -->
 <path d="M196 214 Q192 226 198 228 Q204 229 206 225" stroke="${SKD}" stroke-width="4" fill="none" stroke-linecap="round"/>
 <!-- cheeks -->
 <ellipse cx="146" cy="232" rx="15" ry="9" fill="#ff7b8a" opacity=".45"/><ellipse cx="254" cy="232" rx="15" ry="9" fill="#ff7b8a" opacity=".45"/>
 ${mouth}`;
};
const girlHair = id => `
 <path d="M120 176 Q112 104 200 96 Q288 104 280 176 Q276 128 236 120 Q212 134 200 118 Q188 134 164 120 Q124 128 120 176Z" fill="url(#hr${id})"/>
 <path d="M200 98 L200 122" stroke="#8a6248" stroke-width="3" opacity=".6"/>
 <path d="M150 110 Q170 100 190 104" stroke="#8a6248" stroke-width="5" fill="none" stroke-linecap="round" opacity=".7"/>
 ${[[122,-1],[278,1]].map(([x,s])=>`<g><circle cx="${x+s*6}" cy="172" r="13" fill="#e01e37"/><path d="M${x+s*4} 182 Q${x+s*26} 230 ${x+s*14} 286 Q${x+s*6} 316 ${x+s*18} 336" stroke="url(#hr${id})" stroke-width="26" fill="none" stroke-linecap="round"/>
 ${[214,246,278,306].map(y=>`<path d="M${x+s*4} ${y} q${s*12} 8 ${s*26} 0" stroke="#5a3a28" stroke-width="3" fill="none"/>`).join('')}
 <path d="M${x+s*10} 330 l${s*12} 14 l${s*-14} 6Z" fill="#e01e37"/></g>`).join('')}
 <circle cx="200" cy="176" r="4" fill="#e01e37"/>`;
const body = (o,id) => `
 <!-- legs/skirt or pants -->
 ${o.who==='girl'
  ? `<path d="M140 450 L118 520 Q200 536 282 520 L260 450Z" fill="#1f3b7a"/><path d="M150 455 L136 515 M200 455 L200 524 M250 455 L264 515" stroke="#152a58" stroke-width="4"/>`
  : `<path d="M148 450 L142 524 L194 524 L200 470 L206 524 L258 524 L252 450Z" fill="#2b3a55"/><path d="M200 470 L200 524" stroke="#1c2840" stroke-width="4"/>`}
 <!-- shoes -->
 <path d="M128 520 Q122 546 170 548 Q192 548 192 532 L190 520Z" fill="#2a1a12"/><path d="M272 520 Q278 546 230 548 Q208 548 208 532 L210 520Z" fill="#2a1a12"/>
 <path d="M140 536 Q160 540 180 538" stroke="#fff" stroke-width="3" opacity=".3"/>
 <!-- torso: shirt + V sweater -->
 <path d="M130 330 Q132 300 170 292 L230 292 Q268 300 270 330 L262 460 L138 460Z" fill="${SHIRT}" stroke="${SHIRTD}" stroke-width="3"/>
 <path d="M136 330 Q140 306 172 298 L200 360 L228 298 Q260 306 264 330 L258 462 L142 462Z" fill="url(#vs${id})"/>
 <path d="M172 298 L200 360 L228 298" stroke="#ffd23f" stroke-width="6" fill="none" stroke-linejoin="round"/>
 <path d="M146 440 L254 440" stroke="#ffd23f" stroke-width="5"/><path d="M146 450 L254 450" stroke="${VESTD}" stroke-width="5"/>
 <!-- collar + tie -->
 <path d="M172 292 L190 316 L200 300 L210 316 L228 292 L200 290Z" fill="#fff" stroke="${SHIRTD}" stroke-width="3"/>
 <path d="M194 304 L206 304 L210 314 L204 352 L200 360 L196 352 L190 314Z" fill="${TIE}"/><path d="M196 304 L204 304 L202 312 L198 312Z" fill="#9d0b22"/>
 <!-- bag straps -->
 <path d="M148 302 Q142 360 150 450" stroke="${STRAP}" stroke-width="16" fill="none"/><path d="M252 302 Q258 360 250 450" stroke="${STRAP}" stroke-width="16" fill="none"/>
 <path d="M150 300 Q144 360 152 450" stroke="${STRAPD}" stroke-width="4" fill="none"/>
 <rect x="142" y="370" width="18" height="12" rx="3" fill="#ffd23f"/><rect x="240" y="370" width="18" height="12" rx="3" fill="#ffd23f"/>
 <!-- badge -->
 <circle cx="236" cy="336" r="10" fill="#ffd23f" stroke="#a86400" stroke-width="3"/>
 <!-- neck -->
 <path d="M180 270 L180 294 Q200 304 220 294 L220 270Z" fill="${SKD}"/>`;
const arms = (o,id) => {
 if (o.pose==='cheer') return arm(146,312,92,250,84,170,id)+hand(84,166,-18,1.15,-1,id)+arm(254,312,308,250,316,170,id)+hand(316,166,18,1.15,1,id);
 if (o.pose==='shock') return arm(146,312,104,330,120,268,id)+hand(124,266,-8,1.0,-1,id)+arm(254,312,296,330,280,268,id)+hand(276,266,8,1.0,1,id);
 // present: left arm on hip holding book, right arm out with open palm up
 return arm(146,312,108,380,150,420,id)+`<g transform="translate(118 372) rotate(-12)"><rect width="66" height="84" rx="6" fill="#2ec4b6" stroke="#178a80" stroke-width="4"/><rect x="8" y="8" width="50" height="10" rx="3" fill="#fff" opacity=".7"/><rect x="60" y="4" width="6" height="76" fill="#fff"/></g>`
  + arm(254,312,306,352,330,300,id)+hand(332,296,40,1.1,1,id);
};
window.mascot = (o={}) => {
 const id = (o.who||'boy')+(o.pose||'cheer')+Math.random().toString(36).slice(2,6);
 o.who=o.who||'boy'; o.pose=o.pose||'cheer';
 const head = `<g>${face(o,id)}${o.who==='girl'?girlHair(id):topi(id)}</g>`;
 return `<svg viewBox="0 0 400 560" width="${o.w||400}" height="${(o.w||400)*1.4}" xmlns="http://www.w3.org/2000/svg">${defs(id)}
 <ellipse cx="200" cy="548" rx="120" ry="12" fill="#000" opacity=".18"/>
 <g filter="url(#sh${id})">${body(o,id)}${o.pose==='shock'?'':arms(o,id)}${head}${o.pose==='shock'?arms(o,id):''}</g></svg>`;
};
})();
