// The national map is first drawn in its final colors, on the story's Overview and on the home page (#1801).
//
// The map's colors come from a second request, the speakers' counts by state (`GET /api/data-centers/positions`). While
// it was on its way the map was drawn with every state in the teal of "meetings only", and then redrawn in the speakers'
// colors: a green country that turned mostly red.
//
// The fault needs one order of arrival: the meeting counts first, the speakers' counts after. This check makes that order
// on every run: it holds the speakers' counts until the meeting counts have arrived, then for up to 6 seconds more (it
// stops waiting as soon as a box is drawn, which is the fault). It fails unless:
//   - the map draws its boxes (so the check is not passing on nothing);
//   - no box is drawn while the speakers' counts are held;
//   - the first frame that shows a box comes after the speakers' counts have arrived;
//   - no box changes its fill after it is first drawn.
// A second case fails the request: the map must then be drawn anyway, with meetings only.
//
//   node e2e/national-map-colors.check.mjs [--base http://localhost:5173] [--browser chromium|firefox|webkit]
//
// Run by hand: no CI job runs the e2e checks. Exits 1 on a failure. Needs the app (and its API) running; it reads the
// page, it changes nothing.
import { chromium, firefox, webkit } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const engine = arg('browser', 'chromium')
const HOLD_MS = 6000
/** The two pages that draw the national map: the path, the map's <svg>, the request its colors come from (a glob, and the
 *  same as a pattern for the page's own fetch) and the meeting counts it is drawn from. Since #2042 the story's colors are
 *  the v4 readings (`/api/topics/{id}/state-map`); the home page still reads the speakers' counts. */
const SPEAKERS = { glob: '**/api/data-centers/positions**', re: '\\/api\\/data-centers\\/positions', counts: '\\/api\\/data-centers\\/meeting-mentions' }
const READINGS = { glob: '**/api/topics/*/state-map**', re: '\\/api\\/topics\\/\\d+\\/state-map', counts: '\\/api\\/topics\\/\\d+\\/states' }
const PAGES = [
  ['the story\'s Overview', '/stories/data-centers?screen=overview', 'svg[data-map="national"]', READINGS],
  ['the home page', '/', '.home-story-map svg[data-grid-complete], .home-story-map svg', SPEAKERS],
]
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

// Software GL: on some machines (WSL after a restart) headless Chromium produces no frames with the default GPU path.
const browser =
  engine === 'firefox'
    ? await firefox.launch()
    : engine === 'webkit'
      ? await webkit.launch()
      : await chromium.launch({ args: ['--use-gl=swiftshader', '--disable-gpu', '--disable-software-rasterizer'] })
let failures = 0
let checked = 0
const check = (label, ok, detail) => {
  checked++
  if (!ok) failures++
  console.log(`${ok ? 'ok   ' : 'FAIL '} ${label}${ok || !detail ? '' : `: ${detail}`}`)
}

/** Records, on every frame, each box's fill the first time it is seen and how many boxes later changed theirs. */
const recorder = ([mapSvg, countsRe]) => {
  window.__map = { firstAt: null, first: [], changed: 0, frames: 0, countsAt: null, failedAt: null }
  // When the speakers' counts reach the page, read in the page itself: a note taken from outside arrives after the page
  // has already drawn with them.
  const realFetch = window.fetch.bind(window)
  window.fetch = async (...args) => {
    const url = String(typeof args[0] === 'string' ? args[0] : (args[0]?.url ?? args[0]))
    const counts = new RegExp(countsRe).test(url)
    try {
      const res = await realFetch(...args)
      if (counts) window.__map.countsAt ??= performance.now()
      return res
    } catch (err) {
      if (counts) window.__map.failedAt ??= performance.now()
      throw err
    }
  }
  const tick = () => {
    const boxes = document.querySelector(mapSvg)?.querySelectorAll('rect[data-box]') ?? []
    if (boxes.length) {
      const rec = window.__map
      rec.frames++
      if (rec.firstAt == null) rec.firstAt = performance.now()
      boxes.forEach((b, i) => {
        const fill = b.getAttribute('fill')
        if (rec.first[i] === undefined) rec.first[i] = fill
        else if (rec.first[i] !== fill) {
          rec.changed++
          rec.first[i] = fill
        }
      })
    }
    requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
}

async function open(fail, path, mapSvg, req) {
  const BOXES = mapSvg.split(',').map((sel) => `${sel.trim()} rect[data-box]`).join(', ')
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  const page = await ctx.newPage()
  await page.addInitScript(recorder, [mapSvg, req.re])
  let held = 0
  let drawnWhileHeld = false
  // The meeting counts the map is drawn from: the hold starts when they have arrived.
  let meetingCountsIn
  const meetingCounts = new Promise((r) => (meetingCountsIn = r))
  page.on('response', (res) => {
    if (new RegExp(req.counts).test(res.url())) meetingCountsIn()
  })
  await page.route(req.glob, async (route) => {
    held++
    await Promise.race([meetingCounts, sleep(60_000)])
    const from = Date.now()
    while (Date.now() - from < HOLD_MS) {
      if ((await page.locator(BOXES).count().catch(() => 0)) > 0) {
        drawnWhileHeld = true
        break
      }
      await sleep(200)
    }
    // Long enough for a map drawn too early to be painted before its colors change.
    if (drawnWhileHeld) await sleep(800)
    if (fail) return route.abort().catch(() => {})
    await route.continue().catch(() => {})
  })
  await page.goto(`${base}${path}`, { waitUntil: 'domcontentloaded' })
  const drawn = await page.waitForFunction((sel) => document.querySelector(sel)?.hasAttribute('data-grid-complete'), mapSvg, { timeout: 120_000 }).catch(() => null)
  // A moment more, so a late recoloring would be seen.
  await page.waitForTimeout(3000)
  const m = await page.evaluate(() => {
    const rec = window.__map
    const fills = new Set(rec.first)
    return { firstAt: rec.firstAt, countsAt: rec.countsAt, failedAt: rec.failedAt ?? null, boxes: rec.first.length, changed: rec.changed, frames: rec.frames, fills: fills.size }
  })
  await ctx.close()
  return { ...m, drawn: Boolean(drawn), held, drawnWhileHeld }
}

for (const [where, path, mapSvg, req] of PAGES) {
  {
    const m = await open(false, path, mapSvg, req)
    console.log(`      ${where}, counts held: first box at ${m.firstAt == null ? 'never' : Math.round(m.firstAt) + 'ms'}, counts arrived at ${m.countsAt == null ? 'never' : Math.round(m.countsAt) + 'ms'}; ${m.boxes} boxes in ${m.fills} fills over ${m.frames} frames; ${m.changed} changed fill`)
    check(`${where}: ` + 'the request for the speakers\' counts was made and held', m.held > 0, 'no such request: the check tested nothing')
    check(`${where}: ` + 'the map draws its boxes', m.drawn && m.boxes > 0, `drawn ${m.drawn}, ${m.boxes} boxes: is the app running at ${base}?`)
    check(`${where}: ` + 'no box is drawn while the speakers\' counts are held', !m.drawnWhileHeld, 'the map was drawn before its colors arrived')
    check(`${where}: ` + 'the first box is drawn after the speakers\' counts have arrived', m.firstAt != null && m.countsAt != null && m.firstAt >= m.countsAt, `first box at ${Math.round(m.firstAt ?? -1)}ms, counts at ${Math.round(m.countsAt ?? -1)}ms`)
    check(`${where}: ` + 'no box changes its fill after it is first drawn', m.boxes > 0 && m.changed === 0, `${m.changed} changes`)
  }
  {
    const m = await open(true, path, mapSvg, req)
    console.log(`      ${where}, counts fail: first box at ${m.firstAt == null ? 'never' : Math.round(m.firstAt) + 'ms'}, the request failed at ${m.failedAt == null ? 'never' : Math.round(m.failedAt) + 'ms'}; ${m.boxes} boxes in ${m.fills} fills; ${m.changed} changed fill`)
    check(`${where}: ` + 'with the counts failing, the map is still drawn', m.drawn && m.boxes > 0, `drawn ${m.drawn}, ${m.boxes} boxes`)
    check(`${where}: ` + 'with the counts failing, no box changes its fill after it is first drawn', m.boxes > 0 && m.changed === 0, `${m.changed} changes`)
  }
}

await browser.close()
console.log(`\n${checked} checked, ${failures} failed (${engine})`)
process.exit(failures ? 1 : 0)
