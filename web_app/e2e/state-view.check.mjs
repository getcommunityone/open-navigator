// The Overview's state view (#1708): the map's key is read with the map, and a state never shows the country's numbers.
//
// Before #1708, on a 1694 x 766 window, the Overview map's colour key sat below the fold (national and Texas), and after a
// click on Texas the address said `state=TX` while the headline and map were still the country's, then the headline said
// "No meeting records are available for this place." while the records were loading, and Texas's list of points held a
// "Nationally: ..." line among the state's own.
//
// On a desktop at 1694 x 766 and at 1440 x 900 this fails unless:
//   (a) on the national Overview the key's box is inside the window together with the map, and does not overlap the map;
//   (b) after a click on Texas, sampled every 150ms until the Texas headline is in (10s at most): at no sample does the
//       address say `state=TX` while the headline or the points still show the country's figure, and at no sample does the
//       page say the place has no records; what shows is "Loading ... Texas" or the Texas view itself;
//   (c) once loaded, the key is in the window with the state map, and does not overlap it;
//   (d) the state's list has no item with "Nationally" or a national figure unless it is under a heading "Across the U.S.".
//
//   node e2e/state-view.check.mjs [--base http://localhost:5173] [--link "/stories/data-centers?screen=overview"]
//                                 [--browser chromium|firefox|webkit]
//
// Run by hand: no CI job runs the e2e checks. Exits 1 on a failure. Needs the app (and its API) running; it reads the
// page, it changes nothing.
import { chromium, firefox, webkit } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const link = arg('link', '/stories/data-centers?screen=overview')
const engine = arg('browser', 'chromium')

const PROFILES = [
  ['desktop 1694x766', { viewport: { width: 1694, height: 766 } }],
  ['desktop 1440x900', { viewport: { width: 1440, height: 900 } }],
]
const SCREEN = '[data-screen="overview"]'

// Software GL: on some machines (WSL after a restart) headless Chromium produces no frames with the default GPU path.
const browser = engine === 'firefox' ? await firefox.launch() : engine === 'webkit' ? await webkit.launch() : await chromium.launch({ args: ['--use-gl=swiftshader', '--disable-gpu', '--disable-software-rasterizer'] })
let failures = 0
let checked = 0
const check = (label, ok, detail) => {
  checked++
  if (!ok) failures++
  console.log(`${ok ? 'ok   ' : 'FAIL '} ${label}${ok || !detail ? '' : `: ${detail}`}`)
}

/** Wait until the page has stopped moving: the scroll position and the map's box the same for a second. */
const waitStill = async (page) => {
  let last = ''
  let still = 0
  for (let i = 0; i < 60 && still < 4; i++) {
    await page.waitForTimeout(250)
    const sig = await page.evaluate((SCREEN) => {
      const box = (e) => (e ? Object.values(e.getBoundingClientRect().toJSON()).map((v) => Math.round(v)).join(',') : '')
      return [Math.round(window.scrollY), box(document.querySelector(`${SCREEN} svg[data-map]`)), box(document.querySelector(`${SCREEN} [data-chart-legend]`))].join('|')
    }, SCREEN)
    still = sig === last ? still + 1 : 0
    last = sig
  }
  await page.waitForTimeout(500)
}

/** The map and its key as the reader has them. Nulls when one is not drawn. */
const readMapKey = (page) =>
  page.evaluate((SCREEN) => {
    const root = document.querySelector(SCREEN)
    const map = root?.querySelector('svg[data-map]')
    const key = root?.querySelector('[data-chart-legend]')
    const r = (e) => {
      const b = e.getBoundingClientRect()
      return { top: Math.round(b.top), bottom: Math.round(b.bottom), left: Math.round(b.left), right: Math.round(b.right) }
    }
    return { vh: window.innerHeight, map: map ? r(map) : null, key: key ? r(key) : null }
  }, SCREEN)

const overlaps = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom
const describeBox = (b) => (b ? `${b.top}..${b.bottom}` : 'none')

/** One sample of what the page says while the address says Texas. */
const sample = (page) =>
  page.evaluate((SCREEN) => {
    const root = document.querySelector(SCREEN)
    const headline = root?.querySelector('h2.stance-headline')?.textContent?.trim() ?? ''
    const lead = root?.querySelector('.stance-overview-lead')
    const items = [...(lead?.querySelectorAll('.stance-title-points li') ?? [])].map((li) => ({
      text: li.textContent.trim(),
      underAcross: Boolean(li.closest('.stance-title-across')),
    }))
    return { search: location.search, headline, items, skeleton: Boolean(root?.querySelector('.map-skeleton')), text: root?.innerText ?? '' }
  }, SCREEN)

for (const [name, profile] of PROFILES) {
  const context = await browser.newContext(profile)
  const page = await context.newPage()
  await page.goto(base + link, { waitUntil: 'domcontentloaded' })
  try {
    await page.waitForSelector(`${SCREEN} svg[data-map="national"]`, { timeout: 45_000 })
  } catch {
    check(`${name}: the national Overview draws its map`, false, 'no map: is the app running at ' + base + ' with its API?')
    await context.close()
    continue
  }
  await waitStill(page)

  // (a) national: the key is in the window with the map, and clear of it.
  const nat = await readMapKey(page)
  check(`${name}: (a) the national map and its key are drawn`, Boolean(nat.map && nat.key), `map ${describeBox(nat.map)}, key ${describeBox(nat.key)}`)
  if (nat.map && nat.key) {
    check(`${name}: (a) the national key is in the window (${nat.vh}px) with the map`, nat.key.top >= 0 && nat.key.bottom <= nat.vh && nat.map.bottom > 0 && nat.map.top < nat.vh, `window ${nat.vh}, map ${describeBox(nat.map)}, key ${describeBox(nat.key)}`)
    check(`${name}: (a) the national key does not cover the map`, !overlaps(nat.key, nat.map), `map ${describeBox(nat.map)}, key ${describeBox(nat.key)}`)
  }
  const natHeadline = (await sample(page)).headline
  const natFigures = natHeadline.match(/\d[\d,]*/g) ?? []

  // (b) a click on Texas (the state picker, which is what a tap on the map calls), sampled until Texas's headline is in.
  const picker = page.locator(`${SCREEN} select[aria-label="Show one state"]`).first()
  await picker.scrollIntoViewIfNeeded()
  await picker.selectOption('TX')
  const samples = []
  const t0 = Date.now()
  let loadedAt = null
  while (Date.now() - t0 < 10_000) {
    const s = await sample(page)
    samples.push({ at: Date.now() - t0, ...s })
    if (/Texas/.test(s.headline) && !/^Loading/.test(s.headline) && /state=TX/.test(s.search) && /\d/.test(s.headline)) {
      loadedAt = Date.now() - t0
      break
    }
    await page.waitForTimeout(150)
  }
  check(`${name}: (b) the Texas headline arrives within 10s`, loadedAt !== null, `last headline: "${samples[samples.length - 1]?.headline}"`)
  const withTx = samples.filter((s) => /state=TX/.test(s.search))
  check(`${name}: (b) the address said state=TX in the samples`, withTx.length > 0, 'the click did not change the address')
  // The country's headline is the one thing that must not stand under the state's address.
  const stale = withTx.filter((s) => s.headline && natHeadline && s.headline === natHeadline)
  check(`${name}: (b) no sample shows the country's headline under state=TX`, stale.length === 0, stale[0] ? `at ${stale[0].at}ms: "${stale[0].headline}"` : '')
  const staleFigure = withTx.filter((s) => !/Texas/.test(s.headline) && !/^Loading/.test(s.headline) && natFigures.some((f) => s.headline.includes(f)))
  check(`${name}: (b) no sample shows a national figure in the headline under state=TX`, staleFigure.length === 0, staleFigure[0] ? `at ${staleFigure[0].at}ms: "${staleFigure[0].headline}"` : '')
  const staleItems = withTx.filter((s) => !/Texas/.test(s.headline) && s.items.some((i) => !i.underAcross))
  check(`${name}: (b) no sample shows the country's points under state=TX before Texas is in`, staleItems.length === 0, staleItems[0] ? `at ${staleItems[0].at}ms: "${staleItems[0].items[0].text}"` : '')
  const empty = samples.filter((s) => /no meeting records are available/i.test(s.text))
  check(`${name}: (b) no sample says the place has no records`, empty.length === 0, empty[0] ? `at ${empty[0].at}ms: "${empty[0].headline}"` : '')
  const unexplained = withTx.filter((s) => !/Texas/.test(s.headline))
  check(
    `${name}: (b) before Texas is in, the page says it is loading Texas`,
    unexplained.every((s) => /^Loading.*Texas/.test(s.headline) || (s.headline === '' && s.skeleton)),
    unexplained.find((s) => !/^Loading.*Texas/.test(s.headline)) ? `"${unexplained.find((s) => !/^Loading.*Texas/.test(s.headline)).headline}"` : '',
  )

  // (c) Texas is in: the key is in the window with the state map.
  await page.waitForSelector(`${SCREEN} svg[data-map="county"]`, { timeout: 30_000 }).catch(() => null)
  await waitStill(page)
  const tx = await readMapKey(page)
  check(`${name}: (c) the state map and its key are drawn`, Boolean(tx.map && tx.key), `map ${describeBox(tx.map)}, key ${describeBox(tx.key)}`)
  if (tx.map && tx.key) {
    check(`${name}: (c) the state key is in the window (${tx.vh}px) with the map`, tx.key.top >= 0 && tx.key.bottom <= tx.vh && tx.map.bottom > 0 && tx.map.top < tx.vh, `window ${tx.vh}, map ${describeBox(tx.map)}, key ${describeBox(tx.key)}`)
    check(`${name}: (c) the state key does not cover the map`, !overlaps(tx.key, tx.map), `map ${describeBox(tx.map)}, key ${describeBox(tx.key)}`)
  }

  // (d) the state's list holds only the state's numbers.
  const fin = await sample(page)
  const own = fin.items.filter((i) => !i.underAcross)
  const bad = own.filter((i) => /nationally|across \d+ states|across the u\.?s\.?/i.test(i.text))
  check(`${name}: (d) the state's own list has no national item`, bad.length === 0, bad[0] ? `"${bad[0].text}"` : '')
  const across = fin.items.filter((i) => i.underAcross)
  if (across.length > 0) {
    const heading = await page.evaluate((SCREEN) => document.querySelector(`${SCREEN} .stance-title-across-h`)?.textContent?.trim() ?? '', SCREEN)
    check(`${name}: (d) national points sit under "Across the U.S."`, heading === 'Across the U.S.', `heading "${heading}"`)
  }
  await context.close()
}
await browser.close()
console.log(`\n${checked} checked, ${failures} failed`)
process.exit(failures || checked === 0 ? 1 : 0)
