// #2431 frame strips (adapted from shoot-2420.cjs, same v4 state-map adapter built from real by_state rows):
// node tools/design-lab/shoot-2431.cjs <baseUrl> <atlasDir> [state] [topicSlug] [prefix]
// National squares -> state shapes -> back, about 10 frames over 1.5 s each way, at 1440 and 390.
// (was) #2420 frame strips
// National -> state -> back on the home page's data-centers map, about 10 frames over 1.5 s each way, at desktop (1440)
// and phone (390). The us-atlas files are read from <atlasDir> (the jsdelivr CDN is not reachable from every sandbox).
//
// The API is whatever the dev server proxies to. When that API has no v4 topic reading yet (the live one is older than main:
// `/topics/{id}/state-map` says `available: false`), the script answers that one request with a v4-shaped map built ONLY from
// the same server's real `/data-centers/positions` by_state rows (public_against_meetings and meetings per state), so the
// national map has colours to carry into the drill. No number is made up; the adapter only reshapes real rows. It is a
// screenshot aid and is never part of the served app.
const { chromium } = require('playwright')
const fs = require('node:fs')
const path = require('node:path')

const [base = 'http://127.0.0.1:5173', atlas, state = 'AL', topic = '', prefix = 'dc'] = process.argv.slice(2)
const out = path.join(__dirname, 'screens-2431')
fs.mkdirSync(out, { recursive: true })
const SIZES = { desktop: [1440, 900], phone: [390, 844] }
const FRAMES = 10
const SPAN_MS = 1500

async function liveStateMap(page) {
  const r = await page.request.get(`${base}/api/data-centers/positions`)
  const d = await r.json()
  return {
    topic_id: 100001,
    reading: 'v4',
    side: 'public',
    proposition: 'p1',
    propositions: [{ slug: 'p1', label: 'Approve the named data center project' }],
    available: true,
    by_state: (d.by_state ?? [])
      .filter((s) => (s.public_against_meetings ?? 0) > 0)
      .map((s) => ({
        state_code: s.state_code,
        state: null,
        meetings: s.meetings,
        lean_meetings: s.public_against_meetings,
        public_against_meetings: s.public_against_meetings,
        public_for_meetings: 0,
        no_side_meetings: 0,
        silent_meetings: 0,
        disagreement_meetings: 0,
        area_level: 'state',
        publishable: s.public_against_meetings >= 5,
        publish_reason: s.public_against_meetings >= 5 ? null : 'below_floor',
      })),
  }
}

async function strip(page, el, name, tag) {
  const t0 = Date.now()
  for (let i = 0; i < FRAMES; i++) {
    const due = t0 + (i * SPAN_MS) / (FRAMES - 1)
    const wait = due - Date.now()
    if (wait > 0) await page.waitForTimeout(wait)
    await el.screenshot({ path: path.join(out, `${prefix}-${name}-${tag}-${String(i).padStart(2, '0')}.png`) })
  }
}

;(async () => {
  const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : {})
  for (const [name, [w, h]] of Object.entries(SIZES)) {
    const page = await (await browser.newContext({ viewport: { width: w, height: h } })).newPage()
    if (atlas)
      await page.route('**/us-atlas@3/*.json', (route) => {
        const f = route.request().url().split('/').pop()
        route.fulfill({ status: 200, contentType: 'application/json', headers: { 'access-control-allow-origin': '*' }, body: fs.readFileSync(path.join(atlas, f)) })
      })
    const stateMap = await liveStateMap(page)
    await page.route('**/api/topics/100001/state-map*', (route) => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(stateMap) }))
    await page.goto(`${base}/${topic ? `?topic=${topic}` : ''}`, { waitUntil: 'networkidle', timeout: 120000 })
    await page.waitForSelector('svg[data-national-grid="ready"] rect[data-state]', { timeout: 60000 })
    await page.waitForTimeout(1500)
    const el = await page.$('.home-story-map')
    await el.scrollIntoViewIfNeeded()
    await el.screenshot({ path: path.join(out, `${prefix}-${name}-national.png`) })
    // In: hover to warm the state's data (as a reader's pointer does), click, and capture the flight.
    await page.hover(`svg[data-national-grid] rect[data-state="${state}"]`)
    await page.waitForTimeout(1200)
    await page.click(`svg[data-national-grid] rect[data-state="${state}"]`)
    // The pointer stays on the page's own gutter, so the card names the place and not what lies under the cursor.
    await page.mouse.move(2, 2)
    await strip(page, el, name, 'in')
    await page.waitForTimeout(800)
    await el.screenshot({ path: path.join(out, `${prefix}-${name}-${state.toLowerCase()}.png`) })
    // Back: the same flight out.
    await page.click('.map-drill-back')
    await strip(page, el, name, 'out')
    await page.close()
  }
  await browser.close()
})()
