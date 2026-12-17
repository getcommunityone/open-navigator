// Screenshot change report (#4126): the home page, a state drill-down and a town page, on desktop and phone, compared
// with the previous run so the owner reviews only what changed. Run against the local or dev site, not the public one.
//
//   cd web_app && node e2e/ux-change-report.mjs http://localhost:5173 ../.playwright-mcp/changes
//   node e2e/ux-change-report.mjs <base> <outdir> [--state AL] [--city Tuscaloosa] [--threshold 0.5]
//
// Each run writes <outdir>/<UTC stamp>/ (<view>.png, <view>.diff.png, <view>.txt, <view>.json, report.html) and
// <outdir>/latest.html. The comparison runs in the Playwright browser (canvas), so there is no new npm dependency.
// Details and how to schedule it: web_docs/docs/development/home-ux-grading-cycle.md.
import { chromium } from 'playwright'
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import process from 'node:process'
import { Buffer } from 'node:buffer'

const args = process.argv.slice(2)
const flag = (name, dflt) => {
  const i = args.indexOf(`--${name}`)
  if (i < 0) return dflt
  const v = args[i + 1]
  args.splice(i, 2)
  return v
}
const STATE = flag('state', 'AL').toUpperCase()
const CITY = flag('city', 'Tuscaloosa')
const THRESHOLD = Number(flag('threshold', '0.5')) // % of the screen that must change to call a view changed
const [base = 'http://localhost:5173', outRoot = '../.playwright-mcp/changes'] = args
const stamp = new Date().toISOString().replace(/[-:]/g, '').slice(0, 13) + 'Z'
const runDir = join(outRoot, stamp)
mkdirSync(runDir, { recursive: true })

const DESKTOP = { width: 1440, height: 900 }
const PHONE = { width: 390, height: 844 }
const town = `/?state=${encodeURIComponent(STATE)}&city=${encodeURIComponent(CITY)}`
export const VIEWS = [
  { name: 'home', label: 'Home page (national map)', path: '/', viewport: DESKTOP },
  { name: 'state', label: `State drill-down (${STATE})`, path: `/?state=${encodeURIComponent(STATE)}`, viewport: DESKTOP },
  { name: 'town', label: `Town page (${CITY}, ${STATE})`, path: town, viewport: DESKTOP },
  { name: 'home-phone', label: 'Home page, phone', path: '/', viewport: PHONE, mobile: true },
  { name: 'state-phone', label: `State drill-down (${STATE}), phone`, path: `/?state=${encodeURIComponent(STATE)}`, viewport: PHONE, mobile: true },
  { name: 'town-phone', label: `Town page (${CITY}, ${STATE}), phone`, path: town, viewport: PHONE, mobile: true },
]

const LOADING = /Loading…|Loading\.\.\./
const MAP_ERROR = /could not be loaded/i

function previousRun() {
  if (!existsSync(outRoot)) return null
  const runs = readdirSync(outRoot).filter((d) => /^\d{8}T\d{4}Z$/.test(d) && d < stamp).sort()
  return runs.length ? join(outRoot, runs[runs.length - 1]) : null
}

/** Visible lines added and removed since the last run (set difference, page order kept). */
function textChanges(before, after) {
  const clean = (t) => t.split('\n').map((l) => l.trim()).filter((l) => l.length > 1)
  const a = clean(before)
  const b = clean(after)
  const sa = new Set(a)
  const sb = new Set(b)
  return { added: [...new Set(b.filter((l) => !sa.has(l)))], removed: [...new Set(a.filter((l) => !sb.has(l)))] }
}

/**
 * Compare two PNGs in the browser. Changed 16 px cells are joined into boxes, drawn in red on the new screenshot.
 * Returns the changed share of the new image (%) and the marked image as a PNG data URL.
 */
async function imageDiff(page, beforePng, afterPng) {
  const b64 = (buf) => 'data:image/png;base64,' + buf.toString('base64')
  return page.evaluate(
    async ({ before, after }) => {
      const load = (src) => new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = src })
      const [ia, ib] = await Promise.all([load(before), load(after)])
      const W = ib.width
      const H = ib.height
      const read = (img) => { const c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, W, H); x.drawImage(img, 0, 0); return x.getImageData(0, 0, W, H).data }
      const A = read(ia)
      const B = read(ib)
      const CELL = 16
      const cols = Math.ceil(W / CELL)
      const rows = Math.ceil(H / CELL)
      const hit = new Uint8Array(cols * rows)
      let changedPx = 0
      for (let y = 0; y < H; y++) {
        for (let x = 0; x < W; x++) {
          const k = (y * W + x) * 4
          const outside = x >= ia.width || y >= ia.height
          const d = outside ? 255 : Math.abs(A[k] - B[k]) + Math.abs(A[k + 1] - B[k + 1]) + Math.abs(A[k + 2] - B[k + 2])
          if (d > 48) { changedPx++; hit[Math.floor(y / CELL) * cols + Math.floor(x / CELL)] = 1 }
        }
      }
      // Join touching changed cells (with a one-cell gap) into boxes.
      const seen = new Uint8Array(cols * rows)
      const boxes = []
      for (let i = 0; i < hit.length; i++) {
        if (!hit[i] || seen[i]) continue
        let [x0, y0, x1, y1] = [i % cols, Math.floor(i / cols), i % cols, Math.floor(i / cols)]
        const stack = [i]
        seen[i] = 1
        while (stack.length) {
          const j = stack.pop()
          const cx = j % cols
          const cy = Math.floor(j / cols)
          x0 = Math.min(x0, cx); y0 = Math.min(y0, cy); x1 = Math.max(x1, cx); y1 = Math.max(y1, cy)
          for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) {
            const nx = cx + dx
            const ny = cy + dy
            if (nx < 0 || ny < 0 || nx >= cols || ny >= rows) continue
            const n = ny * cols + nx
            if (hit[n] && !seen[n]) { seen[n] = 1; stack.push(n) }
          }
        }
        boxes.push([x0 * CELL, y0 * CELL, (x1 + 1) * CELL, (y1 + 1) * CELL])
      }
      const c = document.createElement('canvas')
      c.width = W
      c.height = H
      const x = c.getContext('2d')
      x.drawImage(ib, 0, 0)
      x.fillStyle = 'rgba(255,255,255,0.35)'
      x.fillRect(0, 0, W, H)
      for (const [a0, b0, a1, b1] of boxes) {
        x.drawImage(ib, a0, b0, a1 - a0, b1 - b0, a0, b0, a1 - a0, b1 - b0)
        x.strokeStyle = '#dc2626'
        x.lineWidth = 3
        x.strokeRect(a0 - 2, b0 - 2, a1 - a0 + 4, b1 - b0 + 4)
      }
      return { changedPct: (100 * changedPx) / (W * H), boxes: boxes.length, sizeChanged: ia.width !== W || ia.height !== H, png: c.toDataURL('image/png') }
    },
    { before: b64(beforePng), after: b64(afterPng) },
  )
}

const esc = (s) => String(s).replace(/[&<>"]/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[ch])

function reportHtml(results, prev, relDir) {
  const problems = results.filter((r) => r.problem)
  const changed = results.filter((r) => r.changed)
  const card = (r) => {
    const img = r.compared ? `${relDir}${r.name}.diff.png` : `${relDir}${r.name}.png`
    const words = r.text && (r.text.added.length || r.text.removed.length)
      ? `<details open><summary>Words that changed</summary><div class="cols"><div><b>New</b><ul>${r.text.added.slice(0, 40).map((l) => `<li class="add">${esc(l)}</li>`).join('')}</ul></div><div><b>Gone</b><ul>${r.text.removed.slice(0, 40).map((l) => `<li class="del">${esc(l)}</li>`).join('')}</ul></div></div></details>`
      : ''
    const status = r.problem ? `<span class="bad">${esc(r.problem)}</span>` : !r.compared ? 'First run: nothing to compare with yet' : r.changed ? `<span class="chg">Changed: ${r.changedPct.toFixed(1)}% of the screen, ${r.boxes} area${r.boxes === 1 ? '' : 's'}</span>` : 'No visible change'
    return `<section id="${r.name}"><h2>${esc(r.label)}</h2><p>${status} · <a href="${esc(r.url)}">${esc(r.url)}</a> · ${r.seconds}s</p>${words}<img src="${img}" alt="${esc(r.label)}" loading="lazy"></section>`
  }
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Screenshot changes ${stamp}</title>
<style>body{font:15px/1.5 system-ui,sans-serif;margin:0 auto;max-width:1500px;padding:16px;color:#111;background:#fff}h1{font-size:22px}h2{font-size:18px;margin:28px 0 4px}img{max-width:100%;border:1px solid #ccc}.bad{color:#b91c1c;font-weight:600}.chg{color:#b45309;font-weight:600}.cols{display:grid;grid-template-columns:1fr 1fr;gap:16px}.add{color:#15803d}.del{color:#b91c1c;text-decoration:line-through}ul{margin:4px 0;padding-left:18px;font-size:13px}</style></head><body>
<h1>Screenshot changes, ${stamp}</h1>
<p>Site: ${esc(base)} · compared with ${prev ? esc(prev.split('/').pop()) : 'nothing (first run)'} · red boxes mark what changed.</p>
<p><b>${problems.length ? `${problems.length} view${problems.length === 1 ? '' : 's'} failed: ${problems.map((r) => `<a href="#${r.name}">${esc(r.label)}</a>`).join(', ')}.` : 'Every view loaded.'}</b> ${changed.length ? `Changed: ${changed.map((r) => `<a href="#${r.name}">${esc(r.label)}</a>`).join(', ')}.` : 'No view changed.'}</p>
${results.map(card).join('\n')}</body></html>`
}

const prev = previousRun()
// PLAYWRIGHT_CHROMIUM_PATH points at a browser when the installed one doesn't match this Playwright version.
const browser = await chromium.launch(process.env.PLAYWRIGHT_CHROMIUM_PATH ? { executablePath: process.env.PLAYWRIGHT_CHROMIUM_PATH } : {})
const scratch = await (await browser.newContext()).newPage()
const results = []
for (const v of VIEWS) {
  const ctx = await browser.newContext({ viewport: v.viewport, deviceScaleFactor: 1, isMobile: !!v.mobile, hasTouch: !!v.mobile, reducedMotion: 'reduce' })
  const page = await ctx.newPage()
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  const t = Date.now()
  let gotoError = null
  await page.goto(base + v.path, { waitUntil: 'domcontentloaded', timeout: 120000 }).catch((e) => { gotoError = e.message })
  await page.waitForFunction((re) => !new RegExp(re).test(document.body.innerText) && document.querySelectorAll('svg path').length > 40, LOADING.source, { timeout: 60000 }).catch(() => {})
  await page.waitForLoadState('networkidle', { timeout: 15000 }).catch(() => {})
  // Scroll the page once so lazy thumbnails load, then wait for every image: a half-loaded image is not a change.
  await page.evaluate(async () => {
    for (let y = 0; y < document.body.scrollHeight; y += 600) { window.scrollTo(0, y); await new Promise((r) => setTimeout(r, 120)) }
    window.scrollTo(0, 0)
  }).catch(() => {})
  await page.waitForFunction(() => [...document.images].every((i) => i.complete), null, { timeout: 20000 }).catch(() => {})
  await page.waitForLoadState('networkidle', { timeout: 15000 }).catch(() => {})
  await page.waitForTimeout(3000)
  const png = await page.screenshot({ path: join(runDir, `${v.name}.png`), fullPage: true })
  const text = await page.evaluate(() => document.body.innerText).catch(() => '')
  writeFileSync(join(runDir, `${v.name}.txt`), text)
  const problem = gotoError ? `Page did not open: ${gotoError.split('\n')[0]}`
    : MAP_ERROR.test(text) ? 'The map could not be loaded'
    : LOADING.test(text) ? 'Still loading after 60 s'
    : errors.length ? `Page error: ${errors[0].slice(0, 160)}`
    : null
  const r = { name: v.name, label: v.label, url: base + v.path, seconds: Math.round((Date.now() - t) / 1000), problem, compared: false, changed: false }
  const before = prev && join(prev, `${v.name}.png`)
  if (before && existsSync(before)) {
    const d = await imageDiff(scratch, readFileSync(before), png)
    writeFileSync(join(runDir, `${v.name}.diff.png`), Buffer.from(d.png.split(',')[1], 'base64'))
    const beforeText = existsSync(join(prev, `${v.name}.txt`)) ? readFileSync(join(prev, `${v.name}.txt`), 'utf8') : ''
    Object.assign(r, { compared: true, changedPct: d.changedPct, boxes: d.boxes, changed: d.changedPct >= THRESHOLD || d.sizeChanged, text: textChanges(beforeText, text) })
  }
  writeFileSync(join(runDir, `${v.name}.json`), JSON.stringify(r, null, 1))
  results.push(r)
  console.log(v.name, r.problem ?? (r.compared ? `${r.changedPct.toFixed(1)}% changed` : 'first run'))
  await ctx.close()
}
await browser.close()
writeFileSync(join(runDir, 'report.html'), reportHtml(results, prev, ''))
writeFileSync(join(outRoot, 'latest.html'), reportHtml(results, prev, `${stamp}/`))
console.log(`Report: ${join(runDir, 'report.html')} (also ${join(outRoot, 'latest.html')})`)
