// Home-page UX grading screenshots (#3606). Six first-screen views of the home map and its state drill-down, on the
// real API, for one grading round of web_docs/docs/development/home-ux-grading-cycle.md.
//
//   cd web_app && node e2e/ux-grade-shots.mjs http://localhost:5173 ../.playwright-mcp/r41 grade
//
// Writes <outdir>/<prefix>-<view>.png and prints, per view, mapTop (the map's top edge in px) and whether "Loading…"
// was still on screen. Phone mapTop is a number to bring down, not a pass mark: home opens with Find your town (#4138).
import { chromium, devices } from 'playwright'
import { mkdirSync } from 'node:fs'

const [base = 'http://localhost:5173', out = '../.playwright-mcp/rX', prefix = 'grade'] = process.argv.slice(2)
mkdirSync(out, { recursive: true })
const ua = devices['iPhone 13'].userAgent
const DESKTOP = { width: 1440, height: 900 }
const PHONE = { width: 390, height: 844 }
// [name, path, viewport, deviceScaleFactor, mobile]
const views = [
  ['D1', '/', DESKTOP, 1, false],
  ['D2', '/?state=AL&city=Tuscaloosa', DESKTOP, 1, false],
  ['D3', '/?state=AL', DESKTOP, 1, false],
  ['P1', '/', PHONE, 3, true],
  ['P2', '/?state=AL&city=Tuscaloosa', PHONE, 3, true],
  ['P3', '/?state=AL', PHONE, 3, true],
]

const browser = await chromium.launch()
const one = async ([name, path, viewport, dsf, mobile]) => {
  const ctx = await browser.newContext({
    viewport,
    deviceScaleFactor: dsf,
    isMobile: mobile,
    hasTouch: mobile,
    userAgent: mobile ? ua : undefined,
    reducedMotion: 'reduce',
  })
  const page = await ctx.newPage()
  await page.goto(base + path, { waitUntil: 'domcontentloaded', timeout: 120000 }).catch(() => {})
  // Wait for the map to draw and every loader (`data-loading`, #3687) and "Loading…" to clear, up to 60 s; a view still loading is graded as it stands.
  await page
    .waitForFunction(
      () => !document.querySelector('[data-loading]') && !/Loading…|Loading\.\.\./.test(document.body.innerText) && document.querySelectorAll('svg path').length > 40,
      null,
      { timeout: 60000 },
    )
    .catch(() => console.log(name, 'still loading after 60 s'))
  await page.waitForLoadState('networkidle', { timeout: 20000 }).catch(() => {})
  await page.waitForTimeout(3000)
  await page.screenshot({ path: `${out}/${prefix}-${name}.png` })
  const info = await page.evaluate(() => {
    const maps = [...document.querySelectorAll('svg')].filter((s) => s.querySelectorAll('path').length > 40)
    const tops = maps.map((s) => s.getBoundingClientRect().top)
    return {
      mapTop: tops.length ? Math.round(Math.min(...tops)) : null,
      loading: Boolean(document.querySelector('[data-loading]')) || /Loading…|Loading\.\.\./.test(document.body.innerText),
    }
  })
  console.log(name, JSON.stringify(info))
  await ctx.close()
}
// Three views at a time: a round's pictures take about a minute instead of several.
const queue = [...views]
await Promise.all([1, 2, 3].map(async () => { while (queue.length) await one(queue.shift()) }))
await browser.close()
