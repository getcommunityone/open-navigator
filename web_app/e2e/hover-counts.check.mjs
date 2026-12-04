// The hover card shows the state's counts above the quote (#1691). Before, the numbers were a line of small text under the
// map ("Montana: 7 meetings where a data center came up; 3 spoke against · 2 spoke for."), away from the pointer, and a
// state with meetings and no quote got no card at all.
//
// On a desktop (1440x900, mouse) this opens the home page map (/) and the Data Center story's Overview map and fails unless:
//   (a) hovering three states that have meetings shows a card whose counts line is the line under the map for that state
//       (compared after collapsing spaces; the line under the map goes on with "Click <State> to open its story", so the
//       card's line must be its start);
//   (b) the counts line comes before the quote in the card;
//   (c) every hovered state whose line counts meetings shows a card; and a state with meetings and no quote, where the
//       data has one, shows a card with its counts and no blockquote (none in the data: printed as not checked);
//   (d) no request to our own /api/ is made between the pointer entering a state and the card showing (nothing is
//       fetched on hover; the recording's player talks to YouTube, which is not counted);
//   (e) the card's box does not overlap the map's svg box;
//   (f) focusing a state from the keyboard (the map's own tab stop, then the arrow keys) shows the same counts line.
//
//   node e2e/hover-counts.check.mjs [--base http://localhost:5173] [--browser chromium|firefox|webkit]
//
// Run by hand: no CI job runs the e2e checks. Exits 1 on a failure. Needs the app (and its API) running; it reads the page,
// it changes nothing.
import { chromium, firefox, webkit } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const engine = arg('browser', 'chromium')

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
const norm = (t) => (t ?? '').replace(/\s+/g, ' ').trim()

// In the page: the map svg on screen for a selector (a story keeps other screens' maps in the DOM, hidden).
const VISIBLE = `(sel) => [...document.querySelectorAll(sel)].find((v) => v.getClientRects().length > 0 && v.getBoundingClientRect().width > 50) ?? null`

/** One centre point per state on the visible map (the shape nearest the state's middle). */
async function statePoints(page, sel) {
  await page.evaluate(([sel, visible]) => eval(visible)(sel)?.scrollIntoView({ block: 'center' }), [sel, VISIBLE])
  let last = null
  for (let i = 0; i < 20; i++) {
    await page.waitForTimeout(200)
    const top = await page.evaluate(([sel, visible]) => Math.round(eval(visible)(sel)?.getBoundingClientRect().top ?? 0), [sel, VISIBLE])
    if (top === last) break
    last = top
  }
  return page.evaluate(
    ([sel, visible]) => {
      const svg = eval(visible)(sel)
      const pts = {}
      for (const el of svg?.querySelectorAll('[data-state]') ?? []) {
        const b = el.getBoundingClientRect()
        if (b.width < 1) continue
        ;(pts[el.getAttribute('data-state')] ??= []).push({ x: b.left + b.width / 2, y: b.top + b.height / 2 })
      }
      return Object.fromEntries(
        Object.entries(pts).map(([k, list]) => {
          const cx = list.reduce((a, p) => a + p.x, 0) / list.length
          const cy = list.reduce((a, p) => a + p.y, 0) / list.length
          list.sort((a, b) => (a.x - cx) ** 2 + (a.y - cy) ** 2 - ((b.x - cx) ** 2 + (b.y - cy) ** 2))
          return [k, list[0]]
        }),
      )
    },
    [sel, VISIBLE],
  )
}

/** A light read: the card's counts line and whether it holds a quote, the line under the map, and the two boxes. */
const read = (page, sel, readoutSel) =>
  page.evaluate(
    ([sel, readoutSel, visible]) => {
      const svg = eval(visible)(sel)
      let scope = svg
      while (scope && !scope.querySelector(readoutSel)) scope = scope.parentElement
      const card = [...document.querySelectorAll('.map-hover-card')].find((c) => c.getClientRects().length > 0) ?? null
      const sb = svg?.getBoundingClientRect()
      const cb = card?.getBoundingClientRect()
      return {
        hasCard: !!card,
        counts: card?.querySelector('.qcard-counts')?.textContent ?? null,
        quote: !!card?.querySelector('.qcard-quote'),
        chips: !!card?.querySelector('.qcard-chips'),
        // Document order: the counts line before the quote.
        countsFirst: card
          ? (() => {
              const c = card.querySelector('.qcard-counts')
              const q = card.querySelector('.qcard-quote')
              return !!c && (!q || Boolean(c.compareDocumentPosition(q) & Node.DOCUMENT_POSITION_FOLLOWING))
            })()
          : null,
        open: !!card?.querySelector('.map-hover-open, .map-hover-here'),
        readout: scope?.querySelector(readoutSel)?.textContent ?? '',
        overlaps: cb && sb ? !(cb.bottom <= sb.top + 1 || cb.top >= sb.bottom - 1 || cb.right <= sb.left + 1 || cb.left >= sb.right - 1) : null,
      }
    },
    [sel, readoutSel, VISIBLE],
  )

async function surface(label, path, sel, readoutSel) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  const page = await ctx.newPage()
  let apiCalls = 0
  page.on('request', (req) => {
    // Our own API only. The hover card plays the meeting's recording, and YouTube's player sends its own pings to
    // youtube.com/api/...; those are not a fetch of the state's numbers.
    const u = new URL(req.url())
    if (u.origin === new URL(base).origin && u.pathname.startsWith('/api/')) apiCalls++
  })
  console.log(`\n${label} ${path} (desktop 1440x900)`)
  await page.goto(base + path, { waitUntil: 'networkidle', timeout: 120_000 })
  const start = page.locator('[data-cover] .home-story-start:visible')
  if (await start.count()) {
    await start.first().click()
    await page.waitForTimeout(1200)
  }
  if (!(await page.waitForSelector(`${sel}:visible`, { timeout: 60_000 }).then(() => true, () => false))) {
    check(`${label}: the map shows`, false)
    await ctx.close()
    return
  }
  await page.waitForSelector(`${sel} [data-state]`, { timeout: 60_000 })
  const pts = await statePoints(page, sel)
  const codes = Object.keys(pts)
  // Warm-up: the first hover may load shapes for the next drill; then the page is still.
  await page.mouse.move(pts[codes[0]].x, pts[codes[0]].y)
  await page.waitForLoadState('networkidle').catch(() => {})
  await page.mouse.move(5, 5)
  await page.waitForTimeout(900)

  const withQuote = []
  const noCard = []
  let noQuote = null
  let requestsOk = true
  let offMapOk = true
  for (const code of codes) {
    if (withQuote.length >= 3 && noQuote) break
    const before = apiCalls
    await page.mouse.move(pts[code].x, pts[code].y)
    await page
      .waitForFunction(() => [...document.querySelectorAll('.map-hover-card .qcard-counts')].some((e) => e.getClientRects().length > 0), null, { timeout: 700 })
      .catch(() => {})
    const r = await read(page, sel, readoutSel)
    if (apiCalls !== before) requestsOk = false
    // A state whose line counts meetings must have a card, quote or not (c).
    if (!r.hasCard && /\d[\d,]* meetings? where/.test(r.readout)) noCard.push(code)
    if (!r.hasCard || !r.counts) continue
    if (r.overlaps) offMapOk = false
    if (r.quote && withQuote.length < 3) withQuote.push({ code, r })
    else if (!r.quote && !noQuote) noQuote = { code, r }
  }
  check(`${label} (c) every hovered state with meetings shows a card`, noCard.length === 0, `no card for ${noCard.join(', ')}`)
  check(`${label} (a) three states with meetings show a counts line`, withQuote.length === 3, `${withQuote.length} found`)
  for (const { code, r } of withQuote) {
    const c = norm(r.counts)
    check(`${label} (a) ${code}: the card's line is the line under the map ("${c.slice(0, 70)}")`, /\d/.test(c) && norm(r.readout).startsWith(c), `under the map: "${norm(r.readout).slice(0, 90)}"`)
    check(`${label} (b) ${code}: the counts line comes before the quote`, r.countsFirst === true)
  }
  if (noQuote) {
    const r = noQuote.r
    const c = norm(r.counts)
    check(`${label} (c) ${noQuote.code} has meetings and no quote: a card with counts ("${c.slice(0, 60)}"), no blockquote, no chips, a way in`, !r.quote && !r.chips && r.open && /\d/.test(c) && norm(r.readout).startsWith(c))
  } else console.log(`note ${label} (c) not checked: every state with a card has a quote in this data`)
  check(`${label} (d) no request to /api/ while hovering the states above`, requestsOk, `${apiCalls} api requests in total, some between a pointer move and its card`)
  check(`${label} (e) the card does not overlap the map`, offMapOk)

  // (f) keyboard: Tab to the map, then the arrow keys.
  await page.mouse.move(5, 5)
  await page.waitForTimeout(900)
  // The map's keyboard stop is the element the map hook marks `data-map-keys` (it has tabindex 0), which is the map's
  // wrapper and not always the svg. It is in the tab order; the check focuses it directly so that the number of Tab
  // presses before it (the header, the story's controls) is not part of what is tested.
  const onMap = await page.evaluate((sel) => {
    const map = document.querySelector(sel)
    const stop = map?.closest('[data-map-keys]') ?? map?.querySelector('[data-map-keys]') ?? map?.parentElement?.querySelector('[data-map-keys]')
    if (!stop || stop.tabIndex < 0) return false
    stop.focus()
    return document.activeElement === stop
  }, sel)
  check(`${label} (f) the map is a keyboard stop and takes focus`, onMap)
  if (onMap) {
    for (let step = 0; step < 3; step++) {
      if (step > 0) await page.keyboard.press('ArrowRight')
      await page.waitForTimeout(350)
      const r = await read(page, sel, readoutSel)
      if (!r.counts) {
        check(`${label} (f) keyboard stop ${step + 1}: no card for a state without meetings`, true)
        continue
      }
      const c = norm(r.counts)
      check(`${label} (f) keyboard stop ${step + 1}: the card's counts are the line under the map ("${c.slice(0, 60)}")`, norm(r.readout).startsWith(c), `under the map: "${norm(r.readout).slice(0, 90)}"`)
      if (r.overlaps) check(`${label} (f) keyboard stop ${step + 1}: the card does not overlap the map`, false)
    }
  }
  await ctx.close()
}

await surface('home', '/', 'svg[data-map-keys]', 'p[aria-live="off"]')
await surface('story overview', '/stories/data-centers?screen=overview', 'svg[data-map="national"]', '.stance-map-readout')
await browser.close()
console.log(`\n${checked - failures}/${checked} checks passed`)
process.exit(failures ? 1 : 0)
