// 사용법: node render/render.js <세트 폴더>  (예: sets/2026-12-01-hearing-loss-signs)
// <세트 폴더>/content.json 을 읽어 1080x1350(인스타 세로 4:5) JPEG 6장을 <세트 폴더>/out/ 에 만든다.
// 문구 표기: *강조* 는 초록색. 제목·본문은 줄 단위 배열.
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = __dirname;
const asset = (p) => 'file://' + path.join(ROOT, p);
const W = 1080, H = 1350;

const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const md = (s) => esc(s).replace(/\*(.+?)\*/g, '<span class="g">$1</span>');

const ICONS = {
  ear: `<svg viewBox="0 0 200 160" fill="none" stroke-linecap="round" stroke-linejoin="round">
    <path d="M30 60c8 8 8 32 0 40M48 48c14 14 14 50 0 64M66 36c20 20 20 68 0 88" stroke="#7CF77C" stroke-width="9"/>
    <path d="M110 70c0-26 18-44 40-44s40 18 40 42c0 20-12 30-20 40-8 10-6 26-22 30-12 3-20-6-20-14" stroke="#fff" stroke-width="9"/>
    <path d="M132 72c0-12 8-20 18-20s18 8 18 18c0 10-8 12-12 18" stroke="#fff" stroke-width="9"/></svg>`,
  tv: `<svg viewBox="0 0 200 160" fill="none" stroke-linecap="round" stroke-linejoin="round">
    <rect x="20" y="30" width="120" height="86" rx="12" stroke="#fff" stroke-width="9"/>
    <path d="M60 140h40M80 116v24" stroke="#fff" stroke-width="9"/>
    <path d="M155 60c8 8 8 26 0 34M170 46c14 14 14 48 0 62M185 34c18 18 18 70 0 88" stroke="#7CF77C" stroke-width="8"/></svg>`,
  ask: `<svg viewBox="0 0 200 160" fill="none" stroke-linecap="round" stroke-linejoin="round">
    <path d="M20 30h110a14 14 0 0 1 14 14v50a14 14 0 0 1-14 14H64l-28 24v-24H20A14 14 0 0 1 6 94V44a14 14 0 0 1 14-14z" stroke="#fff" stroke-width="9"/>
    <path d="M60 58a16 16 0 1 1 22 15c-6 3-7 6-7 11M75 98v1" stroke="#7CF77C" stroke-width="9"/>
    <path d="M158 52h26a10 10 0 0 1 10 10v30a10 10 0 0 1-10 10h-6v16l-18-16h-2" stroke="#7CF77C" stroke-width="7"/></svg>`,
  ring: `<svg viewBox="0 0 200 160" fill="none" stroke-linecap="round" stroke-linejoin="round">
    <path d="M40 70c0-30 22-52 50-52s50 22 50 50c0 24-14 36-24 48-10 12-8 30-28 34-14 3-24-6-24-16" stroke="#fff" stroke-width="9"/>
    <path d="M66 72c0-14 10-24 24-24s22 10 22 22c0 12-10 14-14 22" stroke="#fff" stroke-width="9"/>
    <path d="M160 30l10-10M170 60h18M160 90l10 10" stroke="#7CF77C" stroke-width="9"/>
    <path d="M10 40l12 8M6 70h14M10 100l12-8" stroke="#7CF77C" stroke-width="7"/></svg>`,
  tired: `<svg viewBox="0 0 200 160" fill="none" stroke-linecap="round" stroke-linejoin="round">
    <rect x="20" y="50" width="120" height="60" rx="12" stroke="#fff" stroke-width="9"/>
    <path d="M148 70v20" stroke="#fff" stroke-width="12"/>
    <rect x="34" y="64" width="26" height="32" rx="4" fill="#7CF77C"/>
    <path d="M160 20h24l-24 26h24" stroke="#7CF77C" stroke-width="7"/></svg>`,
  check: `<svg viewBox="0 0 200 160" fill="none" stroke-linecap="round" stroke-linejoin="round">
    <rect x="14" y="22" width="96" height="124" rx="10" stroke="#fff" stroke-width="9"/>
    <path d="M44 22v-6h36v6" stroke="#fff" stroke-width="9"/>
    <path d="M30 60l8 8 14-14M30 92l8 8 14-14M30 124l8 8 14-14" stroke="#7CF77C" stroke-width="8"/>
    <path d="M64 62h30M64 94h30" stroke="#fff" stroke-width="8"/>
    <circle cx="150" cy="90" r="18" stroke="#fff" stroke-width="9"/>
    <path d="M118 146c4-20 18-30 32-30s28 10 32 30" stroke="#fff" stroke-width="9"/>
    <path d="M130 20h50a10 10 0 0 1 10 10v20a10 10 0 0 1-10 10h-30l-14 12V60" stroke="#7CF77C" stroke-width="7"/></svg>`,
};

const css = `
@font-face{font-family:P;font-weight:500;src:url(${asset('fonts/Pretendard-Medium.otf')})}
@font-face{font-family:P;font-weight:600;src:url(${asset('fonts/Pretendard-SemiBold.otf')})}
@font-face{font-family:P;font-weight:700;src:url(${asset('fonts/Pretendard-Bold.otf')})}
@font-face{font-family:P;font-weight:800;src:url(${asset('fonts/Pretendard-ExtraBold.otf')})}
@font-face{font-family:P;font-weight:900;src:url(${asset('fonts/Pretendard-Black.otf')})}
*{margin:0;padding:0;box-sizing:border-box}
body{width:${W}px;height:${H}px;font-family:P,sans-serif;color:#fff;overflow:hidden;
 background:radial-gradient(ellipse 70% 55% at 92% 78%,#127a34 0%,rgba(18,122,52,0) 70%),
 linear-gradient(160deg,#06341f 0%,#032a17 45%,#04381e 100%);position:relative;letter-spacing:-0.02em;word-break:keep-all}
.g{color:#7CF77C}
.pill{position:absolute;top:56px;right:60px;background:#7CF77C;color:#062c18;font-weight:800;font-size:46px;
 padding:14px 40px;border-radius:60px}
.icon svg{width:230px;height:184px}
.bar{width:150px;height:14px;border-radius:8px;background:#7CF77C}
.footer{position:absolute;left:0;right:0;bottom:0;height:150px;background:#fff;display:flex;align-items:center;padding:0 64px;gap:44px}
.footer img{height:96px}
.footer .sep{width:3px;height:70px;background:#bbb}
.footer .t{color:#1b1b1b;font-weight:800;font-size:42px;letter-spacing:-0.03em}
/* cover */
.cover{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:0 60px}
.cover h1{font-weight:900;font-size:128px;line-height:1.16;margin:34px 0 54px}
.cover p{font-weight:700;font-size:52px;line-height:1.5;margin-top:54px}
/* content */
.content{position:absolute;left:84px;right:70px;top:120px;bottom:150px;display:flex;flex-direction:column;justify-content:center;padding-bottom:30px}
.content h2{font-weight:900;font-size:120px;line-height:1.16;margin:26px 0 48px}
.content ul{list-style:none;margin-top:58px}
.content li{font-weight:700;font-size:52px;line-height:1.42;padding-left:70px;position:relative;margin-bottom:34px}
.content li:before{content:'';position:absolute;left:4px;top:20px;width:34px;height:34px;border-radius:50%;background:#7CF77C}
/* cta */
.cta .text{position:absolute;left:72px;top:120px;bottom:150px;width:600px;z-index:2;display:flex;flex-direction:column;justify-content:center;padding-bottom:20px}
.cta h2{font-weight:900;font-size:96px;line-height:1.18;margin:26px 0 44px}
.cta p{font-weight:700;font-size:44px;line-height:1.5;margin-top:44px}
.cta .chip{align-self:flex-start;margin-top:52px;background:#7CF77C;color:#062c18;font-weight:800;font-size:36px;padding:20px 34px;border-radius:50px;white-space:nowrap}
.cta .person{position:absolute;right:-70px;bottom:150px;height:900px;z-index:1}
`;

function slideHtml(s, i, n, brand) {
  const pill = `<div class="pill">${i + 1}/${n}</div>`;
  const footer = `<div class="footer"><img src="${asset('assets/logo.png')}"><div class="sep"></div><div class="t">${esc(brand)}</div></div>`;
  let body;
  if (s.type === 'cover') {
    body = `<div class="cover"><div class="icon">${ICONS[s.icon] || ICONS.ear}</div>
      <h1>${s.title.map(md).join('<br>')}</h1><div class="bar"></div>
      <p>${s.sub.map(md).join('<br>')}</p></div>`;
  } else if (s.type === 'cta') {
    body = `<div class="cta"><div class="text"><div class="icon">${ICONS[s.icon] || ICONS.check}</div>
      <h2>${s.title.map(md).join('<br>')}</h2><div class="bar"></div>
      <p>${s.body.map(md).join('<br>')}</p>
      ${s.chip ? `<div class="chip">${esc(s.chip)}</div>` : ''}</div>
      <img class="person" src="${asset('assets/person_cut.png')}"></div>${footer}`;
  } else {
    body = `<div class="content"><div class="icon">${ICONS[s.icon] || ICONS.ear}</div>
      <h2>${s.title.map(md).join('<br>')}</h2><div class="bar"></div>
      <ul>${s.bullets.map((b) => `<li>${md(b)}</li>`).join('')}</ul></div>${footer}`;
  }
  return `<!doctype html><html><head><meta charset="utf-8"><style>${css}</style></head><body>${pill}${body}</body></html>`;
}

(async () => {
  const setDir = path.resolve(process.argv[2]);
  const data = JSON.parse(fs.readFileSync(path.join(setDir, 'content.json'), 'utf8'));
  const outDir = path.join(setDir, 'out');
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: W, height: H } });
  const n = data.slides.length;
  for (let i = 0; i < n; i++) {
    const file = path.join(ROOT, `.slide_${i}.html`);
    fs.writeFileSync(file, slideHtml(data.slides[i], i, n, data.brand));
    await page.goto('file://' + file);
    await page.evaluate(() => document.fonts.ready);
    const out = path.join(outDir, `${String(i + 1).padStart(2, '0')}.jpg`);
    await page.screenshot({ path: out, type: 'jpeg', quality: 92 });
    fs.unlinkSync(file);
    console.log(out);
  }
  await browser.close();
})();
