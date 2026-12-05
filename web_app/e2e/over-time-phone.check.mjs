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
// Then (#1710), on Pixel 7 and iPhone 13, for a state and for the country, it opens the data center story, walks to Over
// time with the Next button (not `?screen=`) and fails unless:
//   - the map, Play, Earlier year and Later year are inside the window, and the year label (#1902) is inside the map's box;
//   - the year is the resting year (not after this year; the slider, the label and the map's name agree);
//   - no site has a running animation before Play;
//   - Play, Earlier year and Later year are each at least 44 x 44px;
//   - a tap on Play changes the year, a second tap pauses it (the year stops), and the one-step buttons move it by one;
//   - after leaving by Next and returning by Back, the year is the resting year again and nothing animates.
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

// ---- #1710: the way a reader gets there (Next, not ?screen=), the touch sizes, Play and the return to rest ----
const TOUCH_MIN = 44
const NEXT_PROFILES = PROFILES.filter(([n]) => n !== '390x844')
for (const [name, profile] of NEXT_PROFILES) {
  for (const place of [state, null]) {
    const tag = `${name}, ${place ?? 'the country'}, by Next`
    const context = await browser.newContext(profile)
    const page = await context.newPage()
    const errors = []
    page.on('pageerror', (err) => errors.push(String(err.message ?? err).slice(0, 160)))
    await page.goto(`${base}/stories/data-centers${place ? `?state=${place}` : ''}`, { waitUntil: 'domcontentloaded' })
    const live = () => page.evaluate(() => document.querySelector('[data-panel][data-live]')?.getAttribute('data-screen') ?? null)
    const tap = async (loc) => {
      const b = await loc.boundingBox()
      await page.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2)
    }
    try {
      await page.waitForSelector('[data-panel="0"][data-live]', { timeout: 60_000 })
      let n = 0
      while ((await live()) !== 'over-time' && n++ < 12) {
        await tap(page.locator('[data-testid="story-next"]'))
        await page.waitForTimeout(1500)
      }
    } catch {
      check(`${tag}: the story opens`, false, 'no screen went live: is the app running at ' + base + '?')
      await context.close()
      continue
    }
    check(`${tag}: the Next button reaches Over time`, (await live()) === 'over-time', `on ${await live()}`)
    try {
      await page.waitForSelector(`${SCREEN} .dc-tl-map svg circle, ${SCREEN} .dc-tl-map svg rect.dc-tl-sq`, { timeout: 45_000 })
    } catch {
      check(`${tag}: the map draws its sites`, false, 'no site was drawn')
      await context.close()
      continue
    }
    await page.waitForTimeout(2000)
    const snap = () =>
      page.evaluate((SCREEN) => {
        const sec = document.querySelector(SCREEN)
        const r = (e) => {
          if (!e) return null
          const b = e.getBoundingClientRect()
          return { x: b.x, y: b.y, w: b.width, h: b.height, right: b.right, bottom: b.bottom }
        }
        const btn = (l) => sec.querySelector(`.dc-tl-controls button[aria-label="${l}"]`)
        const svg = sec.querySelector('.dc-tl-map svg')
        const sites = [...svg.querySelectorAll('.dc-tl-dot')]
        const running = sites.filter((d) => d.getAnimations().some((a) => a.playState === 'running')).length
        const slider = sec.querySelector('input.dc-tl-range')
        return {
          vw: innerWidth,
          vh: innerHeight,
          map: r(svg),
          label: r(sec.querySelector('.dc-tl-year')),
          play: r(btn('Play the years') ?? btn('Pause')),
          playLabel: (btn('Play the years') ?? btn('Pause'))?.getAttribute('aria-label') ?? null,
          earlier: r(btn('Earlier year')),
          later: r(btn('Later year')),
          year: Number(sec.querySelector('.dc-tl-yearlabel strong')?.textContent),
          labelText: sec.querySelector('.dc-tl-year')?.textContent ?? '',
          slider: Number(slider?.value),
          sliderMax: Number(slider?.max),
          mapName: svg.getAttribute('aria-label'),
          sites: sites.length,
          running,
        }
      }, SCREEN)
    const inside = (b, s) => b && b.x >= -0.5 && b.y >= -0.5 && b.right <= s.vw + 0.5 && b.bottom <= s.vh + 0.5 && b.w > 0 && b.h > 0
    const s0 = await snap()
    console.log(`      ${tag}: year ${s0.year} of ${s0.sliderMax}, map ${Math.round(s0.map.w)} x ${Math.round(s0.map.h)}, play ${s0.play ? Math.round(s0.play.w) + ' x ' + Math.round(s0.play.h) : 'none'}`)
    check(`${tag}: the map is inside the window`, inside(s0.map, s0), JSON.stringify(s0.map))
    check(`${tag}: the Play button is inside the window`, inside(s0.play, s0), JSON.stringify(s0.play))
    check(`${tag}: the year label sits inside the map's box and in the window`, s0.label && s0.label.x >= s0.map.x - 1 && s0.label.y >= s0.map.y - 1 && s0.label.right <= s0.map.right + 1 && s0.label.bottom <= s0.map.bottom + 1 && inside(s0.label, s0) && s0.labelText.includes(String(s0.year)), `label ${JSON.stringify(s0.label)}, map ${JSON.stringify(s0.map)}, text "${s0.labelText}"`)
    check(`${tag}: the year is the resting year (not a projected one; label, slider and map agree)`, s0.year <= new Date().getFullYear() && s0.slider === s0.year && s0.mapName.includes(String(s0.year)), `label ${s0.year}, slider ${s0.slider} of ${s0.sliderMax}, map "${s0.mapName}"`)
    check(`${tag}: no site has a running animation before Play`, s0.sites > 0 && s0.running === 0, `${s0.running} of ${s0.sites}`)
    for (const [label, b] of [['Play', s0.play], ['Earlier year', s0.earlier], ['Later year', s0.later]]) {
      check(`${tag}: ${label} is at least ${TOUCH_MIN} x ${TOUCH_MIN}px`, b && b.w >= TOUCH_MIN - 0.1 && b.h >= TOUCH_MIN - 0.1, b ? `${b.w.toFixed(1)} x ${b.h.toFixed(1)}` : 'no such button')
    }
    check(`${tag}: Earlier year, Later year are inside the window`, inside(s0.earlier, s0) && inside(s0.later, s0), `${JSON.stringify(s0.earlier)} ${JSON.stringify(s0.later)}`)

    // Play changes the year; a second tap pauses it.
    await tap(page.locator(`${SCREEN} .dc-tl-controls button[aria-label="Play the years"]`))
    await page.waitForTimeout(1500)
    const s1 = await snap()
    check(`${tag}: Play changes the year`, s1.year !== s0.year && s1.playLabel === 'Pause', `${s0.year} -> ${s1.year}, button "${s1.playLabel}"`)
    await tap(page.locator(`${SCREEN} .dc-tl-controls button[aria-label="Pause"]`))
    await page.waitForTimeout(300)
    const s2 = await snap()
    await page.waitForTimeout(1500)
    const s3 = await snap()
    check(`${tag}: the next tap pauses it`, s2.playLabel === 'Play the years' && s3.year === s2.year, `${s2.year} then ${s3.year}, button "${s2.playLabel}"`)
    // One step each way.
    const later = page.locator(`${SCREEN} .dc-tl-controls button[aria-label="Later year"]`)
    const earlier = page.locator(`${SCREEN} .dc-tl-controls button[aria-label="Earlier year"]`)
    if (s3.year < s3.sliderMax) {
      await tap(later)
      const up = (await snap()).year
      await tap(earlier)
      const back = (await snap()).year
      check(`${tag}: Later year and Earlier year each move it by one`, up === s3.year + 1 && back === s3.year, `${s3.year} -> ${up} -> ${back}`)
    }

    // Leave by Next, return by Back: at rest again.
    await tap(page.locator('[data-testid="story-next"]'))
    await page.waitForTimeout(1800)
    const away = await live()
    const backBtn = page.locator('[data-testid="story-bottombar"] .story-bottombar-back')
    if (away !== 'over-time' && (await backBtn.count())) {
      await tap(backBtn)
      await page.waitForTimeout(2000)
    }
    const s4 = await snap()
    check(`${tag}: after leaving and returning it is on Over time`, (await live()) === 'over-time', `on ${await live()} (was ${away} after Next)`)
    check(`${tag}: after leaving and returning the timeline is at rest`, s4.year === s0.year && s4.playLabel === 'Play the years' && s4.running === 0, `year ${s4.year} (rest ${s0.year}), button "${s4.playLabel}", ${s4.running} running`)
    check(`${tag}: no script error`, errors.length === 0, [...new Set(errors)].join(' | '))
    await context.close()
  }
}

await browser.close()
console.log(`\n${checked} checked, ${failures} failed (${engine})`)
process.exit(failures ? 1 : 0)
