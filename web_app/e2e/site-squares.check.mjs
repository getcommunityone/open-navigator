// Site squares on the Sites screen (#1700): a square opens that site's record in the page, never the site's source.
//
// A square used to call window.open on the site's source_url, so the reader left CommunityOne without being told, and on
// a phone a square is 13px wide, under a fingertip. Now a square opens a record in the page (the same card the Over time
// map uses), a tap by finger is placed by proximity, and a tap between squares asks which.
//
// On two phone profiles (touch) and a desktop (mouse) this opens a state's Sites screen and fails unless:
//   - a tap on the centre of a square opens that site's record: in the window, on top, with focus in it, and a
//     "Source:" line whose link, when there is one, says which site it opens ("Open on epoch.ai ↗");
//   - no page or popup was opened and the address did not change;
//   - Escape closes the record and the story stays open;
//   - (touch) a tap midway between two horizontally adjacent squares opens one of the two, or a list of two or more
//     (mobile Chromium and WebKit move such a tap onto the nearer square themselves, measured on December 4, 2026;
//     Firefox leaves it, so the list shows there); from the list, choosing the second row opens that site;
//   - (desktop) a click on a square opens exactly that square's record; Enter and Space on the focused square do too,
//     and Escape returns focus to it; a click with no pointer behind it (a screen reader's) opens the square it was
//     sent to; changing the grouping closes an open record;
//   - no script error was raised on the page.
//
//   node e2e/site-squares.check.mjs [--base http://localhost:5173] [--link "/stories/data-centers?state=OR&screen=sites"]
//                                   [--browser chromium|firefox|webkit]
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
const link = arg('link', '/stories/data-centers?state=OR&screen=sites')
const engine = arg('browser', 'chromium')
/** A device profile the engine accepts: Firefox refuses `isMobile`. */
const forEngine = ({ isMobile, defaultBrowserType, ...rest }) => (engine === 'firefox' ? rest : { ...rest, isMobile })

const PROFILES = [
  ['Pixel 7', forEngine(devices['Pixel 7']), true],
  ['iPhone 13', forEngine(devices['iPhone 13']), true],
  ['desktop 1440x900', { viewport: { width: 1440, height: 900 } }, false],
]
/** The record is this square's: the square's label starts with the record's name (a name may hold a comma). */
const isOf = (card, sq) => !!card?.label && sq.label.startsWith(card.label + ', ')
const SCREEN = '[data-screen="sites"]'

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
    return {
      label: card.getAttribute('aria-label'),
      text: card.innerText,
      inWindow: r.top >= 0 && r.left >= 0 && r.bottom <= window.innerHeight && r.right <= window.innerWidth,
      onTop: !!top && card.contains(top),
      focusInside: card.contains(document.activeElement),
      rows: [...card.querySelectorAll('.dc-tl-choice')].map((b) => b.firstChild?.textContent?.trim() ?? ''),
      links: [...card.querySelectorAll('a')].map((a) => ({ text: a.textContent.trim(), href: a.getAttribute('href') })),
      box: [r.left, r.top, r.width, r.height].map(Math.round),
    }
  }, SCREEN)

for (const [name, profile, touch] of PROFILES) {
  const context = await browser.newContext(profile)
  let opened = 0
  context.on('page', () => opened++)
  const scriptErrors = []
  const page = await context.newPage()
  // WebKit raises "ResizeObserver loop completed with undelivered notifications" on every story screen at load, with
  // no interaction: the chart's width and the phone fit chase each other (#1731). It is a notice, not an error here.
  page.on('pageerror', (err) => {
    if (!/ResizeObserver loop/.test(String(err))) scriptErrors.push(String(err).slice(0, 200))
  })
  opened = 0 // the test's own page does not count
  const tap = (x, y) => (touch ? page.touchscreen.tap(x, y) : page.mouse.click(x, y))
  await page.goto(base + link, { waitUntil: 'domcontentloaded' })
  try {
    await page.waitForSelector(`${SCREEN} [data-sq]`, { timeout: 45_000 })
  } catch {
    check(`${name}: the Sites screen has squares`, false, 'no square was drawn: is the app running at ' + base + ', and does the place have sites?')
    await context.close()
    continue
  }
  // Settled: the page has stopped moving for a second, and the squares have faded in.
  let last = -1
  let still = 0
  for (let i = 0; i < 60 && still < 4; i++) {
    await page.waitForTimeout(250)
    const y = await page.evaluate(() => Math.round(window.scrollY) + document.querySelectorAll('[data-screen]').length * 100_000)
    still = y === last ? still + 1 : 0
    last = y
  }
  await page.waitForTimeout(1500)
  // And the squares have stopped moving: the phone layout re-fits the figure a few times after landing (the chart's
  // width changes, the squares slide to their new places), which can take several seconds. Still for a second, 25s at most.
  let shape = ''
  let calm = 0
  for (let i = 0; i < 80 && calm < 4; i++) {
    await page.waitForTimeout(300)
    const now = await page.evaluate((SCREEN) => {
      const els = [...document.querySelectorAll(`${SCREEN} rect.sc-sq`)]
      const box = (e) => (e ? Object.values(e.getBoundingClientRect().toJSON()).map((v) => Math.round(v * 10)).join(',') : '')
      return [els.length, els[0]?.ownerSVGElement.getAttribute('viewBox'), box(els[0]), box(els[Math.floor(els.length / 2)]), box(els[els.length - 1])].join('|')
    }, SCREEN)
    calm = now === shape ? calm + 1 : 0
    shape = now
  }
  const path0 = await page.evaluate(() => location.pathname)

  // The squares as drawn: centre, width and name (the label up to its first comma).
  const read = () =>
    page.evaluate((SCREEN) => {
      const sqs = [...document.querySelectorAll(`${SCREEN} [data-sq]`)].map((d) => {
        const r = d.getBoundingClientRect()
        return { i: Number(d.getAttribute('data-sq')), x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width, label: d.getAttribute('aria-label') ?? '', name: (d.getAttribute('aria-label') ?? '').split(', ')[0].replace(/ \(opens its record\)$/, '') }
      })
      return sqs.filter((d) => d.w > 0)
    }, SCREEN)
  const squares = await read()
  console.log(`      ${name}: a square is ${squares[0] ? Math.round(squares[0].w * 10) / 10 : '?'}px wide`)

  // A square whose tap point is inside the window, with no other square within reach of its centre.
  const inView = (d) => d.x > 0 && d.y > 0 && d.x < page.viewportSize().width && d.y < page.viewportSize().height
  const alone = (d) => squares.every((o) => o === d || Math.hypot(o.x - d.x, o.y - d.y) > 13)
  let target = squares.filter(inView).find(alone) ?? null
  if (!target && squares[0]) {
    await page.evaluate((i) => document.querySelector(`[data-sq="${i}"]`)?.scrollIntoView({ block: 'center' }), squares[0].i)
    await page.waitForTimeout(500)
  }
  if (!target) {
    const again = await read()
    target = again.filter(inView).find((d) => again.every((o) => o === d || Math.hypot(o.x - d.x, o.y - d.y) > 13)) ?? null
  }
  const exactNamesOpen = async (label, d) => {
    await tap(d.x, d.y)
    await page.waitForTimeout(600)
    const card = await readCard(page)
    check(`${name}: ${label} opens "${d.name}"`, isOf(card, d), card ? `opened "${card.label}"` : 'nothing opened')
    return card
  }

  if (!target) {
    check(`${name}: a square stands clear of the others`, false, 'no square is 13px from every other in view here; pass --link for a place that has one')
  } else {
    const card = await exactNamesOpen('a tap on the centre of the square', target)
    if (card) {
      check(`${name}: the record is in the window and on top`, card.inWindow && card.onTop, `box ${card.box}, in window ${card.inWindow}, on top ${card.onTop}`)
      check(`${name}: focus is in the record`, card.focusInside)
      check(`${name}: the record names its source`, /Source: \S/.test(card.text), card.text.replace(/\n+/g, ' | '))
      const badLink = card.links.find((l) => !/^Open on [\w.-]+ ↗$/.test(l.text))
      check(`${name}: a link out says where it goes`, !badLink, badLink && `"${badLink.text}"`)
      check(`${name}: no page or popup was opened`, opened === 0, `${opened} opened`)
      const path = await page.evaluate(() => location.pathname)
      check(`${name}: the address did not change`, path === path0, `${path0} -> ${path}`)
      await page.keyboard.press('Escape')
      await page.waitForTimeout(400)
      const after = await readCard(page)
      const pathAfter = await page.evaluate(() => location.pathname)
      check(`${name}: Escape closes the record and the story stays open`, !after && pathAfter.startsWith('/stories/'), `record ${after ? 'still open' : 'closed'}, page ${pathAfter}`)
      const focusBack = await page.evaluate((i) => document.activeElement?.getAttribute('data-sq') === String(i), target.i)
      check(`${name}: focus returns to the square`, focusBack)
    }
  }

  if (touch) {
    // Two squares side by side (same row, the nearer pair), and the point midway between them.
    const view = (await read()).filter(inView)
    let pair = null
    for (const a of view) {
      for (const b of view) {
        const dx = b.x - a.x
        if (a !== b && Math.abs(b.y - a.y) < 1 && dx > 0 && (!pair || dx < pair.dx)) pair = { a, b, dx }
      }
    }
    if (!pair) {
      check(`${name}: two squares sit side by side to tap between`, false, 'no two squares share a row in view here')
    } else {
      const mid = { x: (pair.a.x + pair.b.x) / 2, y: pair.a.y }
      await tap(mid.x, mid.y)
      await page.waitForTimeout(600)
      const list = await readCard(page)
      const n = list?.rows.length ?? 0
      // Mobile Chromium and WebKit move a tap that lands between two targets onto the nearer one before the page sees it (touch
      // adjustment), so there the tap opens one of the two squares. Either answer is right; nothing, or a third site, is not.
      const snapped = n === 0 && (isOf(list, pair.a) || isOf(list, pair.b))
      const asked = n >= 2 && /\d+ .+ here$/.test(list.label)
      check(`${name}: a tap between "${pair.a.name}" and "${pair.b.name}" opens one of them or asks which`, snapped || asked, list ? `opened "${list.label}" with ${n} rows` : 'nothing opened')
      console.log(`      ${name}: ${asked ? `the tap asked which of ${n}` : snapped ? `the browser moved the tap onto "${list.label}"` : 'neither'}`)
      if (snapped) {
        check(`${name}: still no page or popup opened`, opened === 0, `${opened} opened`)
        await page.keyboard.press('Escape')
        await page.waitForTimeout(300)
      }
      if (list && n >= 2) {
        check(`${name}: the list is in the window and on top`, list.inWindow && list.onTop, `box ${list.box}, in window ${list.inWindow}, on top ${list.onTop}`)
        const want = list.rows[1]
        const row = page.locator(`${SCREEN} .dc-tl-choice`).nth(1)
        await row.scrollIntoViewIfNeeded()
        await row.tap()
        await page.waitForTimeout(600)
        const rec = await readCard(page)
        check(`${name}: choosing the second row opens that site`, rec?.label === want, rec ? `asked for "${want}", opened "${rec.label}"` : 'nothing opened')
        if (rec) check(`${name}: the chosen record is in the window with focus in it`, rec.inWindow && rec.onTop && rec.focusInside, `box ${rec.box}, in window ${rec.inWindow}, on top ${rec.onTop}, focus ${rec.focusInside}`)
        check(`${name}: still no page or popup opened`, opened === 0, `${opened} opened`)
        await page.keyboard.press('Escape')
        await page.waitForTimeout(300)
      }
    }
  } else {
    // A mouse click is exact: a square's own click opens that square, whatever sits beside it.
    const view = (await read()).filter(inView)
    const pick = view[Math.min(1, view.length - 1)]
    if (!pick) check(`${name}: a square is in view to click`, false)
    else {
      await exactNamesOpen('a click on the square', pick)
      check(`${name}: still no page or popup opened`, opened === 0, `${opened} opened`)
      await page.keyboard.press('Escape')
      await page.waitForTimeout(300)

      // The keyboard: Enter, then Space, on the focused square open that square's record, and Escape gives focus back.
      for (const key of ['Enter', 'Space']) {
        await page.evaluate(([SCREEN, i]) => document.querySelector(`${SCREEN} rect.sc-sq[data-sq="${i}"]`)?.focus(), [SCREEN, pick.i])
        await page.keyboard.press(key)
        await page.waitForTimeout(500)
        const byKey = await readCard(page)
        check(`${name}: ${key} on the focused square opens "${pick.name}"`, isOf(byKey, pick) && byKey.focusInside, byKey ? `opened "${byKey.label}", focus inside ${byKey.focusInside}` : 'nothing opened')
        await page.keyboard.press('Escape')
        await page.waitForTimeout(300)
        const back = await page.evaluate(([SCREEN, i]) => document.activeElement === document.querySelector(`${SCREEN} rect.sc-sq[data-sq="${i}"]`), [SCREEN, pick.i])
        check(`${name}: Escape after ${key} closes the record and returns focus to the square`, !(await readCard(page)) && back, `focus back ${back}`)
      }

      // A click with no pointer behind it (a screen reader's "activate"): it opens the square it was sent to, once.
      const other = view[Math.min(2, view.length - 1)]
      await page.evaluate(([SCREEN, i]) => document.querySelector(`${SCREEN} rect.sc-sq[data-sq="${i}"]`)?.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, detail: 0 })), [SCREEN, other.i])
      await page.waitForTimeout(500)
      const bySr = await readCard(page)
      check(`${name}: a click with no pointer opens "${other.name}"`, isOf(bySr, other), bySr ? `opened "${bySr.label}"` : 'nothing opened')

      // With a record open, another grouping closes it: the squares move, and the record would point at the wrong one.
      const toggle = page.locator(`${SCREEN} button[aria-pressed="false"]`).first()
      if (bySr && (await toggle.count()) && (await toggle.isVisible())) {
        await toggle.click()
        await page.waitForTimeout(800)
        check(`${name}: changing the grouping closes the open record`, !(await readCard(page)))
      }
      check(`${name}: still no page or popup opened`, opened === 0, `${opened} opened`)
    }
  }
  check(`${name}: no script error on the page`, scriptErrors.length === 0, scriptErrors[0])
  await context.close()
}
await browser.close()
console.log(`\n${checked} checked, ${failures} failed`)
process.exit(failures || checked === 0 ? 1 : 0)
