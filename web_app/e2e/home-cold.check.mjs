// Home cold-load check (#1886, from #1877): a first, national visit to the home page never shows a card that failed or a
// card that is empty while its data exists in a wider window. It opens `/` in a fresh browser context (no cache, no
// scope), waits for the cards to settle (no `aria-busy` placeholders left), then reads the page text and
//   - fails on any "could not be loaded" line (a card whose request failed after its one retry),
//   - fails on "No <lens> activity …" or "No money flows traced …" when that lens has cards at `window=all` in the API.
//
//   node e2e/home-cold.check.mjs [--base http://localhost:5173] [--settle 90]
//
// Exits 1 on a failure. Needs the app (and its API) running; it reads the page, it changes nothing.
import { chromium } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const settleSeconds = Number(arg('settle', '90'))

// The visible lens names and the ids /api/lenses uses for them.
const LENS_IDS = { 'Disputed decisions': 'contested', 'Meetings worth a closer look': 'flags', 'Government spending': 'money' }

let failures = 0
const fail = (m) => {
  failures++
  console.log(`  FAIL ${m}`)
}

/** Cards the API has for a lens over all time, nationally (0 when the request fails: then the page can't be blamed). */
async function cardsAtAllTime(page, lensId) {
  return page.evaluate(async (id) => {
    try {
      const r = await fetch('/api/lenses?window=all')
      if (!r.ok) return 0
      const d = await r.json()
      const l = (d.lenses || []).find((x) => x.id === id)
      return l && !l.placeholder ? l.cards.length : 0
    } catch {
      return 0
    }
  }, lensId)
}

const browser = await chromium.launch({ args: ['--use-gl=swiftshader', '--disable-gpu', '--disable-software-rasterizer'] })
const context = await browser.newContext({ viewport: { width: 1280, height: 900 } })
const page = await context.newPage()
await page.goto(base + '/', { waitUntil: 'networkidle', timeout: 120_000 })

// Settle: loading placeholders are `aria-busy="true"`; wait until none is left (or give up and read what is there).
const deadline = Date.now() + settleSeconds * 1000
while (Date.now() < deadline) {
  const busy = await page.$$eval('[aria-busy="true"]', (els) => els.length)
  if (busy === 0) break
  await page.waitForTimeout(2000)
}
await page.waitForTimeout(1000)

const lines = await page.evaluate(() =>
  document.body.innerText.split('\n').map((s) => s.trim()).filter(Boolean),
)
console.log(`home (cold, national): ${lines.length} lines read`)

for (const line of lines) {
  if (/could not be loaded/i.test(line)) fail(`a card failed: "${line}"`)
}
for (const line of lines) {
  const m = line.match(/^No (.+?) activity\b/)
  const lensName = m ? m[1] : /^No money flows traced/.test(line) ? 'Government spending' : null
  if (!lensName) continue
  const id = LENS_IDS[lensName]
  if (!id) continue
  const n = await cardsAtAllTime(page, id)
  if (n > 0) fail(`"${line}" but /api/lenses?window=all has ${n} ${lensName} card(s)`)
  else console.log(`  ok: "${line}" (no ${lensName} cards in any window)`)
}

await browser.close()
if (failures) {
  console.log(`\n${failures} failure(s)`)
  process.exit(1)
}
console.log('home cold load: no failed or falsely empty card')
