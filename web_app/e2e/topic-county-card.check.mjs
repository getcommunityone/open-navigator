// Topic story county card check (#1715). On a topic story's state map (drill on click) the hover card is drawn in the text
// column's slot (#1768), fully in view without scrolling, and a mouse can travel from the county to its button, which drills.
// Run: node e2e/topic-county-card.check.mjs --base http://localhost:5202 [--path "/stories/guns?state=AL&screen=overview"]
import { chromium } from 'playwright'

const arg = (n, d) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : d }
const base = arg('base', 'http://localhost:5173')
const path = arg('path', '/stories/guns?state=AL&screen=overview')
const sizes = [[1694, 766], [1440, 900]]
let failed = 0
const check = (ok, msg) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}`); if (!ok) failed++ }

const b = await chromium.launch()
for (const [w, h] of sizes) {
  const p = await (await b.newContext({ viewport: { width: w, height: h } })).newPage()
  await p.goto(base + path, { timeout: 120000 })
  await p.waitForSelector('.stance-map--county path[data-group]', { timeout: 120000 })
  await p.waitForTimeout(3000)
  const pts = await p.evaluate(() => [...document.querySelectorAll('.stance-map--county path[data-group]')]
    .map((r) => { const q = r.getBoundingClientRect(); return { x: q.x + q.width / 2, y: q.y + q.height / 2, f: r.getAttribute('fill') } })
    .filter((o) => o.f && !/^#(e|d|f)/i.test(o.f)))
  let box = null
  const step = Math.max(1, Math.ceil(pts.length / 15))
  for (let i = 0; i < pts.length && !box; i += step) {
    await p.mouse.move(pts[i].x, pts[i].y)
    await p.waitForTimeout(500)
    box = await p.evaluate(() => { const c = document.querySelector('.map-hover-card'); if (!c) return null; const q = c.getBoundingClientRect(); return { top: q.top, bottom: q.bottom, left: q.left, right: q.right } })
  }
  check(!!box, `${w}x${h}: hovering a county shows its card`)
  if (box) {
    check(box.top >= 0 && box.bottom <= h && box.left >= 0 && box.right <= w, `${w}x${h}: card in view (${Math.round(box.top)}-${Math.round(box.bottom)} of ${h})`)
    const btn = p.locator('.map-hover-card .map-hover-open')
    const bb = await btn.boundingBox()
    check(!!bb, `${w}x${h}: the card has its button`)
    if (bb) {
      await p.mouse.move(bb.x + bb.width / 2, bb.y + bb.height / 2, { steps: 12 })
      await p.waitForTimeout(700)
      check(await btn.isVisible(), `${w}x${h}: the card stays up while the mouse travels to its button`)
      await btn.click()
      await p.waitForTimeout(1500)
      check(/screen=overview/.test(p.url()) && /state=AL/.test(p.url()), `${w}x${h}: the button opens the story (${p.url().replace(base, '')})`)
    }
  }
  await p.close()
}
await b.close()
process.exit(failed ? 1 : 0)
