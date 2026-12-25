// The header's Your Town | National switch at phone width (#1301, #5205): always in the header, each half opens its own page.
//
//   node e2e/phone-place-header.check.mjs [--base http://localhost:5173] [--shots <dir>]
//
// The saved town is written to localStorage (as the picker does). Exits 1 on any failure.
import { chromium, devices } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const shots = arg('shots', null)
let failures = 0
const ok = (cond, msg) => {
  console.log(`  ${cond ? 'ok  ' : 'FAIL'} ${msg}`)
  if (!cond) failures++
}
const half = (page, side) => page.locator(`[data-testid="header-place-toggle"] [data-side="${side}"]`)
const lit = async (page, side) => (await half(page, side).getAttribute('aria-current')) === 'true'
const browser = await chromium.launch()

const fresh = await (await browser.newContext({ ...devices['iPhone SE'], reducedMotion: 'reduce' })).newPage()
await fresh.goto(`${base}/`, { waitUntil: 'domcontentloaded', timeout: 60_000 })
await half(fresh, 'national').waitFor()
ok((await half(fresh, 'place').innerText()).includes('Your Town') && (await lit(fresh, 'national')), 'with no town: both halves show and National is lit')
ok((await half(fresh, 'change').count()) === 0, 'and there is no town to change')
await half(fresh, 'place').click()
await fresh.getByTestId('pick-your-town').waitFor()
ok(true, 'Your Town asks which town')
ok(await fresh.evaluate(() => document.querySelector('.site-header').scrollWidth <= window.innerWidth + 1), 'the header fits a 320px phone')

const ctx = await browser.newContext({ ...devices['iPhone 13'], reducedMotion: 'reduce' })
await ctx.addInitScript(() => localStorage.setItem('user_location', JSON.stringify({ state: 'AL', city: 'Tuscaloosa' })))
const page = await ctx.newPage()
await page.goto(`${base}/search`, { waitUntil: 'domcontentloaded', timeout: 60_000 })
await half(page, 'national').waitFor()
ok(await lit(page, 'national'), 'a national search lights National')
await half(page, 'national').click()
await page.waitForURL((u) => u.pathname === '/stories')
ok(true, 'National opens every topic')
await half(page, 'place').click()
await page.waitForURL((u) => u.pathname.startsWith('/jurisdiction/'))
ok(await lit(page, 'place'), 'Your Town opens the saved town and lights up')
await half(page, 'change').click()
ok(await page.locator('[role="dialog"]').first().isVisible(), '\u25be opens the place picker')
if (shots) await page.screenshot({ path: `${shots}/phone-place.png` })
await browser.close()
console.log(failures ? `\n${failures} check(s) failed.` : '\nall ok')
process.exit(failures ? 1 : 0)
