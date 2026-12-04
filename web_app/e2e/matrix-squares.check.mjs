// Square charts on a phone (#1727): every square is drawn in its own place, in every browser engine.
//
// A chart of squares (UnitMatrixChart) draws one square per record. Before #1727 each square was placed with a CSS
// transform in pixels. The phone layout shrinks the figure with CSS zoom, and Safari's engine (WebKit) applied that zoom
// to the pixel offsets as well as to the chart's box, so the squares landed on top of each other: Oregon's 37 operating
// sites were one solid block.
//
// On two phone profiles and a desktop this opens a screen that draws squares and fails unless:
//   - no two squares overlap;
//   - every square is inside the chart's box;
//   - the same holds after the grouping is changed (when the chart has a grouping toggle).
// On the two phone profiles it also records the chart after every painted frame, from the first one that shows squares
// (#1731), and fails unless:
//   - it is never drawn at a width the page does not have (never the 540 fallback on a phone);
//   - it is painted at one width: the phone layout's zoom is on it in the first frame that shows it. A second width is
//     accepted only when the headline above the chart changed height in the same frame or one of the three before it
//     (a headline that arrives after the chart changes the room, and the layout has to follow), one width for one
//     change. Any other new width fails;
//   - no square is seen sliding without a regrouping;
//   - the squares are at rest within two seconds of the first frame that shows them.
// A frame is read at the last step before it is painted: the recorder resizes a hidden probe in each animation callback
// and reads the chart in the probe's ResizeObserver callback, which the browser runs after every animation callback and
// layout of that frame. What is read is what the reader saw, not a state the page passed through on the way.
// It also prints how far apart the squares are, and whether they were seen moving after a regrouping (a note: the
// slide is an effect, the places are the fact).
//
//   node e2e/matrix-squares.check.mjs [--base http://localhost:5173] [--link "/stories/data-centers?state=OR&screen=sites"]
//                                     [--browser chromium|firefox|webkit]
//
// Run by hand: no CI job runs the e2e checks. Exits 1 on a failure. Needs the app (and its API) running; it reads the
// page, it changes nothing. Firefox has no phone emulation, so there the phone profiles are a phone-sized touch window.
import { chromium, firefox, webkit, devices } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const link = arg('link', '/stories/data-centers?state=OR&screen=sites')
const engine = arg('browser', 'chromium')
const screen = new URL(link, base).searchParams.get('screen')
const SCREEN = screen ? `[data-screen="${screen}"]` : '[data-screen]'
/** A device profile the engine accepts: Firefox refuses `isMobile`. */
const forEngine = ({ isMobile, defaultBrowserType, ...rest }) => (engine === 'firefox' ? rest : { ...rest, isMobile })

const PROFILES = [
  ['Pixel 7', forEngine(devices['Pixel 7'])],
  ['iPhone 13', forEngine(devices['iPhone 13'])],
  ['desktop 1440x900', { viewport: { width: 1440, height: 900 } }],
]

// Software GL: on some machines (WSL after a restart) headless Chromium produces no frames with the default GPU path.
const browser = engine === 'firefox' ? await firefox.launch() : engine === 'webkit' ? await webkit.launch() : await chromium.launch({ args: ['--use-gl=swiftshader', '--disable-gpu', '--disable-software-rasterizer'] })
let failures = 0
let checked = 0
const check = (label, ok, detail) => {
  checked++
  if (!ok) failures++
  console.log(`${ok ? 'ok   ' : 'FAIL '} ${label}${ok || !detail ? '' : `: ${detail}`}`)
}

/** The squares as drawn: how many, how many pairs overlap, how many are outside the chart's box, and their spacing. */
const measure = (page) =>
  page.evaluate((SCREEN) => {
    const els = [...document.querySelectorAll(`${SCREEN} rect.sc-sq`)]
    if (!els.length) return null
    const box = els[0].ownerSVGElement.getBoundingClientRect()
    const sq = els.map((e) => e.getBoundingClientRect())
    // Overlap: the two boxes share more than half a pixel each way (squares that touch don't count).
    let overlaps = 0
    let worst = null
    for (let i = 0; i < sq.length; i++) {
      for (let j = i + 1; j < sq.length; j++) {
        const w = Math.min(sq[i].right, sq[j].right) - Math.max(sq[i].left, sq[j].left)
        const h = Math.min(sq[i].bottom, sq[j].bottom) - Math.max(sq[i].top, sq[j].top)
        if (w > 0.5 && h > 0.5) {
          overlaps++
          if (!worst || w * h > worst.area) worst = { area: w * h, w: Math.round(w * 10) / 10, of: Math.round(sq[i].width * 10) / 10 }
        }
      }
    }
    const outside = sq.filter((r) => r.left < box.left - 1 || r.top < box.top - 1 || r.right > box.right + 1 || r.bottom > box.bottom + 1).length
    // Spacing: the smallest step between two squares in one row.
    let step = null
    for (const a of sq) for (const b of sq) if (a !== b && Math.abs(a.top - b.top) < 0.5 && b.left > a.left) step = Math.min(step ?? Infinity, b.left - a.left)
    return { n: sq.length, overlaps, worst, outside, width: Math.round(sq[0].width * 10) / 10, step: step == null ? null : Math.round(step * 10) / 10, first: [Math.round(sq[0].left * 10) / 10, Math.round(sq[0].top * 10) / 10] }
  }, SCREEN)

/**
 * Installed before the page runs: waits for the first square, then reads a few numbers per frame (never the chart's text
 * or a clone). Each frame is read just before it is painted. Two simpler places to read were both wrong:
 *   - inside an animation callback, the chart is as it stood before the page's own callbacks (the phone layout's among
 *     them) had run for that frame;
 *   - in a message handled after the frame, another task may already have changed the page for the next one.
 * So each animation callback resizes a hidden probe, and the read is the probe's ResizeObserver callback: the browser
 * runs it after every animation callback and the layout of that same frame, and paints next.
 */
const RECORDER = (SCREEN) => {
  const rec = { t0: null, frames: [], done: false }
  window.__rec = rec
  let prev = null
  const probe = document.createElement('div')
  probe.style.cssText = 'position:fixed;left:0;top:0;width:1px;height:1px;visibility:hidden;pointer-events:none'
  new ResizeObserver(() => read(performance.now())).observe(probe)
  let tall = false
  const tick = () => {
    if (rec.done) return
    if (!probe.isConnected && document.documentElement) document.documentElement.appendChild(probe)
    tall = !tall
    probe.style.height = tall ? '2px' : '1px'
    requestAnimationFrame(tick)
  }
  const read = (now) => {
    if (rec.done) return
    const first = rec.t0 == null ? document.querySelector(`${SCREEN} rect.sc-sq`) : null
    if (rec.t0 == null && first) rec.t0 = now
    if (rec.t0 != null) {
      const svg = (first ?? document.querySelector(`${SCREEN} rect.sc-sq`))?.ownerSVGElement
      if (svg) {
        const sqs = svg.querySelectorAll('rect.sc-sq')
        const box = svg.getBoundingClientRect()
        const a = sqs[0].getBoundingClientRect()
        const b = sqs[sqs.length - 1].getBoundingClientRect()
        const host = svg.parentElement
        const f = {
          t: now - rec.t0,
          vb: Number((svg.getAttribute('viewBox') || '').split(' ')[2]),
          host: host ? host.clientWidth : 0,
          zoom: svg.closest('[data-fit-zoom]')?.style.zoom || '',
          // The headline over the panel: when it grows a line, the panel has less room.
          head: Math.round(svg.closest('[data-screen]')?.querySelector('.stance-head')?.getBoundingClientRect().height ?? 0),
          w: Math.round(box.width * 10) / 10,
          // Offsets from the chart's own corner, so a page scroll is not a slide.
          o: [a.left - box.left, a.top - box.top, b.left - box.left, b.top - box.top].map((v) => Math.round(v * 10) / 10),
        }
        // Sliding: the squares moved inside the chart while its drawing, zoom and size did not change.
        f.slide = !!prev && prev.vb === f.vb && prev.zoom === f.zoom && prev.w === f.w && prev.o.some((v, i) => Math.abs(v - f.o[i]) > 0.3)
        f.moved = !prev || prev.vb !== f.vb || prev.zoom !== f.zoom || prev.w !== f.w || prev.o.some((v, i) => Math.abs(v - f.o[i]) > 0.3)
        rec.frames.push(f)
        prev = f
      }
    }
  }
  requestAnimationFrame(tick)
}

for (const [name, profile] of PROFILES) {
  const context = await browser.newContext(profile)
  const page = await context.newPage()
  const isPhone = name !== 'desktop 1440x900'
  if (isPhone) await page.addInitScript(RECORDER, SCREEN)
  await page.goto(base + link, { waitUntil: 'domcontentloaded' })
  try {
    await page.waitForSelector(`${SCREEN} rect.sc-sq`, { timeout: 45_000 })
  } catch {
    check(`${name}: the screen draws squares`, false, 'no square was drawn: is the app running at ' + base + ', and does this screen draw squares for the place?')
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

  if (isPhone) {
    const rec = await page.evaluate(() => {
      window.__rec.done = true
      return window.__rec
    })
    const fr = rec.frames
    if (!fr.length) check(`${name}: the chart was recorded`, false, 'no frame was recorded')
    else {
      const real = new Set(fr.map((f) => f.host).filter((w) => w > 0))
      const widths = [...new Set(fr.map((f) => f.vb))]
      const stray = widths.filter((w) => !real.has(w))
      const lastMove = fr.reduce((t, f) => (f.moved ? f.t : t), 0)
      const slides = fr.filter((f) => f.slide)
      // The frames in which the headline over the panel changed height, after the chart was first drawn.
      const headAt = fr.map((f, i) => (i > 0 && f.head !== fr[i - 1].head ? i : -1)).filter((i) => i >= 0)
      const headChanges = headAt.length
      // Every later width has to be explained: the headline changed height in that frame or one of the three before it,
      // and a change of the headline explains one width, not two.
      const spent = new Set()
      const unexplained = []
      fr.forEach((f, i) => {
        if (i === 0 || f.vb === fr[i - 1].vb) return
        const by = headAt.find((h) => !spent.has(h) && h <= i && i - h <= 3)
        if (by == null) unexplained.push(f)
        else spent.add(by)
      })
      console.log(
        `      ${name}: ${fr.length} frames; chart widths ${widths.join(' then ')}; page widths ${[...real].join(', ')}; headline height changed ${headChanges} time${headChanges === 1 ? '' : 's'} after the first draw; last movement at ${Math.round(lastMove)}ms; ${slides.length} frames sliding`,
      )
      check(`${name}: the chart is only drawn at a width the page has`, stray.length === 0, `drawn at ${stray.join(', ')}, the page was ${[...real].join(', ')} wide`)
      // The phone layout's zoom is on the chart in the first frame that shows it, so it is painted at one width. When the
      // headline above arrives a frame later and takes another line, the panel has less room and the layout follows:
      // that width is accepted, and no other.
      check(
        `${name}: the chart is painted at one width; a new width only follows a change of the headline above it`,
        unexplained.length === 0,
        `${unexplained.length} new width${unexplained.length === 1 ? '' : 's'} with no change of the headline just before (widths ${widths.join(' then ')}; ${headChanges} headline change${headChanges === 1 ? '' : 's'})`,
      )
      // What was painted, frame by frame, when that fails: time since the first draw, the chart's own width, its box's
      // width, the zoom and the headline's height.
      if (unexplained.length) {
        const steps = fr.filter((f, i) => i === 0 || f.vb !== fr[i - 1].vb || f.zoom !== fr[i - 1].zoom || f.head !== fr[i - 1].head || f.host !== fr[i - 1].host)
        for (const f of steps.slice(0, 8)) console.log(`        ${String(Math.round(f.t)).padStart(5)}ms drawn for ${f.vb}, box ${f.host}, zoom ${f.zoom || 'none'}, headline ${f.head}px`)
      }
      check(`${name}: no square slides without a regrouping`, slides.length === 0, `${slides.length} frames, first at ${slides[0] && Math.round(slides[0].t)}ms`)
      check(`${name}: the squares are at rest within 2s of the first draw`, lastMove <= 2000, `still moving at ${Math.round(lastMove)}ms`)
    }
  }

  const m = await measure(page)
  console.log(`      ${name}: ${m.n} squares, each ${m.width}px wide, ${m.step ?? '?'}px apart`)
  check(`${name}: the chart has squares to compare`, m.n >= 2, `${m.n} drawn: pass --link for a screen with more`)
  check(`${name}: no two squares overlap`, m.overlaps === 0, m.worst && `${m.overlaps} pairs overlap; the worst share ${m.worst.w}px of a ${m.worst.of}px square`)
  check(`${name}: every square is inside the chart`, m.outside === 0, `${m.outside} of ${m.n} are outside its box`)

  // Regroup, when the chart offers another grouping: the squares move, and still don't overlap when they come to rest.
  const toggle = page.locator(`${SCREEN} button[aria-pressed="false"]`).first()
  if ((await toggle.count()) && (await toggle.isVisible())) {
    await toggle.scrollIntoViewIfNeeded()
    await toggle.click()
    await page.waitForTimeout(120)
    const mid = await measure(page)
    await page.waitForTimeout(1800)
    const end = await measure(page)
    if (!end) check(`${name}: the squares are still drawn after regrouping`, false)
    else {
      const slid = mid && (mid.first[0] !== end.first[0] || mid.first[1] !== end.first[1] || mid.step !== end.step)
      console.log(`      ${name}: after regrouping ${end.n} squares, ${end.step ?? '?'}px apart; seen moving: ${slid ? 'yes' : 'no'}`)
      check(`${name}: no two squares overlap after regrouping`, end.overlaps === 0, end.worst && `${end.overlaps} pairs overlap; the worst share ${end.worst.w}px of a ${end.worst.of}px square`)
      check(`${name}: every square is inside the chart after regrouping`, end.outside === 0, `${end.outside} of ${end.n} are outside its box`)
    }
  } else {
    console.log(`      ${name}: no other grouping to switch to here`)
  }
  await context.close()
}
await browser.close()
console.log(`\n${checked} checked, ${failures} failed`)
process.exit(failures || checked === 0 ? 1 : 0)
