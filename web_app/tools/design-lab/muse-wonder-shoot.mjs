// Four scored screenshots of the Muse Wonder search page (#2116): node tools/design-lab/muse-wonder-shoot.mjs <outDir> [baseUrl]
// Waits for the stance map to draw. ATLAS_DIR / CENSUS_ORIGIN serve the public map and Census files where a sandbox cannot reach them.
/* global process, Buffer */
import { chromium } from 'playwright'
const out = process.argv[2] || '.'
const base = process.argv[3] || 'http://localhost:5179'
const views = [
  ['1-desktop-national', '/design-lab/muse-wonder/search', 1440, 900],
  ['2-desktop-scoped', '/design-lab/muse-wonder/search?state=AL&city=Tuscaloosa', 1440, 900],
  ['3-phone-national', '/design-lab/muse-wonder/search', 390, 844],
  ['4-phone-scoped', '/design-lab/muse-wonder/search?state=AL&city=Tuscaloosa', 390, 844],
]
const exe = process.env.PW_CHROMIUM || undefined
const browser = await chromium.launch(exe ? { executablePath: exe } : {})
for (const [name, path, w, h] of views) {
  const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: w < 500 ? 2 : 1, isMobile: w < 500, hasTouch: w < 500 })
  const errs = []
  // Census files are deployed with the site, not kept in git: a local dev server reads them from CENSUS_ORIGIN.
  if (process.env.CENSUS_ORIGIN) {
    await page.route('**/data/census-map/**', async (route) => {
      const u = new URL(route.request().url())
      const res = await fetch(process.env.CENSUS_ORIGIN + u.pathname)
      route.fulfill({ status: res.status, body: Buffer.from(await res.arrayBuffer()), contentType: res.headers.get('content-type') || 'application/json' })
    })
  }
  // A sandbox that can't reach the CDN gets the same public us-atlas file from a local copy (ATLAS_DIR).
  if (process.env.ATLAS_DIR) {
    await page.route('**/cdn.jsdelivr.net/npm/us-atlas@3/**', (route) => {
      const file = route.request().url().split('/').pop()
      route.fulfill({ path: `${process.env.ATLAS_DIR}/${file}`, contentType: 'application/json' })
    })
  }
  page.on('pageerror', (e) => errs.push(String(e)))
  await page.goto(base + path, { waitUntil: 'networkidle', timeout: 90000 }).catch(() => {})
  await page.waitForFunction(() => document.querySelectorAll('svg rect[data-box], svg [data-box]').length > 200, null, { timeout: 30000 }).catch(() => errs.push('map boxes not drawn'))
  await page.waitForFunction(() => !document.querySelector('.mw-skel'), null, { timeout: 30000 }).catch(() => errs.push('skeleton still showing'))
  await page.waitForTimeout(1500)
  const sw = await page.evaluate(() => document.documentElement.scrollWidth)
  await page.screenshot({ path: `${out}/${name}.png`, fullPage: true })
  console.log(name, 'scrollWidth', sw, errs.length ? errs.join(' | ') : 'ok')
  await page.close()
}
await browser.close()
