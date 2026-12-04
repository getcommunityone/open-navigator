// The Over time map on a phone (#1724): large enough to read, with its year controls in view.
//
// Before #1724 the map was capped at 17% of the window's height on a phone and then zoomed with its whole figure: at
// 390 x 844 it was about 120px tall, and a site was a dot 1 to 3px across. The screen's five-line method note stood
// between the headline and the map.
//
// On three phone sizes this opens the Over time screen for a state and for the country and fails unless:
//   - at 390 x 844 the state's map is at least 200px tall (the other sizes print theirs: with the browser's own bars
//     showing, a phone has about 664px, and the map gets what is left);
//   - every site's mark, dot or square, is at least 6px wide on screen;
//   - the year controls end above the bottom bar on landing, and so does "More on this screen";
//   - the screen does not scroll inside;
//   - the method note is not on screen on landing, and a tap on "More on this screen" shows it;
//   - no script error is raised.
//
//   node e2e/over-time-phone.check.mjs [--base http://localhost:5173] [--state OR] [--browser chromium|firefox|webkit]
//
// Run by hand: no CI job runs the e2e checks. Exits 1 on a failure. Needs the app (and its API) running; it reads the
// page, it changes nothing. Firefox has no phone emulation, so there the profiles are phone-sized touch windows.
import { chromium, firefox, webkit, devices } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const state = arg('state', 'OR')
const engine = arg('browser', 'chromium')
/** A device profile the engine accepts: Firefox refuses `isMobile`. */
const forEngine = ({ isMobile, defaultBrowserType, ...rest }) => (engine === 'firefox' ? rest : { ...rest, isMobile })

const PROFILES = [
  // The size the issue names: a 390 x 844 window with nothing taken off it.
  ['390x844', forEngine({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }), 200],
  // The same phone with the browser's own bars showing (Playwright's iPhone 13: 390 x 664 visible).
  ['iPhone 13', forEngine(devices['iPhone 13']), null],
  ['Pixel 7', forEngine(devices['Pixel 7']), null],
]
const MIN_MARK_PX = 6
const SCREEN = '[data-screen="over-time"]'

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

const read = (page) =>
  page.evaluate((SCREEN) => {
    const sec = document.querySelector(SCREEN)
    const svg = sec.querySelector('.dc-tl-map svg')
    const box = (e) => (e ? e.getBoundingClientRect() : null)
    const widths = (sel) => [...svg.querySelectorAll(sel)].map((e) => e.getBoundingClientRect().width)
    const bar = box(document.querySelector('[data-testid="story-bottombar"]'))
    const grid = sec.querySelector('.stance-grid')
    const note = sec.querySelector('.stance-lede')
    const more = sec.querySelector('.stance-screen-more')
    return {
      map: { w: Math.round(box(svg).width), h: Math.round(box(svg).height) },
      zoom: sec.querySelector('[data-fit-zoom]')?.style.zoom || 'none',
      dots: widths('circle.dc-tl-dot'),
      squares: widths('rect.dc-tl-sq'),
      controlsBottom: Math.round(box(sec.querySelector('.dc-tl-controls'))?.bottom ?? -1),
      moreBottom: more ? Math.round(box(more).bottom) : null,
      barTop: Math.round(bar.top),
      innerScroll: grid ? grid.scrollHeight - grid.clientHeight : 0,
      noteShown: note ? box(note).height > 0 : null,
      noteText: note ? (note.textContent || '').slice(0, 60) : '',
    }
  }, SCREEN)

for (const [name, profile, minMap] of PROFILES) {
  for (const place of [state, null]) {
    const where = place ?? 'the country'
    const tag = `${name}, ${where}`
    const context = await browser.newContext(profile)
    const page = await context.newPage()
    const errors = []
    page.on('pageerror', (err) => errors.push(String(err.message ?? err).slice(0, 160)))
    await page.goto(`${base}/stories/data-centers?${place ? `state=${place}&` : ''}screen=over-time`, { waitUntil: 'domcontentloaded' })
    try {
      await page.waitForSelector(`${SCREEN} .dc-tl-map svg circle, ${SCREEN} .dc-tl-map svg rect.dc-tl-sq`, { timeout: 45_000 })
    } catch {
      check(`${tag}: the map draws its sites`, false, 'no site was drawn: is the app running at ' + base + '?')
      await context.close()
      continue
    }
    // The layout has settled when the map has kept its size for a second.
    let last = ''
    let still = 0
    for (let i = 0; i < 40 && still < 4; i++) {
      await page.waitForTimeout(250)
      const now = await page.evaluate((SCREEN) => {
        const b = document.querySelector(`${SCREEN} .dc-tl-map svg`).getBoundingClientRect()
        return `${Math.round(b.width)}x${Math.round(b.height)}@${Math.round(b.top)}`
      }, SCREEN)
      still = now === last ? still + 1 : 0
      last = now
    }
    const m = await read(page)
    const marks = [...m.dots, ...m.squares]
    const smallest = marks.length ? Math.min(...marks) : 0
    console.log(`      ${tag}: map ${m.map.w} x ${m.map.h}px, zoom ${m.zoom}; ${m.dots.length} dots and ${m.squares.length} squares, the narrowest ${smallest.toFixed(1)}px`)

    check(`${tag}: the map draws its sites`, marks.length > 0, 'no dot and no square')
    if (minMap && place) check(`${tag}: the map is at least ${minMap}px tall`, m.map.h >= minMap, `${m.map.h}px`)
    // A tenth of a pixel of slack: sizes are computed, then rounded by the browser.
    check(`${tag}: every site's mark is at least ${MIN_MARK_PX}px wide`, marks.length > 0 && smallest >= MIN_MARK_PX - 0.1, `the narrowest is ${smallest.toFixed(1)}px`)
    check(`${tag}: the year controls end above the bottom bar`, m.controlsBottom > 0 && m.controlsBottom <= m.barTop, `controls end at ${m.controlsBottom}, the bar starts at ${m.barTop}`)
    check(`${tag}: "More on this screen" is there and ends above the bottom bar`, m.moreBottom != null && m.moreBottom <= m.barTop, m.moreBottom == null ? 'no such control' : `it ends at ${m.moreBottom}, the bar starts at ${m.barTop}`)
    check(`${tag}: the screen does not scroll inside`, m.innerScroll <= 1, `${m.innerScroll}px`)
    check(`${tag}: the method note is in the page and not on screen on landing`, m.noteShown === false, m.noteShown == null ? 'no note in the page' : 'it is on screen')

    // "More on this screen" shows the note.
    const more = page.locator(`${SCREEN} .stance-screen-more`)
    if (await more.count()) {
      await more.scrollIntoViewIfNeeded()
      const b = await more.boundingBox()
      if (profile.hasTouch) await page.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2)
      else await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2)
      await page.waitForTimeout(500)
      const after = await read(page)
      check(`${tag}: a tap on "More on this screen" shows the method note`, after.noteShown === true && /start date/i.test(after.noteText), after.noteShown ? `it reads "${after.noteText}"` : 'still not on screen')
    }
    check(`${tag}: no script error`, errors.length === 0, [...new Set(errors)].join(' | '))
    await context.close()
  }
}

await browser.close()
console.log(`\n${checked} checked, ${failures} failed (${engine})`)
process.exit(failures ? 1 : 0)
