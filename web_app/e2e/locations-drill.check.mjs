// The data center locations layer survives a move between the national map and a state (#2784).
//
// Before #2784 the national squares map and the drilled shape map cached the site list in two shapes under one key, so the
// map that loaded second drew nothing: no sites after clicking a state with Locations on, and no state circles after
// pressing National from a state. Three paths, each from a fresh page:
//   1. /  -> Data center locations -> click Texas: sites are drawn and the key lists them.
//   2. then "United States map": the national map draws its state circles and their key again.
//   3. /?state=AL&city=Tuscaloosa -> Data center locations -> National: the national map draws its state circles.
//   4. (#2563) /?state=TX&layer=sites -> click the biggest numbered circle: the street map opens on those sites; zoom
//      to street level and the sites' names show; "Back to Texas" returns to the county shapes. Then click a single
//      site: the street map opens on it at street zoom with its name beside the pin. A pin opens the site card (#2813)
//      and its building popup, which switches to the street map and closes on Esc (#2815).
// Runs at 1440x900. Exits 1 on a failure.
//
//   node e2e/locations-drill.check.mjs [--base http://localhost:5173] [--shots <dir>]
//
// Run by hand: no CI job runs the e2e checks. Needs the app and its API running.
import { chromium } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const shots = arg('shots', '')
const WAIT_MS = 30000

const browser = await chromium.launch()
let failed = false
const fail = (m) => { failed = true; console.error(`FAIL  ${m}`) }
const pass = (m) => console.log(`ok    ${m}`)

const legendText = (page) => page.evaluate(() => (document.querySelector('.home-story-map .chart-frame-legend')?.innerText ?? '').replace(/\s+/g, ' '))
// Waits until the map's key shows `pattern`, or times out; returns the last key text seen.
async function keyShows(page, pattern) {
  const t0 = Date.now()
  let last = ''
  while (Date.now() - t0 < WAIT_MS) {
    last = await legendText(page)
    if (pattern.test(last)) return { ok: true, last, ms: Date.now() - t0 }
    await page.waitForTimeout(500)
  }
  return { ok: false, last }
}
async function pickLocations(page) {
  const btn = page.locator('[aria-label="Show on the map"] button', { hasText: /location/i }).first()
  await btn.waitFor({ timeout: 90000 })
  await btn.click()
}
const shot = async (page, name) => shots && page.screenshot({ path: `${shots}/${name}.png` })
const SITES_KEY = /Data center site,/
const CIRCLES_KEY = /Circle and number: data center sites in the state/

async function fresh(path) {
  const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage()
  await page.goto(`${base}${path}`)
  return page
}

// 1 and 2: national -> Locations -> click Texas -> back.
{
  const page = await fresh('/')
  await pickLocations(page)
  const nat = await keyShows(page, CIRCLES_KEY)
  nat.ok ? pass('national map with Locations shows the state-circle key') : fail(`national map with Locations: key was "${nat.last}"`)
  await page.locator('[data-home-map] svg [data-state="TX"]').first().click({ force: true })
  await page.waitForURL(/map_state=TX/, { timeout: 10000 }).catch(() => {})
  const tx = await keyShows(page, SITES_KEY)
  await shot(page, 'locations-drill-1-texas')
  // The source credit under the map is drawn only when at least one site is.
  const credit = await page.locator('[data-shape-map="TX"] [data-site-credit]').count()
  tx.ok && credit > 0 ? pass(`click Texas: the drilled map draws its sites (key "${tx.last.slice(0, 70)}…")`) : fail(`click Texas with Locations on: no sites drawn (key "${tx.last}", site credit ${credit ? 'shown' : 'missing'})`)
  await page.getByText('United States map').first().click()
  // While the camera flies back, the shape map draws the country itself (the owner's blank-map screenshot, #2784): every
  // frame of it must already show the state circles' key, never plain states with no key.
  const blank = []
  for (let t = 0; t < 1500; t += 100) {
    const f = await page.evaluate(() => ({ shape: document.querySelector('[data-shape-map="national"]') != null, key: (document.querySelector('.home-story-map .chart-frame-legend')?.innerText ?? '').replace(/\s+/g, ' ') }))
    if (f.shape && !/Circle and number/.test(f.key)) blank.push(t)
    await page.waitForTimeout(100)
  }
  blank.length === 0 ? pass('flying back: the national shape map shows the state circles throughout') : fail(`flying back: the national shape map had no circles or key at ${blank.join(', ')} ms`)
  const back = await keyShows(page, CIRCLES_KEY)
  await shot(page, 'locations-drill-2-back')
  back.ok ? pass(`back to the United States map: state circles and their key (after ${back.ms} ms)`) : fail(`back to the national map: key was "${back.last}"`)
  await page.context().close()
}

// 3: a state page -> Locations -> National.
{
  const page = await fresh('/?state=AL&city=Tuscaloosa')
  await pickLocations(page)
  const al = await keyShows(page, SITES_KEY)
  al.ok ? pass('Tuscaloosa with Locations: Alabama sites drawn') : fail(`Tuscaloosa with Locations: key was "${al.last}"`)
  await page.getByRole('button', { name: /^National$/ }).first().click()
  const nat = await keyShows(page, CIRCLES_KEY)
  await shot(page, 'locations-drill-3-national')
  nat.ok ? pass(`press National: the national map draws its state circles (after ${nat.ms} ms)`) : fail(`press National from a state with Locations on: key was "${nat.last}"`)
  await page.context().close()
}

// 4: the street drill (#2563).
{
  const page = await fresh('/?state=TX&layer=sites')
  await page.waitForSelector('g[data-site-cluster]', { timeout: 90000 })
  const sizes = await page.$$eval('g[data-site-cluster]', (gs) => gs.map((g) => +g.getAttribute('data-site-cluster')))
  await page.locator(`g[data-site-cluster="${Math.max(...sizes)}"]`).first().click({ force: true })
  const opened = await page.waitForSelector('[data-site-street-map]', { timeout: WAIT_MS }).then(() => true, () => false)
  opened ? pass('click a numbered circle in Texas: the street map opens') : fail('click a numbered circle in Texas: no street map')
  if (opened) {
    for (let i = 0; i < 10; i++) {
      const z = +(await page.getAttribute('[data-site-street-map]', 'data-zoom'))
      if (z >= 14) break
      await page.locator('.leaflet-control-zoom-in').click()
      await page.waitForTimeout(700)
    }
    const labelsOn = await page.evaluate(() => document.querySelector('[data-site-street-map]')?.classList.contains('site-labels-on'))
    labelsOn ? pass('zoomed to street level: site names switch on') : fail('zoomed to street level: names stay off')
    await shot(page, 'locations-drill-4-street')
    await page.locator('[data-street-back]').click()
    const back = await page.waitForSelector('[data-site-street-map]', { state: 'detached', timeout: WAIT_MS }).then(() => true, () => false)
    back ? pass('"Back to Texas": the county shapes return') : fail('"Back to Texas": the street map stayed')
  }
  await page.locator('[data-shape-map="TX"] svg path[data-site]').first().click({ force: true })
  await page.waitForSelector('[data-site-street-map]', { timeout: WAIT_MS }).catch(() => {})
  await page.waitForTimeout(2000)
  const one = await page.evaluate(() => ({
    zoom: +(document.querySelector('[data-site-street-map]')?.getAttribute('data-zoom') ?? 0),
    names: [...document.querySelectorAll('.leaflet-tooltip.site-name-label')].filter((e) => getComputedStyle(e).display !== 'none').length,
  }))
  one.zoom >= 15 && one.names > 0 ? pass(`click a single site: street zoom ${one.zoom} with its name`) : fail(`click a single site: zoom ${one.zoom}, ${one.names} names shown`)
  await shot(page, 'locations-drill-4-site')
  // #2813: a pin on the street map opens the site card (not a popup).
  const pin = await page.locator('[data-street-drill] .site-diamond-icon').first().boundingBox()
  // #2886: teardrop pins, at least 28 x 36 px (a bigger target than the 32 px square of #2831).
  pin && pin.width >= 28 && pin.height >= 36 && pin.width * pin.height >= 32 * 32 ? pass(`street-drill pins are ${Math.round(pin.width)} x ${Math.round(pin.height)} px to hit`) : fail(`street-drill pin hit area ${pin && Math.round(pin.width)} x ${pin && Math.round(pin.height)} px`)
  await page.locator('[data-street-drill] .site-diamond-icon').first().click({ force: true })
  const card = await page.waitForSelector('[data-site-above]', { timeout: WAIT_MS }).then(() => true, () => false)
  const popup = await page.locator('[data-street-drill] .leaflet-popup').count()
  card && popup === 0 ? pass('click a pin on the street map: the site card opens, no popup') : fail(`click a pin: card ${card}, popups ${popup}`)
  // #2815: "See the building" opens the large popup; it switches to the street map and closes on Esc.
  // #2831: the popup opens by itself for any site, matched building or not, and the pins are big enough to hit.
  const dlg = await page.waitForSelector('[data-site-building-dialog]', { timeout: WAIT_MS }).then(() => true, () => false)
  if (dlg) {
    await page.locator('[data-building-view="street"]').click()
    const street = await page.locator('[data-building-view="street"][aria-pressed="true"]').count()
    await shot(page, 'locations-drill-5-building')
    await page.keyboard.press('Escape')
    const gone = await page.waitForSelector('[data-site-building-dialog]', { state: 'detached', timeout: 5000 }).then(() => true, () => false)
    street && gone ? pass('the building popup opens, switches to the street map and closes on Esc') : fail(`building popup: street ${street}, closed ${gone}`)
  } else fail('the building popup did not open')
  await page.context().close()
}

await browser.close()
if (failed) process.exit(1)
console.log('all locations drill checks passed')
