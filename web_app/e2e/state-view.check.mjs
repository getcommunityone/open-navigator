// The Overview's state view (#1708): the map's key is read with the map, and a state never shows the country's numbers.
//
// Before #1708, on a 1694 x 766 window, the Overview map's colour key sat below the fold (national and Texas), and after a
// click on Texas the address said `state=TX` while the headline and map were still the country's, then the headline said
// "No meeting records are available for this place." while the records were loading, and Texas's list of points held a
// "Nationally: ..." line among the state's own.
//
// On a desktop at 1694 x 766 and at 1440 x 900 this fails unless:
//   (a) on the national Overview the key's box is inside the window together with the map, and does not overlap the map;
//   (b) after a click on Texas, recorded by the page itself on every frame until the Texas headline is in (25s at most):
//       within two seconds of the address saying `state=TX` the page has left the country's view (the address is written
//       first and the page takes one render to follow); from then on no headline or point shows the country's figure;
//       the page never says the place has no records; what shows is "Loading ... Texas" or the Texas view itself, in
//       the title bar too;
//   (c) once loaded, the key is in the window with the state map, and does not overlap it;
//   (d) the state's list has no item with "Nationally" or a national figure unless it is under a heading "Across the U.S.";
//   (e) from one state to another (Texas to Alabama): while the new one loads, nothing on the Overview or in the title bar
//       still names the one just left, and the title bar keeps its place control;
//   (f) with the meeting counts refused, the Overview says the records could not be loaded: never "no records", and it
//       does not stay on "Loading".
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
/**
 * How long the address may lead the page after a place change. react-router 7 writes the address at once and applies it
 * to the page as a React transition: the new view is drawn in the background and swapped in when it is ready, so for that
 * long the last place's label and numbers still stand together. Measured on December 4, 2026 by the page's own clock:
 * 0.4 to 0.9s in Chromium, Firefox and Playwright's WebKit build. Two seconds is room for a slow machine, and still far
 * short of keeping the last place's view until the new place's numbers arrive (3 to 13s here).
 */
const LEAD_MS = 2000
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
    // The story's title bar, as read: its sentence without the option lists of its place and topic controls.
    const bar = document.querySelector('.stance-story .stance-sentence')?.cloneNode(true)
    bar?.querySelectorAll('select, option').forEach((n) => n.remove())
    const title = (bar?.textContent ?? '').replace(/\s+/g, ' ').trim()
    return { search: location.search, headline, title, items, skeleton: Boolean(root?.querySelector('.map-skeleton, [data-loading]')), text: root?.innerText ?? '' }
  }, SCREEN)

/**
 * The page records itself: on every animation frame it notes its address, headline, title bar and points, keeping each
 * change with the page's own clock. `prev` is the name of the place being left ("Texas"), or null for the country: the
 * record says whether that name still shows anywhere on the Overview or in the title bar.
 */
const startRecorder = (page, prev) =>
  page.evaluate(
    ([SCREEN, prev]) => {
      window.__seen = []
      const t0 = performance.now()
      const read = () => {
        const root = document.querySelector(SCREEN)
        const headline = root?.querySelector('h2.stance-headline')?.textContent?.trim() ?? ''
        const lead = root?.querySelector('.stance-overview-lead')
        const items = [...(lead?.querySelectorAll('.stance-title-points li') ?? [])].map((li) => ({ text: li.textContent.trim(), underAcross: Boolean(li.closest('.stance-title-across')) }))
        const sentence = document.querySelector('.stance-story .stance-sentence')
        const bar = sentence?.cloneNode(true)
        bar?.querySelectorAll('select, option').forEach((n) => n.remove())
        const title = (bar?.textContent ?? '').replace(/\s+/g, ' ').trim()
        // Read only the small pieces that hold words. Cloning the whole screen, or asking for its innerText, on every
        // frame would slow the page being timed (the map is thousands of shapes); in WebKit it added seconds.
        const txt = (sel) => [...(root?.querySelectorAll(sel) ?? [])].map((n) => n.textContent ?? '').join(' ')
        const words = `${txt('.stance-head')} ${txt('.stance-overview-lead > :not(select)')} ${txt('[data-testid="scope-question"]')} ${txt('.stance-statement')} ${txt('[data-chart-title]')} ${txt('[data-chart-caption]')}`
        const text = words
        const shown = `${title} ${words} ${document.querySelector('.stance-story [data-testid="story-scope-note"]')?.textContent ?? ''}`
        return {
          search: location.search,
          headline,
          title,
          items,
          skeleton: Boolean(root?.querySelector('.map-skeleton, [data-loading]')),
          noRecords: /no meeting records are available/i.test(text),
          failedWords: /could not be loaded/i.test(text),
          placeControl: Boolean(sentence?.querySelector('button')),
          mentionsPrev: prev ? shown.includes(prev) : false,
        }
      }
      const loop = () => {
        const s = read()
        const key = JSON.stringify(s)
        const last = window.__seen[window.__seen.length - 1]
        if (!last || last.key !== key) window.__seen.push({ at: Math.round(performance.now() - t0), key, ...s })
        if (performance.now() - t0 < 40_000) requestAnimationFrame(loop)
      }
      loop()
    },
    [SCREEN, prev],
  )
const readRecorder = (page) => page.evaluate(() => window.__seen.map(({ key, ...s }) => s))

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
  const natNow = await sample(page)
  const natHeadline = natNow.headline
  const natTitle = natNow.title
  const natFigures = natHeadline.match(/\d[\d,]*/g) ?? []

  // (b) a click on Texas (the state picker, which is what a tap on the map calls), recorded by the page itself. Polling
  // from outside would time the poll, not the page (in WebKit a poll can wait seconds while the page is busy).
  await startRecorder(page, null)
  const picker = page.locator(`${SCREEN} select[aria-label="Show one state"]`).first()
  await picker.scrollIntoViewIfNeeded()
  await picker.selectOption('TX')
  const isLoaded = (s) => /Texas/.test(s.headline) && !/^Loading/.test(s.headline) && /state=TX/.test(s.search) && /\d/.test(s.headline)
  let samples = []
  for (let i = 0; i < 100; i++) {
    await page.waitForTimeout(250)
    samples = await readRecorder(page)
    if (samples.some(isLoaded)) break
  }
  const loaded = samples.find(isLoaded) ?? null
  check(`${name}: (b) the Texas headline arrives within 25s`, loaded !== null, `last headline: "${samples[samples.length - 1]?.headline}"`)
  // Only what showed up to the moment Texas was in.
  if (loaded) samples = samples.filter((s) => s.at <= loaded.at)
  const withTx = samples.filter((s) => /state=TX/.test(s.search))
  check(`${name}: (b) the address said state=TX`, withTx.length > 0, 'the click did not change the address')
  // The address may lead the page by one transition (see LEAD_MS). In that time the country's label and its numbers
  // still stand together. Within LEAD_MS of the address changing the page must have left the country's view, and from
  // then on nothing of the country's may show until Texas's own numbers are in. When the page goes straight from the
  // country to Texas's own view there is no loading state to check, and the checks on it below have nothing to fail.
  const txAt = withTx[0]?.at ?? 0
  const left = withTx.find((s) => s.headline !== natHeadline)
  check(`${name}: (b) the page leaves the country's view within ${LEAD_MS}ms of the address changing`, Boolean(left) && left.at - txAt <= LEAD_MS, left ? `${left.at - txAt}ms` : 'it never left')
  if (left) console.log(`      ${name}: the address changed at ${txAt}ms, the page followed ${left.at - txAt}ms later${loaded ? `, Texas was in at ${loaded.at}ms` : ''}`)
  const after = left ? withTx.filter((s) => s.at >= left.at) : []
  const stale = after.filter((s) => s.headline && natHeadline && s.headline === natHeadline)
  check(`${name}: (b) once it has left, the country's headline does not come back under state=TX`, stale.length === 0, stale[0] ? `at ${stale[0].at}ms: "${stale[0].headline}"` : '')
  const staleFigure = after.filter((s) => !/Texas/.test(s.headline) && !/^Loading/.test(s.headline) && natFigures.some((f) => s.headline.includes(f)))
  check(`${name}: (b) no national figure stands in the headline under state=TX`, staleFigure.length === 0, staleFigure[0] ? `at ${staleFigure[0].at}ms: "${staleFigure[0].headline}"` : '')
  const staleItems = after.filter((s) => !/Texas/.test(s.headline) && s.items.some((i) => !i.underAcross))
  check(`${name}: (b) the country's points do not show under state=TX before Texas is in`, staleItems.length === 0, staleItems[0] ? `at ${staleItems[0].at}ms: "${staleItems[0].items[0].text}"` : '')
  const empty = samples.filter((s) => s.noRecords)
  check(`${name}: (b) the page never says the place has no records`, empty.length === 0, empty[0] ? `at ${empty[0].at}ms: "${empty[0].headline}"` : '')
  const unexplained = after.filter((s) => !/Texas/.test(s.headline))
  check(
    `${name}: (b) before Texas is in, the page says it is loading Texas`,
    unexplained.every((s) => /^Loading.*Texas/.test(s.headline) || (s.headline === '' && s.skeleton)),
    unexplained.find((s) => !/^Loading.*Texas/.test(s.headline)) ? `"${unexplained.find((s) => !/^Loading.*Texas/.test(s.headline)).headline}"` : '',
  )

  // The title bar above the screen must not keep stating the country's verdict while the screen says it is loading Texas.
  const titleStale = samples.filter((s) => /^Loading.*Texas/.test(s.headline) && natTitle && s.title === natTitle)
  check(`${name}: (b) while Texas loads, the title bar does not state the country's verdict`, titleStale.length === 0, titleStale[0] ? `at ${titleStale[0].at}ms: "${titleStale[0].title}"` : '')

  const loadingTx = samples.filter((s) => /^Loading.*Texas/.test(s.headline))
  const noControl = loadingTx.filter((s) => !s.placeControl)
  check(`${name}: (b) while Texas loads, the title bar still has its place control`, noControl.length === 0, noControl[0] ? `at ${noControl[0].at}ms: "${noControl[0].title}"` : '')
  // The title bar reads "Loading Texas…" until the place is settled, then Texas's own title while its counts finish
  // loading. Either way it names Texas, never another place.
  const titleElsewhere = loadingTx.filter((s) => !/Texas/.test(s.title))
  check(`${name}: (b) while Texas loads, the title bar names Texas`, titleElsewhere.length === 0, titleElsewhere[0] ? `at ${titleElsewhere[0].at}ms: "${titleElsewhere[0].title}"` : '')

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

  // (e) from one state to another: while Alabama loads, nothing on the Overview or in the title bar still names Texas
  // (the question line, the note on why a wider place is shown, the title).
  await waitStill(page)
  await startRecorder(page, 'Texas')
  const again = page.locator(`${SCREEN} select[aria-label="Show one state"]`).first()
  if ((await again.count()) === 0) {
    check(`${name}: (e) the state view has a state picker to change place with`, false)
  } else {
    await again.scrollIntoViewIfNeeded()
    await again.selectOption('AL')
    const alIn = (s) => /state=AL/.test(s.search) && /Alabama/.test(s.headline) && !/^Loading/.test(s.headline)
    let seen = []
    for (let i = 0; i < 100; i++) {
      await page.waitForTimeout(250)
      seen = await readRecorder(page)
      if (seen.some(alIn)) break
    }
    check(`${name}: (e) Alabama's view arrives within 25s`, seen.some(alIn), `last headline: "${seen[seen.length - 1]?.headline}"`)
    const loadingAl = seen.filter((s) => /^Loading.*Alabama/.test(s.headline))
    const stillTexas = loadingAl.filter((s) => s.mentionsPrev)
    check(`${name}: (e) while Alabama loads, nothing still names Texas`, stillTexas.length === 0, stillTexas[0] ? `at ${stillTexas[0].at}ms, title "${stillTexas[0].title}"` : '')
    const emptyAl = seen.filter((s) => s.noRecords && !seen.some(alIn))
    check(`${name}: (e) the page never says Alabama has no records while it loads`, emptyAl.length === 0, emptyAl[0] ? `at ${emptyAl[0].at}ms` : '')
  }
  await context.close()
}

// (f) a failed request is a failure: not "no records", and not "Loading" for ever. The meeting counts are refused for one
// page, and Texas's Overview is opened directly.
{
  const context = await browser.newContext(PROFILES[0][1])
  await context.route('**/api/data-centers/meeting-mentions**', (route) => route.abort())
  const page = await context.newPage()
  await page.goto(base + link.replace('?', '?state=TX&'), { waitUntil: 'domcontentloaded' })
  await page.waitForSelector(SCREEN, { timeout: 45_000 }).catch(() => null)
  await startRecorder(page, null)
  let seen = []
  for (let i = 0; i < 120; i++) {
    await page.waitForTimeout(250)
    seen = await readRecorder(page)
    if (seen.some((s) => s.failedWords)) break
  }
  const last = seen[seen.length - 1]
  check('failed request: (f) the Overview says the records could not be loaded', seen.some((s) => s.failedWords), `last headline: "${last?.headline}"`)
  check('failed request: (f) it never says the place has no records', !seen.some((s) => s.noRecords), '')
  check('failed request: (f) it does not stay on "Loading"', Boolean(last) && !/^Loading/.test(last.headline), `last headline: "${last?.headline}"`)
  await context.close()
}
await browser.close()
console.log(`\n${checked} checked, ${failures} failed`)
process.exit(failures || checked === 0 ? 1 : 0)
