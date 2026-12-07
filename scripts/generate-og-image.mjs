// Render a precise text layout; read the slogan from the same data as the home.
// Run with the Playwright installation used by scripts/smoke-portfolio-ui.mjs.
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { hero, profile, stageOrder, stages } from '../src/site-data.js';

const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const font = await fs.readFile(path.join(root,'public/assets/fonts/PretendardVariable.woff2'));
const photo = await fs.readFile(path.join(root,'public',profile.photo));
const escape = value => String(value).replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const colors = ['#EE8579','#E3B042','#3E9B6E','#3B8EEA','#9D8FE0'];
const browser = await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH || undefined});
try {
  const page = await browser.newPage({viewport:{width:1200,height:630},deviceScaleFactor:1});
  await page.setContent(`<!doctype html><html lang="ko"><meta charset="utf-8"><style>
    @font-face {font-family:Pretendard;src:url(data:font/woff2;base64,${font.toString('base64')}) format('woff2');font-weight:100 900;font-display:block;}
    * {box-sizing:border-box;margin:0;} body {width:1200px;height:630px;color:#1F1D19;background:#F7F0E4;font-family:Pretendard,sans-serif;}
    body:before {content:'';position:absolute;inset:0;background:radial-gradient(#E7DDCC 1px,transparent 1px) 0 0/22px 22px;mask-image:linear-gradient(90deg,transparent 48%,#000);}
    .mark {position:absolute;left:72px;top:64px;width:64px;height:8px;border-radius:8px;background:linear-gradient(90deg,${colors.map((c,i)=>`${c} ${i*20}% ${(i+1)*20}%`).join(',')});}
    img {position:absolute;left:72px;top:122px;width:210px;height:281px;object-fit:cover;border:5px solid white;border-radius:25px;box-shadow:0 20px 32px #30251822;}
    .copy {position:absolute;left:330px;top:105px;} h1 {font-size:128px;line-height:1;font-weight:900;letter-spacing:-7px;} h1 span {color:#EE8579;}
    .role {margin-top:11px;color:#B03F35;font-size:26px;font-weight:750;} h2 {margin-top:25px;font-size:40px;line-height:1.35;font-weight:850;letter-spacing:-1.5px;} h2 em {font-style:normal;color:#B03F35;}
    footer {position:absolute;left:72px;right:72px;top:529px;border-top:2px solid #E9DFCE;padding-top:23px;display:flex;align-items:center;justify-content:space-between;}
    .stages {display:flex;gap:22px;font-size:19px;color:#6B6255;} .stage {display:flex;align-items:center;gap:9px;} i {width:14px;height:14px;border-radius:50%;} .projects {font-size:22px;font-weight:800;letter-spacing:-.5px;}
  </style><body><div class="mark"></div><img alt="${escape(profile.name)} 사진" src="data:image/jpeg;base64,${photo.toString('base64')}"><div class="copy"><h1>${escape(profile.name)}<span>.</span></h1><p class="role">${escape(profile.role)}</p><h2>${escape(hero.headline[0])}<br><em>${escape(hero.headline.slice(1).join(' '))}</em></h2></div><footer><div class="stages">${stageOrder.map((key,i)=>`<span class="stage"><i style="background:${colors[i]}"></i>${escape(stages[key].label)}</span>`).join('')}</div><div class="projects">MyCrewSoft · N°BLACK · Cinema Talk</div></footer></body></html>`);
  await page.evaluate(()=>document.fonts.ready);
  await page.locator('img').evaluate(img=>img.decode());
  const heading = await page.locator('h2').boundingBox();
  if (heading.x + heading.width > 1128 || heading.y + heading.height > 480) throw new Error('OG slogan exceeds the text region');
  await page.screenshot({path:path.join(root,'public/og-image.png')});
  console.log('Generated public/og-image.png from the current home slogan (1200 x 630).');
} finally {await browser.close();}
