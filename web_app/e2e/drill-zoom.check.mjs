// The Alabama -> National switch and a county click leave no glitch (#2068).
//
// A story map mounts its boxes a slice per frame (#1458). Before #2068 the national map showed the top rows only for seconds
// (a thin, squashed band), the county map showed grey boxes among coloured ones while it filled, and a click on a county with
// no card left the rest of the map faded with an outline on that county.
//
// Opens /stories/data-centers?state=AL&screen=overview, presses "National only", and records every animation frame. Fails if:
//   - after the first 300 ms following the switch, a frame shows the national grid (visible) with its drawn content under 60%
//     of its final height, or shows a map that is not yet complete;
//   - the county map is still dimmed (a box with opacity under 1) 1 s after a click with the pointer away.
// Runs at 1440x900 and at 390x844.
//
//   node e2e/drill-zoom.check.mjs [--base http://localhost:5173] [--shots <dir>]
//
// Run by hand: no CI job runs the e2e checks. Exits 1 on a failure. Needs the app and its API running.
import { chromium } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const shots = arg('shots', '')
const PROFILES = [
  ['desktop 1440x900', { viewport: { width: 1440, height: 900 } }],
  ['phone 390x844', { viewport: { width: 390, height: 844 }, hasTouch: false }],
]
const GRACE_MS = 300
const MIN_FRACTION = 0.6

const browser = await chromium.launch({ args: ['--use-gl=swiftshader'] })
let failed = false
const fail = (m) => { failed = true; console.error(`FAIL  ${m}`) }

for (const [name, ctx] of PROFILES) {
  const page = await (await browser.newContext(ctx)).newPage()
  await page.goto(`${base}/stories/data-centers?state=AL&screen=overview`)
  await page.waitForSelector('svg[data-map="county"][data-grid-complete]', { timeout: 90000 })
  await page.waitForTimeout(1500)

  // The county click: boxes with and without a card, pointer then moved off the map.
  const dimmed = async () =>
    page.evaluate(() => [...document.querySelectorAll('svg[data-map="county"] path[data-group], svg[data-map="county"] path')].filter((r) => Number(r.getAttribute('opacity') ?? 1) < 1).length)
  if (name.startsWith('desktop')) {
    const rects = page.locator('svg[data-map="county"] path[data-group]')
    const n = await rects.count()
    for (const k of [0.15, 0.4, 0.65, 0.9]) {
      const box = await rects.nth(Math.floor(n * k)).boundingBox()
      if (!box) continue
      await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2)
      await page.mouse.move(5, 5)
      await page.waitForTimeout(1100)
      const d = await dimmed()
      if (d > 0) fail(`${name}: ${d} boxes still dimmed 1 s after a click at ${Math.round(k * 100)}% with the pointer away`)
    }
    console.log(`${name}: county click checked`)
  }

  await page.evaluate(() => {
    window.__s = []
    const t0 = performance.now()
    const tick = () => {
      const svg = document.querySelector('svg[data-map], svg[data-national-grid]')
      let h = 0
      let visible = false
      if (svg) {
        visible = getComputedStyle(svg).visibility !== 'hidden'
        h = svg.getBBox().height
      }
      window.__s.push({ t: performance.now() - t0, kind: svg?.getAttribute('data-map') ?? (svg ? 'national' : 'none'), h, visible, done: !!svg?.hasAttribute('data-grid-complete') })
      requestAnimationFrame(tick)
    }
    tick()
  })
  await page.getByRole('button', { name: /^National( only)?$/ }).first().click()
  for (let i = 0; shots && i < 14; i++) { await page.screenshot({ path: `${shots}/${name.split(' ')[0]}-${String(i).padStart(2, '0')}.png` }); await page.waitForTimeout(150) }
  await page.waitForSelector('svg[data-map="national"][data-grid-complete]', { timeout: 90000 })
  await page.waitForTimeout(1500)
  const s = await page.evaluate(() => window.__s)
  const fin = [...s].reverse().find((f) => f.kind === 'national' && f.done)
  if (!fin) { fail(`${name}: no complete national map`); continue }
  const t0 = s.find((f) => f.kind === 'national')?.t ?? 0
  let worst = 1
  let partialShown = 0
  for (const f of s) {
    if (f.kind !== 'national' || f.t - t0 < GRACE_MS || !f.visible) continue
    worst = Math.min(worst, f.h / fin.h)
    if (!f.done) partialShown++
  }
  // A frame under the grace period still must not show a partial grid; the rule is a visible partial map, any time.
  const early = s.filter((f) => f.kind === 'national' && f.visible && !f.done && f.h / fin.h < MIN_FRACTION).length
  console.log(`${name}: national grid final ${Math.round(fin.h)}px; smallest visible frame ${(worst * 100).toFixed(0)}% of it; partial-visible frames ${partialShown}; partial frames under ${MIN_FRACTION * 100}%: ${early}`)
  if (worst < MIN_FRACTION) fail(`${name}: a frame after ${GRACE_MS} ms drew the grid at ${(worst * 100).toFixed(0)}% of its final height`)
  if (partialShown > 0) fail(`${name}: ${partialShown} visible frames showed an incomplete grid`)
  if (early > 0) fail(`${name}: ${early} frames showed a squashed partial grid`)
}
await browser.close()
if (failed) process.exit(1)
console.log('ok')
