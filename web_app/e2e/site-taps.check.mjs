// Site taps on the Over time map (#1699): a tap near a site opens its record in view, and a tap on several asks which.
//
// A site is a dot about 3px wide on a phone, and some are outlines only, so a finger rarely lands on one. Before #1699 a
// tap that missed a dot by a pixel did nothing, a tap on a cluster opened whichever dot was on top, and the record was
// drawn half a screen below the map.
//
// On two phone profiles (touch) and a desktop (mouse) this opens a state's Over time screen and fails unless:
//   - a tap a few px (5 where there is room) away from a site standing alone opens that site's record: in the window, on
//     top, with focus in it, and with a "Source:" line whose link, when there is one, says which site it opens;
//   - where the site has 23px to itself, a tap 10px away still opens it (the 24px target);
//   - Escape closes the record and the story stays open;
//   - a tap on the densest cluster opens a list of the sites there (two or more, the count in its heading), in the
//     window, each row tall enough to tap (44px on touch, 24px with a mouse);
//   - choosing the second row opens that site's record, by name, in the window with focus in it.
//
//   node e2e/site-taps.check.mjs [--base http://localhost:5173] [--link "/stories/data-centers?state=OR&screen=over-time"]
//                                [--browser chromium|firefox|webkit]
//
// Firefox has no phone emulation, so there the phone profiles are a phone-sized touch window.
//
// Run by hand: no CI job runs the e2e checks. Exits 1 on a failure. Needs the app (and its API) running; it reads the
// page, it changes nothing.
import { chromium, firefox, webkit, devices } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const link = arg('link', '/stories/data-centers?state=OR&screen=over-time')
const engine = arg('browser', 'chromium')
/** A device profile the engine accepts: Firefox refuses `isMobile`. */
const forEngine = ({ isMobile, defaultBrowserType, ...rest }) => (engine === 'firefox' ? rest : { ...rest, isMobile })

const PROFILES = [
  ['Pixel 7', forEngine(devices['Pixel 7']), true],
  ['iPhone 13', forEngine(devices['iPhone 13']), true],
  ['desktop 1440x900', { viewport: { width: 1440, height: 900 } }, false],
]
const SCREEN = '[data-screen="over-time"]'

// Software GL: on some machines (WSL after a restart) headless Chromium produces no frames with the default GPU path.
const browser = engine === 'firefox' ? await firefox.launch() : engine === 'webkit' ? await webkit.launch() : await chromium.launch({ args: ['--use-gl=swiftshader', '--disable-gpu', '--disable-software-rasterizer'] })
let failures = 0
let checked = 0
const check = (label, ok, detail) => {
  checked++
  if (!ok) failures++
  console.log(`${ok ? 'ok   ' : 'FAIL '} ${label}${ok || !detail ? '' : `: ${detail}`}`)
}

/** The overlay as the reader has it: null when none is open. */
const readCard = (page) =>
  page.evaluate((SCREEN) => {
    const card = document.querySelector(`${SCREEN} .dc-tl-card`)
    if (!card) return null
    // A long list scrolls inside its wrapper, so the wrapper is the box the reader sees.
    const r = (card.closest('.dc-tl-card-wrap') ?? card).getBoundingClientRect()
    const top = document.elementFromPoint(r.left + r.width / 2, r.top + Math.min(r.height / 2, 20))
    const rows = [...card.querySelectorAll('.dc-tl-choice')]
    return {
      label: card.getAttribute('aria-label'),
      text: card.innerText,
      inWindow: r.top >= 0 && r.left >= 0 && r.bottom <= window.innerHeight && r.right <= window.innerWidth,
      onTop: !!top && card.contains(top),
      focusInside: card.contains(document.activeElement),
      rows: rows.map((b) => ({ name: b.firstChild?.textContent?.trim() ?? '', h: Math.round(b.getBoundingClientRect().height) })),
      links: [...card.querySelectorAll('a')].map((a) => ({ text: a.textContent.trim(), href: a.getAttribute('href') })),
      box: [r.left, r.top, r.width, r.height].map(Math.round),
    }
  }, SCREEN)

for (const [name, profile, touch] of PROFILES) {
  const context = await browser.newContext(profile)
  const page = await context.newPage()
  const tap = (x, y) => (touch ? page.touchscreen.tap(x, y) : page.mouse.click(x, y))
  await page.goto(base + link, { waitUntil: 'domcontentloaded' })
  try {
    await page.waitForSelector(`${SCREEN} .dc-tl-dot`, { timeout: 45_000 })
  } catch {
    check(`${name}: the Over time map has sites`, false, 'no site was drawn: is the app running at ' + base + ', and does the place have sites?')
    await context.close()
    continue
  }
  // Settled: the page has stopped moving for a second.
  let last = -1
  let still = 0
  for (let i = 0; i < 60 && still < 4; i++) {
    await page.waitForTimeout(250)
    const y = await page.evaluate(() => Math.round(window.scrollY) + document.querySelectorAll('[data-screen]').length * 100_000)
    still = y === last ? still + 1 : 0
    last = y
  }
  await page.waitForTimeout(1500)

  // The site standing most alone, and the centre of the densest cluster, from the dots as drawn.
  const spots = await page.evaluate((SCREEN) => {
    const dots = [...document.querySelectorAll(`${SCREEN} .dc-tl-dot`)]
      .map((d) => {
        const r = d.getBoundingClientRect()
        return { x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width, name: ((l) => l.slice(0, Math.max(0, l.lastIndexOf(': '))))(d.getAttribute('aria-label') ?? '') }
      })
      .filter((d) => d.w > 0)
    const near = (d, px) => dots.filter((o) => Math.hypot(o.x - d.x, o.y - d.y) <= px).length
    // The site farthest from its nearest neighbour. The tap goes a few px to its side, and must stay out of reach (12px)
    // of every other site: 5px away when there is room, less when the map is small.
    const gap = (d) => Math.min(...dots.filter((o) => o !== d).map((o) => Math.hypot(o.x - d.x, o.y - d.y)))
    const far = dots.length > 1 ? dots.map((d) => ({ ...d, gap: gap(d), off: Math.min(5, Math.floor(gap(d) - 12.5)) })).sort((a, b) => b.gap - a.gap)[0] : null
    const alone = far && far.off >= 1 ? far : null
    const cluster = dots.map((d) => ({ ...d, n: near(d, 12) })).sort((a, b) => b.n - a.n)[0] ?? null
    return { alone, cluster: cluster && cluster.n > 1 ? cluster : null, dotPx: dots[0] ? Math.round(dots[0].w * 10) / 10 : null }
  }, SCREEN)
  console.log(`      ${name}: a dot is ${spots.dotPx}px wide`)

  if (!spots.alone) {
    check(`${name}: a site stands alone to tap`, false, 'no site is 14px from every other here; pass --link for a place that has one')
  } else {
    await tap(spots.alone.x + spots.alone.off, spots.alone.y)
    await page.waitForTimeout(600)
    const card = await readCard(page)
    check(`${name}: a tap ${spots.alone.off}px from "${spots.alone.name}" opens its record`, card?.label === spots.alone.name, card ? `opened "${card.label}"` : 'nothing opened')
    if (card) {
      check(`${name}: the record is in the window and on top`, card.inWindow && card.onTop, `box ${card.box}, in window ${card.inWindow}, on top ${card.onTop}`)
      check(`${name}: focus is in the record`, card.focusInside)
      check(`${name}: the record names its source`, /Source: \S/.test(card.text), card.text.replace(/\n+/g, ' | '))
      const badLink = card.links.find((l) => !/^Open on [\w.-]+ ↗$/.test(l.text))
      check(`${name}: a link out says where it goes`, !badLink, badLink && `"${badLink.text}"`)
      await page.keyboard.press('Escape')
      await page.waitForTimeout(400)
      const after = await readCard(page)
      const path = await page.evaluate(() => location.pathname)
      check(`${name}: Escape closes the record and the story stays open`, !after && path.startsWith('/stories/'), `record ${after ? 'still open' : 'closed'}, page ${path}`)
      // The 24px target: 10px from the centre is inside it. Only where no other site is within reach of that tap.
      if (spots.alone.gap >= 23) {
        await tap(spots.alone.x, spots.alone.y + 10)
        await page.waitForTimeout(600)
        const edge = await readCard(page)
        check(`${name}: a tap 10px from "${spots.alone.name}" still opens it`, edge?.label === spots.alone.name, edge ? `opened "${edge.label}"` : 'nothing opened')
        if (edge) {
          await page.keyboard.press('Escape')
          await page.waitForTimeout(400)
        }
      } else {
        console.log(`      ${name}: no site has 23px to itself, so the 10px tap is not checked here`)
      }
    }
  }

  if (!spots.cluster) {
    check(`${name}: sites overlap to tap`, false, 'no two sites are within 12px here; pass --link for a place that has a cluster')
  } else {
    await tap(spots.cluster.x, spots.cluster.y)
    await page.waitForTimeout(600)
    const list = await readCard(page)
    const n = list?.rows.length ?? 0
    check(`${name}: a tap on ${spots.cluster.n} overlapping sites opens a list to choose from`, n >= 2 && list.label === `${n} sites here`, list ? `opened "${list.label}" with ${n} rows` : 'nothing opened')
    if (list && n >= 2) {
      check(`${name}: the list is in the window and on top`, list.inWindow && list.onTop, `box ${list.box}, in window ${list.inWindow}, on top ${list.onTop}`)
      const min = touch ? 44 : 24
      const short = list.rows.find((r) => r.h < min)
      check(`${name}: each row is at least ${min}px tall`, !short, short && `"${short.name}" is ${short.h}px`)
      const want = list.rows[1].name
      const row = page.locator(`${SCREEN} .dc-tl-choice`).nth(1)
      await row.scrollIntoViewIfNeeded()
      await (touch ? row.tap() : row.click())
      await page.waitForTimeout(600)
      const rec = await readCard(page)
      check(`${name}: choosing the second site opens it, not the top one`, rec?.label === want, rec ? `asked for "${want}", opened "${rec.label}"` : 'nothing opened')
      if (rec) check(`${name}: the chosen record is in the window with focus in it`, rec.inWindow && rec.onTop && rec.focusInside, `box ${rec.box}, in window ${rec.inWindow}, on top ${rec.onTop}, focus ${rec.focusInside}`)
    }
  }
  await context.close()
}
await browser.close()
console.log(`\n${checked} checked, ${failures} failed`)
process.exit(failures || checked === 0 ? 1 : 0)
