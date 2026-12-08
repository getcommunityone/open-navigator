// #2433 / #2411 stills of the home state shape map, at 1440 and 390.
// node tools/design-lab/shoot-2433.cjs <baseUrl> <atlasDir> <outDirName> <url path> <prefix> [hover-selector-index]
// Reuses shoot-2431.cjs's atlas route interception and its v4 state-map adapter (built only from real
// /data-centers/positions by_state rows; a screenshot aid, never part of the served app).
const { chromium } = require('playwright')
const fs = require('node:fs')
const path = require('node:path')

const [base, atlas, outName, pathAndQuery, prefix] = process.argv.slice(2)
const out = path.join(__dirname, outName)
fs.mkdirSync(out, { recursive: true })
const SIZES = { desktop: [1440, 900], phone: [390, 844] }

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

;(async () => {
  const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : {})
  for (const [name, [w, h]] of Object.entries(SIZES)) {
    const page = await (await browser.newContext({ viewport: { width: w, height: h } })).newPage()
    await page.route('**/us-atlas@3/*.json', (route) => {
      const f = route.request().url().split('/').pop()
      route.fulfill({ status: 200, contentType: 'application/json', headers: { 'access-control-allow-origin': '*' }, body: fs.readFileSync(path.join(atlas, f)) })
    })
    const stateMap = await liveStateMap(page)
    await page.route('**/api/topics/100001/state-map*', (route) => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(stateMap) }))
    await page.goto(`${base}${pathAndQuery}`, { waitUntil: 'networkidle', timeout: 120000 })
    await page.waitForSelector('svg[data-map="county"]', { timeout: 60000 })
    await page.waitForTimeout(3500)
    const el = await page.$('.home-story-map')
    await el.scrollIntoViewIfNeeded()
    await page.mouse.move(2, 2)
    await el.screenshot({ path: path.join(out, `${prefix}-${name}.png`) })
    await page.close()
  }
  await browser.close()
})()
