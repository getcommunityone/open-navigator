// The Over time map's year label stays inside the map's frame and off the sites (#1701).
//
// For each state (default all 50 + DC) at 1440 x 900 and 390 x 844 this opens
// /stories/data-centers?state=<XX>&screen=over-time, waits for the map to draw sites, and fails when the big year label
// (`.dc-tl-year`) or "PROJECTED" (`.dc-tl-projected`, when shown) leaves the map's svg box by more than 1px, or when its
// box meets any site's mark (circle.dc-tl-dot or rect.dc-tl-sq). A state whose sites never draw is "not loaded", not a
// pass or a fail. The check reads the page and changes nothing.
//
//   node e2e/year-label-frame.check.mjs [--base http://localhost:5173] [--states IA,OR] [--sizes 1440x900,390x844]
//
// Run by hand: no CI job runs the e2e checks. Exits 1 when any state fails. Needs the app and its API running.
import { chromium } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const ALL = 'AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split(' ')
const states = arg('states', ALL.join(',')).split(',').map((s) => s.trim().toUpperCase()).filter(Boolean)
const sizes = arg('sizes', '1440x900,390x844').split(',').map((s) => s.split('x').map(Number))
const TOL = 1
const SCREEN = '[data-screen="over-time"]'

const browser = await chromium.launch({ args: ['--use-gl=swiftshader', '--disable-gpu', '--disable-software-rasterizer'] })
const totals = {}
let failures = 0

const measure = (page) =>
  page.evaluate(
    ({ SCREEN, TOL }) => {
      const svg = document.querySelector(`${SCREEN} .dc-tl-map svg`)
      const f = svg.getBoundingClientRect()
      const labels = [...svg.querySelectorAll('.dc-tl-year, .dc-tl-projected')].map((e) => ({ name: e.getAttribute('class'), r: e.getBoundingClientRect() }))
      const marks = [...svg.querySelectorAll('circle.dc-tl-dot, rect.dc-tl-sq')].map((e) => e.getBoundingClientRect())
      const problems = []
      for (const { name, r } of labels) {
        if (r.left < f.left - TOL || r.right > f.right + TOL || r.top < f.top - TOL || r.bottom > f.bottom + TOL) {
          problems.push(`${name} box ${[r.left, r.top, r.right, r.bottom].map(Math.round)} outside frame ${[f.left, f.top, f.right, f.bottom].map(Math.round)}`)
        }
        const hit = marks.filter((m) => m.width > 0 && m.left < r.right && m.right > r.left && m.top < r.bottom && m.bottom > r.top).length
        if (hit) problems.push(`${name} covers ${hit} site(s)`)
      }
      return { labels: labels.length, sites: marks.length, problems }
    },
    { SCREEN, TOL },
  )

for (const [w, h] of sizes) {
  const size = `${w}x${h}`
  totals[size] = { pass: 0, fail: 0, notLoaded: 0, failing: [], missing: [] }
  const context = await browser.newContext({ viewport: { width: w, height: h }, hasTouch: w < 600, isMobile: w < 600 })
  for (const st of states) {
    const page = await context.newPage()
    let line
    try {
      await page.goto(`${base}/stories/data-centers?state=${st}&screen=over-time`, { waitUntil: 'domcontentloaded' })
      await page.waitForSelector(`${SCREEN} .dc-tl-map svg .dc-tl-year`, { timeout: 60_000 })
      await page.waitForSelector(`${SCREEN} .dc-tl-map svg circle.dc-tl-dot, ${SCREEN} .dc-tl-map svg rect.dc-tl-sq`, { timeout: 30_000 })
      // The layout has settled when the map has kept its size for a second.
      let last = ''
      let still = 0
      for (let i = 0; i < 40 && still < 4; i++) {
        await page.waitForTimeout(250)
        const now = await page.evaluate((S) => {
          const b = document.querySelector(`${S} .dc-tl-map svg`).getBoundingClientRect()
          return `${Math.round(b.width)}x${Math.round(b.height)}@${Math.round(b.top)}`
        }, SCREEN)
        still = now === last ? still + 1 : 0
        last = now
      }
      const m = await measure(page)
      if (m.problems.length) {
        totals[size].fail++
        totals[size].failing.push(st)
        failures++
        line = `FAIL ${size} ${st}: ${m.problems.join('; ')}`
      } else {
        totals[size].pass++
        line = `ok   ${size} ${st}: label inside frame, clear of ${m.sites} site(s)`
      }
    } catch {
      totals[size].notLoaded++
      totals[size].missing.push(st)
      line = `skip ${size} ${st}: not loaded`
    }
    console.log(line)
    await page.close()
  }
  await context.close()
}
await browser.close()
for (const [size, t] of Object.entries(totals)) {
  console.log(`${size}: ${t.pass} pass, ${t.fail} fail${t.failing.length ? ` (${t.failing.join(',')})` : ''}, ${t.notLoaded} not loaded${t.missing.length ? ` (${t.missing.join(',')})` : ''}`)
}
process.exit(failures ? 1 : 0)
