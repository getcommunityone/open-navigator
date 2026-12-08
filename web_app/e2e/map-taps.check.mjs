// Story map check (#1277; replaces the #1229 tap-card check). The owner, 27 Nov 2026: "Change to not have popup — nothing
// on mobile. On desktop make the video start playing automatically with the card in the bottom left and no play button.
// Make it more obvious to click to drill down on the chart for that state using the box."
//
//   Phones (Pixel 7, iPhone 13): no card ever; the hint "Tap a state to open its story" shows under the map; a tap on a
//   state opens its story (the Overview narrows); on the county map a tap only lights that county.
//   Desktop (1440x900): hovering a state outlines it and shows ONE card beside the map (never over it: the home page's
//   text column, else the story screen's, at the lower left of its text column, #1768), its recording an iframe
//   whose src has autoplay=1&mute=1; another state swaps it; leaving the map removes it; keyboard focus shows the card with
//   no autoplay; Enter and a click open the state's story.
//
//   node e2e/map-taps.check.mjs [--base http://localhost:5173] [--shots <dir>] [--only box,dot,desktop,phone1690]
//
// #1690 (home page at 390x844): the `phone1690` group checks the map is in the first screen with the headline above it, the
// paragraph of counts is under the map, and the small states sit behind a 44px toggle whose buttons open their story. Its items print with
// "[#1690]" and are counted apart from the older checks, so a new failure can be told from #1722's.
//   node e2e/map-taps.check.mjs --only phone1690
//
// Surfaces: a topic story's state box map (/stories/guns?state=AL), the home page map (/), and the Data Center story's
// Overview dot map and its county map (/stories/data-centers). It reads the page and changes nothing. Exits 1 on any failure.
import { chromium, devices } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const shots = arg('shots', null)
const only = arg('only', null)
const run = (name) => !only || only.split(',').includes(name)
let failures = 0
const ok = (cond, msg) => {
  console.log(`  ${cond ? 'ok  ' : 'FAIL'} ${msg}`)
  if (!cond) failures++
}
// #1690 items: counted and printed apart from the older checks above.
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
// Software GL: on WSL the headless shell's GPU path can stop producing frames (no requestAnimationFrame, screenshots hang).
const browser = await chromium.launch({ args: ['--disable-gpu', '--disable-software-rasterizer', '--use-gl=swiftshader'] })
const here = (page) => page.url().replace(base, '')

// In the page: the map svg on screen for a selector (a story keeps other screens' maps in the DOM, hidden).
const VISIBLE = `(sel) => [...document.querySelectorAll(sel)].find((v) => v.getClientRects().length > 0 && v.getBoundingClientRect().width > 50) ?? null`

/** A point (the shape nearest the state's middle) for every state on the visible map. */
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

/** What the visible map shows: the card (place, iframe src, where it sits), the lit state, the text under the map. */
function mapState(page, sel, readoutSel) {
  return page.evaluate(
    ([sel, readoutSel, visible]) => {
      const svg = eval(visible)(sel)
      const stage = svg?.parentElement
      const scope = svg?.closest('figure') ?? stage?.parentElement ?? document
      const cards = [...document.querySelectorAll('.map-hover-card')].filter((c) => c.getClientRects().length > 0)
      const card = cards[0] ?? null
      const svgBox = svg?.getBoundingClientRect()
      const cb = card?.getBoundingClientRect()
      const lit = [...(svg?.querySelectorAll('[data-active]') ?? [])]
      return {
        cards: cards.length,
        place: card?.querySelector('.qcard-where')?.textContent ?? null,
        quote: card?.querySelector('.qcard-quote')?.textContent?.trim() ?? null,
        iframes: document.querySelectorAll('.map-hover-card iframe').length,
        src: card?.querySelector('iframe')?.getAttribute('src') ?? null,
        playBtn: !!card?.querySelector('.qcard-play-btn'),
        open: card?.querySelector('.map-hover-open, .map-hover-here')?.textContent ?? null,
        // The card never covers the map (#1277): its box and the map's do not overlap.
        offMap: cb && svgBox ? cb.bottom <= svgBox.top + 1 || cb.top >= svgBox.bottom - 1 || cb.right <= svgBox.left + 1 || cb.left >= svgBox.right - 1 : null,
        lit: [...new Set(lit.map((e) => e.getAttribute('data-state')).filter(Boolean))],
        litCount: lit.length,
        outline: !!svg?.querySelector('[data-active-outline]'),
        drillCue: svg?.querySelector('[data-hover-drill-cue]')?.textContent ?? null,
        // The story page's readout sits outside the map's figure/stage since the national view lost its wrapper, so fall back to the document.
        readout: (scope.querySelector(readoutSel) ?? document.querySelector(readoutSel))?.textContent ?? '',
        close: !!document.querySelector('.map-card-close'),
      }
    },
    [sel, readoutSel, VISIBLE],
  )
}

/** Phone box map: the hint shows, no card ever, and each tap opens the tapped state's story. */
async function boxMapPhone(ctx, label, path, storyHref, codes) {
  const page = await ctx.newPage()
  await page.goto(base + path, { waitUntil: 'networkidle', timeout: 120_000 })
  const sel = 'svg[data-map-keys]'
  await page.waitForSelector(`${sel} :is(rect,path)[data-state]`, { timeout: 60_000 })
  await page.waitForTimeout(800)
  console.log(`\n${label} ${path} (state box map)`)
  let r = await mapState(page, sel, 'p.mt-1')
  ok(r.readout.includes('Tap a state to open its story'), `the hint shows under the map ("${r.readout.slice(-40)}")`)
  await shot(page, `${label}-${path}-hint`)
  for (const [n, code] of codes.entries()) {
    // A tap narrows the story to that state's county map, which has no state boxes, so start each tap from the national page.
    if (n > 0) {
      await page.goto(base + path, { waitUntil: 'networkidle', timeout: 120_000 })
      await page.waitForSelector(`${sel} :is(rect,path)[data-state]`, { timeout: 60_000 }).catch(() => {})
    }
    const pts = await statePoints(page, sel)
    if (!pts[code]) {
      ok(false, `${code} is on the map`)
      continue
    }
    await page.touchscreen.tap(pts[code].x, pts[code].y)
    await page.waitForTimeout(250)
    r = await mapState(page, sel, 'p.mt-1')
    ok(r.cards === 0 && r.iframes === 0 && !r.close, `tap ${code}: no card, no player, no Close (${r.cards} cards)`)
    await page.waitForURL((u) => u.toString().replace(base, '').startsWith(storyHref(code)), { timeout: 8000 }).catch(() => {})
    ok(here(page).startsWith(storyHref(code)), `tap ${code} opens its story at once (${here(page)})`)
    await page.waitForTimeout(1500)
    await page.waitForSelector(`${sel} :is(rect,path)[data-state]`, { timeout: 30_000 }).catch(() => {})
  }
  r = await mapState(page, sel, 'p.mt-1')
  ok(r.cards === 0, 'still no card after the story opened')
  await shot(page, `${label}-${path}-after-tap`)
  await page.close()
}

/** Data Center story Overview on a phone: a tap narrows to the state with no card; on the county map a tap lights a county. */
async function dotMapPhone(ctx, label) {
  const page = await ctx.newPage()
  await page.goto(base + '/stories/data-centers', { waitUntil: 'networkidle', timeout: 120_000 })
  console.log(`\n${label} /stories/data-centers (overview dot map and county map)`)
  const start = async () => {
    const s = page.locator('[data-cover] .home-story-start:visible')
    if (await s.count()) {
      await s.first().click()
      await page.waitForTimeout(1200)
    }
  }
  await start()
  const sel = 'svg[data-map="national"]'
  if (!(await page.waitForSelector(`${sel}:visible`, { timeout: 60_000 }).then(() => true, () => false))) {
    ok(false, 'overview dot map shows')
    return page.close()
  }
  let r = await mapState(page, sel, '.stance-map-readout')
  ok(r.readout.includes('Tap a state to open its story'), `the hint shows under the map ("${r.readout}")`)
  await shot(page, `${label}-dotmap-hint`)
  const pts = await statePoints(page, sel)
  await page.touchscreen.tap(pts.TX.x, pts.TX.y)
  await page.waitForTimeout(300)
  r = await mapState(page, sel, '.stance-map-readout')
  ok(r.cards === 0 && r.iframes === 0, `tap TX: no card (${r.cards})`)
  await page.waitForTimeout(800)
  ok(here(page).includes('state=TX'), `tap TX narrows the story at once (${here(page)})`)
  await start()
  const county = 'svg[data-map="county"]'
  if (!(await page.waitForSelector(`${county}:visible [data-box]`, { timeout: 30_000 }).then(() => true, () => false))) {
    ok(false, 'county map shows after narrowing')
    return page.close()
  }
  await page.evaluate(([county, visible]) => eval(visible)(county)?.scrollIntoView({ block: 'center' }), [county, VISIBLE])
  await page.waitForTimeout(1500)
  for (const [fx, fy] of [[0.3, 0.3], [0.7, 0.7], [0.5, 0.5]]) {
    const p = await page.evaluate(
      ([county, visible, fx, fy]) => {
        const svg = eval(visible)(county)
        const box = svg.getBoundingClientRect()
        const tx = box.left + box.width * fx
        const ty = box.top + box.height * fy
        let best = null
        let bd = Infinity
        ;[...svg.querySelectorAll('[data-box]')].forEach((c, i) => {
          const b = c.getBoundingClientRect()
          const dd = (b.left + b.width / 2 - tx) ** 2 + (b.top + b.height / 2 - ty) ** 2
          if (b.width > 0 && dd < bd) {
            bd = dd
            best = { i, x: b.left + b.width / 2, y: b.top + b.height / 2 }
          }
        })
        return best
      },
      [county, VISIBLE, fx, fy],
    )
    await page.touchscreen.tap(p.x, p.y)
    await page.waitForTimeout(500)
    const tapped = await page.evaluate(
      ([county, visible, i]) => eval(visible)(county).querySelectorAll('[data-box]')[i].hasAttribute('data-active'),
      [county, VISIBLE, p.i],
    )
    r = await mapState(page, county, '.stance-map-readout')
    ok(tapped && r.outline && r.cards === 0, `county tap at ${fx},${fy}: that county lit and outlined, no card (${r.readout.slice(0, 50)})`)
  }
  await shot(page, `${label}-countymap`)
  await page.close()
}

/** Desktop hover on any of the maps: bottom-left card with an autoplaying muted iframe, lit state, swap, leave. */
async function hoverChecks(page, sel, readoutSel, a, b, name) {
  let pts = await statePoints(page, sel)
  // Report an empty or short map as a FAIL with context, never crash on pts[a] (#1905).
  const missing = [a, b].filter((c) => !pts[c])
  if (missing.length) {
    ok(false, `${name}: no hover points found for ${missing.join(', ')} (map has ${Object.keys(pts).length} states: ${Object.keys(pts).slice(0, 12).join(' ') || 'none'}; at ${here(page)})`)
    return
  }
  await page.mouse.move(pts[a].x, pts[a].y)
  await page.waitForTimeout(600)
  let r = await mapState(page, sel, readoutSel)
  ok(r.lit.length === 1 && r.lit[0] === a && r.litCount > 1 && r.outline, `hover ${a}: the whole state is lit and outlined (${r.litCount} shapes)`)
  ok(Boolean(r.drillCue && r.drillCue.includes('Click')), `  on-map drill-down pill shows ("${r.drillCue}")`)
  ok(r.cards === 1, `hover ${a}: one card (${r.cards}) · ${r.place}`)
  ok(r.offMap === true, '  the card is beside the map, not over it')
  if (r.src) {
    ok(r.src.includes('youtube-nocookie.com') && r.src.includes('autoplay=1&mute=1') && !r.playBtn, `  its recording autoplays muted, no play button (${r.src.slice(0, 90)})`)
  } else ok(!r.playBtn, '  this passage has no video id: quote only, no play button')
  ok(/^Click .+ to open|^Click to show|^You’re reading/.test(r.open ?? ''), `  it says how to drill in ("${r.open}")`)
  await shot(page, `desktop-${name}-hover-${a}`)
  const firstSrc = r.src
  pts = await statePoints(page, sel)
  await page.mouse.move(pts[b].x, pts[b].y)
  await page.waitForTimeout(600)
  r = await mapState(page, sel, readoutSel)
  ok(r.cards === 1 && r.iframes <= 1 && r.lit[0] === b, `hover ${b}: the card moves to ${b}, one player (${r.iframes}) · ${r.place}`)
  if (firstSrc && r.src) ok(r.src !== firstSrc, '  the video swapped')
  await shot(page, `desktop-${name}-hover-${b}`)
  await page.mouse.move(5, 5)
  // The card stays a moment so the mouse can reach its link, then goes.
  await page.waitForTimeout(900)
  r = await mapState(page, sel, readoutSel)
  ok(r.cards === 0 && r.iframes === 0 && !r.drillCue, 'leaving the map removes the card, its player and the drill-down pill')
}

/** A story screen's state county map on desktop (#1707): town rings are buttons, labels hide on collision, a click narrows or lists places. */
async function countyMapDesktop(ctx) {
  const page = await ctx.newPage()
  await page.goto(base + '/stories/guns?state=AL', { waitUntil: 'networkidle', timeout: 120_000 })
  console.log('\nDesktop 1440x900 /stories/guns?state=AL (county map, #1707)')
  const county = 'svg[data-map="county"]'
  if (!(await page.waitForSelector(`${county}:visible .stance-map-place`, { timeout: 60_000 }).then(() => true, () => false))) {
    const n = await page.locator('svg[data-map="county"]').count()
    ok(false, `county map shows with town rings (county svgs: ${n}; at ${here(page)})`)
    return page.close()
  }
  const rings = await page.evaluate(
    ([county, visible]) => {
      const svg = eval(visible)(county)
      const els = [...svg.querySelectorAll('.stance-map-place')]
      return {
        n: els.length,
        buttons: els.filter((e) => e.getAttribute('role') === 'button' && e.getAttribute('tabindex') === '0' && (e.getAttribute('aria-label') ?? '').length > 3).length,
        circles: els.filter((e) => e.getAttribute('data-kind') === 'town').length,
        squares: els.filter((e) => e.getAttribute('data-kind') === 'school-district').length,
        labels: svg.querySelectorAll('.stance-map-labels text').length,
        sample: els[0]?.getAttribute('aria-label') ?? '',
      }
    },
    [county, VISIBLE],
  )
  ok(rings.n > 0 && rings.buttons === rings.n, `every place ring is a keyboard button named for the place (${rings.buttons} of ${rings.n}; "${rings.sample.slice(0, 60)}")`)
  ok(rings.circles + rings.squares === rings.n, `towns are circles, school districts squares (${rings.circles} circles, ${rings.squares} squares)`)
  ok(rings.labels > 0 && rings.labels <= rings.n, `labels hide where they would collide, never more than rings (${rings.labels} labels for ${rings.n} rings)`)
  // Keyboard: focus the first ring, Enter narrows the story to that place through the URL.
  const first = page.locator(`${county} .stance-map-place[role="button"]`).first()
  await first.focus()
  await page.waitForTimeout(400)
  const name = ((await first.getAttribute('aria-label')) ?? '').split('.')[0]
  ok(await first.evaluate((e) => e === document.activeElement), `a ring takes keyboard focus (${name})`)
  await shot(page, 'desktop-guns-county-ring-focus')
  await page.keyboard.press('Enter')
  await page.waitForTimeout(1500)
  ok(/[?&]city=/.test(page.url()), `Enter on a ring narrows the story to that place through the URL (${here(page)})`)
  await page.close()
}

async function desktop(ctx) {
  const page = await ctx.newPage()
  // The state box map is the national view. With ?state=AL a story opens on that state's county map (the box map is
  // gone), which is what #1905 hit: no TX or AZ to hover. So the box-map checks use /stories/guns; the county map has its own section.
  await page.goto(base + '/stories/guns', { waitUntil: 'networkidle', timeout: 120_000 })
  const sel = 'svg[data-map-keys]'
  await page.waitForSelector(`${sel} :is(rect,path)[data-state]`, { timeout: 60_000 })
  console.log('\nDesktop 1440x900 /stories/guns')
  await hoverChecks(page, sel, 'p.mt-1', 'TX', 'AZ', 'guns')
  // Keyboard: same card and highlight, but never autoplay from focus.
  await page.locator(sel).first().focus()
  await page.waitForTimeout(400)
  let r = await mapState(page, sel, 'p.mt-1')
  // National view has no page state, so focus starts on the first state (useMapKeyboard `initial` falls back to keys[0]).
  const firstState = r.lit[0]
  ok(Boolean(firstState) && r.readout.length > 0, `keyboard focus starts on a state with its readout (${firstState}: ${r.readout.slice(0, 30)})`)
  ok(r.iframes === 0, `  no autoplay from keyboard focus (${r.playBtn ? 'still image with a play button' : 'no player'})`)
  await page.keyboard.press('ArrowRight')
  await page.waitForTimeout(300)
  r = await mapState(page, sel, 'p.mt-1')
  ok(r.lit[0] !== firstState && r.iframes === 0, `ArrowRight moves on, still no autoplay (${r.readout.slice(0, 30)})`)
  await shot(page, 'desktop-guns-keyboard')
  await page.keyboard.press('Escape')
  await page.waitForTimeout(300)
  ok((await mapState(page, sel, 'p.mt-1')).cards === 0, 'Escape hides the card')
  await page.keyboard.press('ArrowRight')
  await page.waitForTimeout(300)
  const target = (await mapState(page, sel, 'p.mt-1')).lit[0]
  await page.keyboard.press('Enter')
  await page.waitForTimeout(1500)
  ok(here(page).includes(`state=${target}`), `Enter opens ${target}'s story (${here(page)})`)
  // Enter opened a state's county map, so go back to the national box map for the click check.
  await page.goto(base + '/stories/guns', { waitUntil: 'networkidle', timeout: 120_000 })
  await page.waitForSelector(`${sel} :is(rect,path)[data-state]`, { timeout: 60_000 })
  const pts = await statePoints(page, sel)
  if (!pts.OR) ok(false, `no click point for OR (map has ${Object.keys(pts).length} states)`)
  else {
    // Approach and settle on the state like a real pointer (as the home check does) so the hover target is set before the click.
    await page.mouse.move(pts.OR.x - 40, pts.OR.y, { steps: 4 })
    await page.mouse.move(pts.OR.x, pts.OR.y, { steps: 4 })
    await page.waitForTimeout(600)
    await page.mouse.click(pts.OR.x, pts.OR.y)
  }
  await page.waitForTimeout(1200)
  ok(here(page).includes('state=OR'), `a click on Oregon opens its story (${here(page)})`)
  await page.close()

  const home = await ctx.newPage()
  await home.goto(base + '/', { waitUntil: 'networkidle', timeout: 120_000 })
  await home.waitForSelector(`${sel} :is(rect,path)[data-state]`, { timeout: 60_000 })
  console.log('\nDesktop 1440x900 / (home)')
  await hoverChecks(home, sel, 'p.mt-1', 'TX', 'VA', 'home')
  // Moving across different bands/boxes within Texas switches the meeting card (#1357).
  const txSpread = await home.evaluate(
    ([sel, visible]) => {
      const svg = eval(visible)(sel)
      const list = [...(svg?.querySelectorAll('rect[data-state="TX"]') ?? [])]
        .map((el) => {
          const b = el.getBoundingClientRect()
          return { x: b.left + b.width / 2, y: b.top + b.height / 2, w: b.width }
        })
        .filter((p) => p.w >= 1)
        .sort((a, b) => a.x - b.x || a.y - b.y)
      if (list.length < 3) return null
      return [list[0], list[Math.floor(list.length / 2)], list[list.length - 1]]
    },
    [sel, VISIBLE],
  )
  if (txSpread) {
    const seenCards = new Set()
    for (const pt of txSpread) {
      await home.mouse.move(pt.x, pt.y)
      await home.waitForTimeout(350)
      const st = await mapState(home, sel, 'p.mt-1')
      seenCards.add(`${st.place ?? ''}|${st.quote ?? ''}|${st.src ?? ''}`)
    }
    ok(seenCards.size > 1, `hovering across TX boxes switches the meeting panel (${seenCards.size} distinct cards)`)
  } else ok(false, 'TX has multiple boxes on the home map')
  // A click on Alabama opens the Alabama story (the owner's report: it didn't).
  let hp = await statePoints(home, sel)
  await home.mouse.move(hp.AL.x - 40, hp.AL.y, { steps: 4 })
  await home.mouse.move(hp.AL.x, hp.AL.y, { steps: 4 })
  await home.waitForTimeout(600)
  await home.mouse.click(hp.AL.x, hp.AL.y)
  await home.waitForTimeout(1200)
  ok(here(home).startsWith('/stories/data-centers?state=AL'), `a click on Alabama on / opens its story (${here(home)})`)
  // #1367: the drill must open Overview, not a mid-story screen left from a prior visit / scroll race.
  {
    const u = new URL(home.url())
    ok(u.searchParams.get('screen') === 'overview', `Alabama drill carries screen=overview (${here(home)})`)
    await home.waitForSelector('.stance-pip-btn, [data-panel]', { timeout: 60_000 })
    await home.waitForTimeout(2500)
    const land = await home.evaluate(() => {
      const pip = [...document.querySelectorAll('.stance-pip-btn')].findIndex((b) => b.getAttribute('aria-current'))
      const eye = document.querySelector('.stance-eyebrow')?.textContent?.trim() ?? ''
      return { pip, eye, screen: new URLSearchParams(location.search).get('screen') }
    })
    ok(land.pip === 0 || land.eye === 'Overview' || land.screen === 'overview', `Alabama drill lands on Overview (pip=${land.pip}, eye=${land.eye}, screen=${land.screen})`)
  }
  // The card's link (in the text column) reaches the same story: hover Texas, cross to the card, click its link.
  await home.goto(base + '/', { waitUntil: 'networkidle', timeout: 120_000 })
  await home.waitForSelector(`${sel} :is(rect,path)[data-state]`, { timeout: 60_000 })
  hp = await statePoints(home, sel)
  await home.mouse.move(hp.TX.x, hp.TX.y)
  await home.waitForTimeout(600)
  const link = home.locator('.map-hover-card a.map-hover-open')
  if (await link.count()) {
    const lb = await link.boundingBox()
    await home.mouse.move(lb.x + 10, lb.y + lb.height / 2, { steps: 8 })
    await home.mouse.click(lb.x + 10, lb.y + lb.height / 2)
    await home.waitForTimeout(1200)
    ok(here(home).startsWith('/stories/data-centers?state=TX'), `the card's "Click Texas" link opens its story (${here(home)})`)
  } else ok(false, 'the card has a "Click Texas to open its story" link')
  await home.close()

  const dc = await ctx.newPage()
  await dc.goto(base + '/stories/data-centers', { waitUntil: 'networkidle', timeout: 120_000 })
  console.log('\nDesktop 1440x900 /stories/data-centers (Overview)')
  const s = dc.locator('[data-cover] .home-story-start:visible')
  if (await s.count()) {
    await s.first().click()
    await dc.waitForTimeout(1200)
  }
  const nat = 'svg[data-map="national"]'
  if (await dc.waitForSelector(`${nat}:visible`, { timeout: 60_000 }).then(() => true, () => false)) {
    await hoverChecks(dc, nat, '.stance-map-readout', 'TX', 'VA', 'datacenters')
    const p2 = await statePoints(dc, nat)
    await dc.mouse.click(p2.TX.x, p2.TX.y)
    await dc.waitForTimeout(1200)
    ok(here(dc).includes('state=TX'), `a click on Texas narrows the story (${here(dc)})`)
  } else ok(false, 'overview dot map shows')
  await dc.close()
}


/**
 * #1690: the home page on a 390x844 phone (touch, mobile). The map follows the headline inside the first screen, the paragraph
 * of counts sits under it, and every state too small to tap has a labelled button (>= 24x24, 44px tall) that opens its story
 * the way a tap on a large state does. Hooks: `#home-story-dc`, `svg[data-national-grid]`, `.home-story-basis`,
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

for (const [label, desc] of [
  ['Pixel 7', devices['Pixel 7']],
  ['iPhone 13', devices['iPhone 13']],
]) {
  // Both on chromium; the descriptors give the viewport, touch and the no-hover / coarse-pointer media.
  const { defaultBrowserType: _engine, ...opts } = desc
  const ctx = await browser.newContext(opts)
  if (run('box')) await boxMapPhone(ctx, label, '/stories/guns', (c) => `/stories/guns?state=${c}`, ['TX', 'OR'])
  if (run('box')) await boxMapPhone(ctx, label, '/', (c) => `/stories/data-centers?state=${c}`, ['TX'])
  if (run('dot')) await dotMapPhone(ctx, label)
  await ctx.close()
}
if (run('phone1690')) await home1690()
if (run('desktop')) {
  const desk = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  await desktop(desk)
  await countyMapDesktop(desk)
  await desk.close()
}
await browser.close()
if (count1690) console.log(`\n[#1690] ${count1690 - fail1690} of ${count1690} items passed${fail1690 ? `, ${fail1690} FAILED` : ''}.`)
if (failures) console.error(`\n${failures} older check(s) failed (see #1722 for the known ones).`)
if (failures || fail1690) process.exit(1)
console.log('\nPhones drill on a tap with no card; desktop hover shows the card beside the map playing the recording.')
