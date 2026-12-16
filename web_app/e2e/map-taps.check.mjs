// Map tap check (#2336). A state tap or click drills the map in place. It does not open a story.
//
// At Pixel 7, iPhone 13 and 1440×900, on the home map and a published topic story:
//   - a state tap (phones) or click (desktop) adds map_state=XX, leaves the path and the state and city
//     parameters unchanged, and shows [data-map-drill="XX"]
//   - the drill bar's Back button removes map_state
//   - on the topic story's own state, a county click shows [data-testid="county-places"] and does not change city
//     (#2916 removed the town rings; a county shape is what opens that list)
//   - the bar's [data-map-story-link] is the separate way into the story; this check does not follow it
//
// The home numbers card ([data-home-kpis]) stays on the page through a drill. The check never reads its figures.
//
// Guns is not a published topic in the current warehouse, so the topic surface is /stories/short-term-rentals.
// The data-center story's Overview is the same state map (StoryStatesMap), checked here too.
//
//   node e2e/map-taps.check.mjs [--base http://localhost:5173] [--shots <dir>] [--only home,topic,county,datacenters,phone1690]
//
// Optional PW_CHROMIUM is a Chromium executable path when the pinned Playwright build is not installed.
// The phone1690 group is the older first-screen layout check (#1690). It runs only with --only phone1690.
// Its count-paragraph and document-order assertions no longer match the home page, and this issue does not rewrite them.
import { chromium, devices } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const shots = arg('shots', null)
const only = arg('only', null)
const TOPIC = '/stories/short-term-rentals'
const STATE = 'TX'
const run = (name) => !only || only.split(',').includes(name)
let failures = 0
const ok = (cond, msg) => {
  console.log(`  ${cond ? 'ok  ' : 'FAIL'} ${msg}`)
  if (!cond) failures++
}
let fail1690 = 0
let count1690 = 0
const ok1690 = (cond, msg) => {
  count1690++
  console.log(`  ${cond ? 'ok  ' : 'FAIL'} [#1690] ${msg}`)
  if (!cond) fail1690++
}
const shot = async (page, name) => {
  if (shots) await page.screenshot({ path: `${shots}/${name.replace(/[^a-z0-9-]+/gi, '_')}.png` })
}
const browser = await chromium.launch({
  executablePath: process.env.PW_CHROMIUM || undefined,
  args: ['--disable-gpu', '--disable-software-rasterizer', '--use-gl=swiftshader'],
})
const here = (page) => page.url().replace(base, '')

function scopeOf(page) {
  const u = new URL(page.url())
  return {
    path: u.pathname,
    state: u.searchParams.get('state'),
    city: u.searchParams.get('city'),
    map: u.searchParams.get('map_state'),
  }
}

const VISIBLE = `(sel) => [...document.querySelectorAll(sel)].find((v) => v.getClientRects().length > 0 && v.getBoundingClientRect().width > 50) ?? null`

/** The box nearest the middle of `code` on the visible national map. */
async function statePoint(page, code) {
  await page.evaluate(([sel, visible]) => eval(visible)(sel)?.scrollIntoView({ block: 'center' }), ['svg[data-map="national"]', VISIBLE])
  await page.waitForTimeout(300)
  return page.evaluate(
    ([code, visible]) => {
      const svg = eval(visible)('svg[data-map="national"]')
      const pts = []
      for (const el of svg?.querySelectorAll(`[data-state="${code}"]`) ?? []) {
        const b = el.getBoundingClientRect()
        if (b.width < 1) continue
        pts.push({ x: b.left + b.width / 2, y: b.top + b.height / 2 })
      }
      if (!pts.length) return null
      const cx = pts.reduce((a, p) => a + p.x, 0) / pts.length
      const cy = pts.reduce((a, p) => a + p.y, 0) / pts.length
      pts.sort((a, b) => (a.x - cx) ** 2 + (a.y - cy) ** 2 - ((b.x - cx) ** 2 + (b.y - cy) ** 2))
      return pts[0]
    },
    [code, VISIBLE],
  )
}

async function press(page, x, y, touch) {
  if (touch) {
    await page.touchscreen.tap(x, y)
    return
  }
  await page.mouse.move(x - 30, y, { steps: 3 })
  await page.mouse.move(x, y, { steps: 3 })
  await page.mouse.click(x, y)
}

async function drillBar(page, code) {
  return page.evaluate((code) => {
    const bar = document.querySelector(`[data-map-drill="${code}"]`)
    const link = bar?.querySelector('[data-map-story-link]')
    return {
      shown: !!bar,
      back: bar?.querySelector('.map-drill-back')?.textContent?.replace(/\s+/g, ' ').trim() ?? null,
      href: link?.getAttribute('href') ?? null,
    }
  }, code)
}

/** A state press drills in place. Returns the scope from before the press, or null if the state was not on the map. */
async function assertStateDrill(page, label, touch) {
  const before = scopeOf(page)
  const pt = await statePoint(page, STATE)
  ok(!!pt, `${label}: ${STATE} is on the map`)
  if (!pt) return null
  await press(page, pt.x, pt.y, touch)
  await page.waitForURL((u) => new URL(u.toString()).searchParams.get('map_state') === STATE, { timeout: 12_000 }).catch(() => {})
  const after = scopeOf(page)
  ok(after.map === STATE, `${label}: ${touch ? 'tap' : 'click'} ${STATE} adds map_state=${STATE} (${here(page)})`)
  ok(after.path === before.path && after.state === before.state && after.city === before.city, `${label}: path, state and city stay (${before.path} state=${before.state} city=${before.city})`)
  await page.waitForSelector(`[data-map-drill="${STATE}"]`, { timeout: 15_000 }).catch(() => {})
  const bar = await drillBar(page, STATE)
  ok(bar.shown, `${label}: [data-map-drill="${STATE}"] is shown`)
  ok(!!bar.back, `${label}: Back is on the drill bar ("${bar.back}")`)
  ok(!!bar.href && bar.href.includes(`state=${STATE}`), `${label}: [data-map-story-link] points at ${STATE}'s story (${bar.href})`)
  await shot(page, `${label}-drilled`)
  return before
}

/** The drill bar's Back button removes map_state and leaves the path, state and city. */
async function assertBack(page, label, before) {
  const back = page.locator(`[data-map-drill="${STATE}"] .map-drill-back`)
  if (await back.count()) {
    await back.click()
    await page.waitForURL((u) => new URL(u.toString()).searchParams.get('map_state') !== STATE, { timeout: 12_000 }).catch(() => {})
  }
  const cleared = scopeOf(page)
  ok(cleared.map == null, `${label}: Back removes map_state (${here(page)})`)
  ok(cleared.path === before.path && cleared.state === before.state && cleared.city === before.city, `${label}: Back leaves path, state and city (${cleared.path} state=${cleared.state} city=${cleared.city})`)
}

async function openNational(page, path) {
  await page.goto(base + path, { waitUntil: 'domcontentloaded', timeout: 120_000 })
  // A phone data-center Overview can open as a summary. Its map is still the national state map once drawn.
  const summary = page.locator('[data-testid="story-summary-map"] .chart-frame-title')
  if (await summary.count()) {
    await summary.first().click().catch(() => {})
    await page.waitForTimeout(400)
  }
  const up = await page.waitForSelector('svg[data-map="national"] [data-state="TX"]', { timeout: 90_000 }).then(() => true, () => false)
  ok(up, `${path}: the national map is drawn`)
  return up
}

/** The numbers card's row labels. The figures beside them are never read. */
async function kpiLabels(page) {
  return page.evaluate(() => {
    const rows = [...document.querySelectorAll('[data-home-kpis] [data-kpi-eyebrow]')].map((e) => e.getAttribute('data-kpi-eyebrow')).filter(Boolean)
    if (rows.length) return rows
    return [...document.querySelectorAll('.home-outcome-eyebrow')].map((e) => e.textContent.replace(/\s+/g, ' ').trim()).filter(Boolean)
  })
}

async function waitKpiLabels(page) {
  let labels = []
  for (let i = 0; i < 20; i++) {
    labels = await kpiLabels(page)
    if (labels.length) return labels
    await page.waitForTimeout(400)
  }
  return labels
}

/** Home: the drill, and the numbers card with its rows still on the page. No figure is read. */
async function homeDrill(page, label, touch) {
  if (!(await openNational(page, '/'))) return
  const beforeRows = await waitKpiLabels(page)
  ok(beforeRows.length > 0, `${label}: the numbers card has its rows before the drill (${beforeRows.join(', ')})`)
  const before = await assertStateDrill(page, label, touch)
  if (!before) return
  const drilledRows = await waitKpiLabels(page)
  ok(drilledRows.length > 0 && beforeRows.every((name) => drilledRows.includes(name)), `${label}: the numbers card and its rows stay while the map is drilled (${drilledRows.join(', ')})`)
  await assertBack(page, label, before)
}

/** Topic story at its own state: a county click lists places and does not change city. */
async function countyPlaces(page, label, touch) {
  const path = `${TOPIC}?state=AL&city=Birmingham`
  await page.goto(base + path, { waitUntil: 'domcontentloaded', timeout: 120_000 })
  const up = await page.waitForSelector('svg[data-map="county"] path[data-box]', { timeout: 90_000 }).then(() => true, () => false)
  ok(up, `${label}: the county map is drawn`)
  if (!up) return
  const before = scopeOf(page)
  await page.evaluate(([visible]) => eval(visible)('svg[data-map="county"]')?.scrollIntoView({ block: 'center' }), [VISIBLE])
  await page.waitForTimeout(400)
  const counties = await page.evaluate(
    ([visible]) => {
      const svg = eval(visible)('svg[data-map="county"]')
      return [...(svg?.querySelectorAll('path[data-box]') ?? [])]
        .map((el) => {
          const b = el.getBoundingClientRect()
          return { a: b.width * b.height, x: b.left + b.width / 2, y: b.top + b.height / 2, id: el.getAttribute('data-group') }
        })
        .filter((p) => p.a > 16)
        .sort((p, q) => q.a - p.a)
        .slice(0, 4)
    },
    [VISIBLE],
  )
  ok(counties.length > 0, `${label}: a county shape is on the map`)
  let places = null
  for (const c of counties) {
    await press(page, c.x, c.y, touch)
    await page.waitForTimeout(700)
    places = await page.locator('[data-testid="county-places"]').first().textContent().catch(() => null)
    if (places) break
  }
  const after = scopeOf(page)
  ok(!!places, `${label}: a county ${touch ? 'tap' : 'click'} shows [data-testid="county-places"] (${(places ?? '').replace(/\s+/g, ' ').slice(0, 80)})`)
  ok(after.city === before.city && after.path === before.path && after.state === before.state, `${label}: the county ${touch ? 'tap' : 'click'} does not change city (${after.city})`)
  await shot(page, `${label}-county-places`)
}

async function viewportPass(label, opts, touch) {
  const ctx = await browser.newContext(opts)
  const page = await ctx.newPage()
  console.log(`\n${label}`)
  if (run('home')) await homeDrill(page, `${label} home`, touch)
  if (run('topic')) {
    console.log(`\n${label} ${TOPIC}`)
    if (await openNational(page, TOPIC)) {
      const before = await assertStateDrill(page, `${label} topic`, touch)
      if (before) await assertBack(page, `${label} topic`, before)
    }
  }
  if (run('county')) {
    console.log(`\n${label} ${TOPIC}?state=AL&city=Birmingham`)
    await countyPlaces(page, `${label} county`, touch)
  }
  if (run('datacenters')) {
    console.log(`\n${label} /stories/data-centers`)
    if (await openNational(page, '/stories/data-centers')) {
      const before = await assertStateDrill(page, `${label} data-centers`, touch)
      if (before) await assertBack(page, `${label} data-centers`, before)
    }
  }
  await ctx.close()
}

/**
 * #1690: the home page on a 390x844 phone (touch, mobile). The map follows the headline inside the first screen, the paragraph
 * of counts sits under it, and every state too small to tap has a labelled button (>= 24x24, 44px tall) that drills
 * the map the way a tap on a large state does. Hooks: `#home-story-dc`, `svg[data-national-grid]`, `.home-story-basis`,
 * `[data-testid="small-state-row"] button[data-small-state]`.
 */
async function home1690() {
  const VH = 844
  const ctx = await browser.newContext({ viewport: { width: 390, height: VH }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 })
  const page = await ctx.newPage()
  console.log('\n[#1690] Phone 390x844 / (map first, counts under it, small-state buttons)')
  await page.goto(base + '/', { waitUntil: 'networkidle', timeout: 120_000 })
  const sel = 'svg[data-national-grid="ready"]'
  const mapUp = await page.waitForSelector(`${sel} :is(rect,path)[data-state]`, { timeout: 60_000 }).then(() => true, () => false)
  ok1690(mapUp, 'the national map is drawn')
  if (!mapUp) {
    await ctx.close()
    return
  }
  await page.waitForTimeout(1200)
  const m = await page.evaluate((sel) => {
    const box = (el) => {
      if (!el) return null
      const b = el.getBoundingClientRect()
      return { top: b.top + window.scrollY, bottom: b.bottom + window.scrollY, width: b.width, height: b.height }
    }
    return {
      scrollY: window.scrollY,
      headline: box(document.querySelector('#home-story-dc')),
      map: box(document.querySelector(sel)),
      basis: box(document.querySelector('.home-story-card .home-story-basis')),
      coverage: box(document.querySelector('.home-story-card [data-testid="coverage-line"]')),
    }
  }, sel)
  ok1690(m.scrollY === 0, 'measured at the top of the page')
  ok1690(m.headline && m.map && m.headline.bottom <= m.map.top + 1, `the headline is above the map (headline bottom ${Math.round(m.headline?.bottom)}, map top ${Math.round(m.map?.top)})`)
  ok1690(m.map && m.map.top < VH, `the map's top edge is inside the first screen (top ${Math.round(m.map?.top)} of ${VH})`)
  // The data center card has both lines; a missing one is a failure, not a skip.
  ok1690(!!m.basis && m.basis.top >= m.map.bottom - 1, `the paragraph of counts is under the map (basis top ${Math.round(m.basis?.top)}, map bottom ${Math.round(m.map.bottom)})`)
  ok1690(!!m.coverage && m.coverage.top >= m.map.bottom - 1, `the coverage line is under the map (top ${Math.round(m.coverage?.top)}, map bottom ${Math.round(m.map.bottom)})`)
  await shot(page, 'phone-1690-first-screen')

  // #1763: the document's order is the drawn order (WCAG 2.4.3): headline, map (and the small-state control), subhead/counts,
  // Start, hint. Checked in the DOM and by pressing Tab from the headline's controls to the end of the card.
  const dom = await page.evaluate((sel) => {
    const card = document.querySelector('.home-story-card')
    const pos = (el) => (el ? [...card.querySelectorAll('*')].indexOf(el) : -1)
    return {
      headline: pos(card.querySelector('#home-story-dc')),
      map: pos(document.querySelector(sel)),
      toggle: pos(card.querySelector('[data-testid="small-state-toggle"]')),
      basis: pos(card.querySelector('.home-story-basis')),
      start: pos(card.querySelector('.home-story-start')),
      hint: pos(card.querySelector('.home-story-drill')),
    }
  }, sel)
  const seq = [dom.headline, dom.map, dom.toggle, dom.basis, dom.start, dom.hint]
  ok1690(seq.every((v) => v >= 0) && seq.every((v, i) => i === 0 || v > seq[i - 1]), `the document order is headline, map, small-state control, counts, Start, hint (${seq.join(' < ')})`)
  await page.evaluate(() => document.querySelector('#home-story-dc')?.scrollIntoView())
  await page.evaluate(() => {
    const h = document.querySelector('#home-story-dc')
    const probe = document.createElement('span')
    probe.tabIndex = -1
    probe.id = 'tab-probe-1763'
    h.prepend(probe)
    probe.focus()
  })
  const tabbed = []
  for (let i = 0; i < 40; i++) {
    await page.keyboard.press('Tab')
    const hit = await page.evaluate(() => {
      const a = document.activeElement
      if (!a || !a.closest('.home-story-card')) return 'outside'
      if (a.matches('[data-testid="small-state-toggle"]')) return 'toggle'
      if (a.closest('.home-story-start')) return 'start'
      // #2431: the map's own "How to read this map · data table" disclosure follows the small-state control.
      if (a.closest('.home-story-map details')) return 'table'
      if (a.closest('.home-story-map')) return 'map'
      // The counts' "How we counted" disclosure sits between the map and Start (the document order checked above).
      return a.closest('.home-story-headline') ? 'head' : 'basis'
    })
    if (hit === 'outside') break
    if (tabbed[tabbed.length - 1] !== hit) tabbed.push(hit)
  }
  await page.evaluate(() => document.getElementById('tab-probe-1763')?.remove())
  const rank = { head: 0, map: 1, toggle: 2, table: 2, basis: 3, start: 4 }
  ok1690(tabbed.includes('start') && tabbed.every((t, i) => i === 0 || rank[t] >= rank[tabbed[i - 1]]), `Tab goes headline controls, map, small-state control, Start, without going back (${tabbed.join(' > ')})`)

  // The sticky Start control has a solid backdrop the card's width: no card text shows beside or behind it.
  const sticky = await page.evaluate(() => {
    const el = document.querySelector('.home-story-card .home-story-actions')
    const card = document.querySelector('.home-story-card')
    if (!el || !card) return null
    const b = el.getBoundingClientRect()
    const c = card.getBoundingClientRect()
    const cs = getComputedStyle(el)
    const start = el.querySelector('a, button')?.getBoundingClientRect()
    // Points inside the backdrop, to the right of the Start control and just above it.
    const pts = []
    for (const fx of [0.9, 0.97]) for (const y of [b.top + 4, b.top + b.height / 2, b.bottom - 4]) pts.push([b.left + b.width * fx, y])
    const tops = pts.map(([x, y]) => {
      const hit = document.elementsFromPoint(x, y)[0]
      return { inside: !!hit && (hit === el || el.contains(hit)), tag: hit?.tagName, cls: String(hit?.className ?? '').slice(0, 40) }
    })
    const sticks = cs.position === 'sticky'
    const startLink = el.querySelector('a.home-story-start')?.getAttribute('href') ?? null
    return { top: b.top, startLink, left: b.left, right: b.right, cardLeft: c.left, cardRight: c.right, bg: cs.backgroundColor, sticks, tops, startRight: start?.right ?? 0 }
  })
  if (sticky) {
    ok1690(sticky.sticks, 'the Start block is position: sticky')
    ok1690(m.map.bottom <= sticky.top + 1, `the whole map is in the first screen, clear of the pinned Start block (map bottom ${Math.round(m.map.bottom)}, Start top ${Math.round(sticky.top)})`)
    ok1690(Math.abs(sticky.left - sticky.cardLeft) <= 1 && Math.abs(sticky.right - sticky.cardRight) <= 1, `the Start backdrop spans the card's width (${Math.round(sticky.left)}-${Math.round(sticky.right)} of ${Math.round(sticky.cardLeft)}-${Math.round(sticky.cardRight)})`)
    ok1690(sticky.bg !== 'rgba(0, 0, 0, 0)' && !/, 0\)$/.test(sticky.bg), `the Start backdrop is solid (${sticky.bg})`)
    ok1690(sticky.tops.every((t) => t.inside), `nothing but the Start backdrop is on top beside the Start control (${sticky.tops.filter((t) => !t.inside).map((t) => `${t.tag}.${t.cls}`).join(', ') || 'ok'})`)
  } else ok1690(false, 'the Start actions block is on the page')

  // Small states: a closed disclosure under the map; a tap opens it; every state drawn under 24px has a real button.
  const toggle = page.locator('[data-testid="small-state-toggle"]')
  ok1690((await toggle.count()) === 1, 'the "States that are small on this map" toggle exists')
  const row = page.locator('[data-testid="small-state-row"] button[data-small-state]')
  ok1690((await toggle.getAttribute('aria-expanded')) === 'false', 'the toggle starts closed (aria-expanded false)')
  ok1690(!(await page.locator('[data-testid="small-state-row"]').isVisible()), 'the list of small states is not shown while closed')
  await toggle.scrollIntoViewIfNeeded()
  await page.waitForTimeout(400)
  const tb = await toggle.boundingBox()
  ok1690(!!tb && tb.height >= 44, `the toggle is at least 44px tall (${Math.round(tb?.height)}px)`)
  await page.touchscreen.tap(tb.x + tb.width / 2, tb.y + tb.height / 2)
  await page.waitForTimeout(400)
  ok1690((await toggle.getAttribute('aria-expanded')) === 'true', 'a tap on the toggle opens it (aria-expanded true)')
  const n = await row.count()
  ok1690(n > 0, `the open list has buttons (${n})`)
  const tiny = await page.evaluate((sel) => {
    const per = {}
    for (const el of document.querySelector(sel).querySelectorAll(':is(rect,path)[data-state]')) {
      const b = el.getBoundingClientRect()
      if (b.width < 0.5) continue
      const c = (per[el.getAttribute('data-state')] ??= { l: 1e9, t: 1e9, r: -1e9, b: -1e9 })
      c.l = Math.min(c.l, b.left); c.t = Math.min(c.t, b.top); c.r = Math.max(c.r, b.right); c.b = Math.max(c.b, b.bottom)
    }
    // 24px, the rule's own number. The boxes inside an outline cover a little less than the outline the app measures, so
    // this list can be a little longer than the app's; a state listed here with no button is worth a look either way.
    return Object.entries(per).filter(([, c]) => c.r - c.l < 24 || c.b - c.t < 24).map(([k]) => k)
  }, sel)
  const codes = await row.evaluateAll((els) => els.map((e) => e.getAttribute('data-small-state')))
  ok1690(tiny.length > 0, `at 390 wide at least one state is drawn under 24px (${tiny.length}: ${tiny.join(' ')})`)
  ok1690(tiny.every((c) => codes.includes(c)), `every state drawn under 24px has a button (under 24px: ${tiny.join(' ') || 'none'}; buttons: ${codes.join(' ')})`)
  for (const code of codes) {
    const b = await row.nth(codes.indexOf(code)).boundingBox()
    ok1690(!!b && b.width >= 24 && b.height >= 24, `${code}: the button is at least 24x24 (${Math.round(b?.width)}x${Math.round(b?.height)})`)
    ok1690(!!b && b.height >= 44, `${code}: the button is at least 44px tall`)
  }
  const isButton = await row.evaluateAll((els) => els.every((e) => e.tagName === 'BUTTON'))
  ok1690(isButton, 'the small-state controls are real <button>s')

  // A tap on a small state's button drills the map, as a tap on a large state does. The story's path is the one the card's
  // own Start link goes to, so this still tests the tap if the home page's first story changes.
  const startPath = sticky?.startLink ? new URL(sticky.startLink, base).pathname : null
  ok1690(!!startPath, `the card's Start link has a path (${startPath})`)
  const code = codes.includes('RI') ? 'RI' : codes[0]
  if (code && startPath) {
    const btn = page.locator(`[data-testid="small-state-row"] button[data-small-state="${code}"]`)
    await btn.scrollIntoViewIfNeeded()
    await page.waitForTimeout(400)
    const b = await btn.boundingBox()
    await page.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2)
    // #2304/#2431: a tap drills the map on the home page (`?map_state=`), flying into the state's counties; its story is the bar's link.
    const at = (u) => new URL(u.toString())
    await page.waitForURL((u) => at(u).searchParams.get('map_state') === code, { timeout: 8000 }).catch(() => {})
    const u = new URL(page.url())
    ok1690(u.pathname === '/' && u.searchParams.get('map_state') === code, `tap the ${code} button drills the map into ${code} on the home page (${here(page)}, expected /?map_state=${code})`)
    await page.waitForSelector(`.map-drill-bar[data-map-drill="${code}"]`, { timeout: 8000 }).catch(() => {})
    ok1690((await page.locator(`.map-drill-bar[data-map-drill="${code}"]`).count()) === 1, `...and the Back bar names ${code}`)
  }
  await ctx.close()
}

const contract = !only || ['home', 'topic', 'county', 'datacenters'].some((name) => only.split(',').includes(name))
if (contract) {
  for (const [label, desc] of [
    ['Pixel 7', devices['Pixel 7']],
    ['iPhone 13', devices['iPhone 13']],
  ]) {
    const { defaultBrowserType: _engine, ...opts } = desc
    await viewportPass(label, opts, true)
  }
  await viewportPass('Desktop 1440x900', { viewport: { width: 1440, height: 900 } }, false)
}
if (only && only.split(',').includes('phone1690')) await home1690()
await browser.close()
if (count1690) console.log(`\n[#1690] ${count1690 - fail1690} of ${count1690} items passed${fail1690 ? `, ${fail1690} FAILED` : ''}.`)
if (failures) console.error(`\n${failures} map-tap check(s) failed.`)
if (failures || fail1690) process.exit(1)
console.log('\nA state tap drills the map in place. Back clears it. A county click lists places without changing the city.')
