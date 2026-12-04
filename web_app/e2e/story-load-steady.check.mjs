// A story holds still while it loads (#1731): the screen a link names is the screen in view from the first frame, and on a
// phone it is built once.
//
// A story mounts every screen, then leaves out the ones with nothing on record as each request answers. Before #1731 two
// things followed from that on every load:
//   - the screen in view was kept as a position in the list, so each time a screen dropped out the position pointed at a
//     neighbour (Overview, then "Over time") until a later pass corrected it. The bottom bar named the wrong screen and the
//     phone layout fitted the wrong one; the screen the reader was looking at waited, unfitted, for seconds in WebKit;
//   - the whole list of screens was rebuilt each time, so every chart was mounted two or three times over.
//
// On two phone profiles and a desktop this opens a link to one screen, records the page on every animation frame from the
// first frame, and fails unless:
//   - no screen other than the linked one is ever marked as the one in view (`data-live`);
//   - the linked screen is marked from the first frame it exists, and the mark is never taken off it (a MutationObserver
//     counts that, because a mark taken off and put back inside one frame still resets the screen's phone fit);
//   - on the phone profiles, the linked screen's element is the same element at the end as at the start (on a desktop the
//     pinned layout has to rebuild the list when a screen drops, so there the count is printed, not checked). Elements are
//     counted as they are added, so two rebuilds inside one frame are two;
//   - a screen dropped out while the page was watched. With no drop none of the above was put to the test, so the check
//     fails and asks for a place whose story loses screens;
//   - no script error is raised while it loads. That includes "ResizeObserver loop completed with undelivered
//     notifications", which WebKit raised once on every desktop load: two observers on the title bar did their work inside
//     the callback (one set every screen's height, the other re-set every pin), which changes sizes while the browser is
//     still handing size changes out. Both now do it on the next frame.
//
//   node e2e/story-load-steady.check.mjs [--base http://localhost:5173] [--link "/stories/data-centers?state=OR&screen=sites"]
//                                        [--browser chromium|firefox|webkit]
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
const target = new URL(link, base).searchParams.get('screen')
if (!target) {
  console.error('The link must name a screen (?screen=<id>).')
  process.exit(1)
}
/** A device profile the engine accepts: Firefox refuses `isMobile`. */
const forEngine = ({ isMobile, defaultBrowserType, ...rest }) => (engine === 'firefox' ? rest : { ...rest, isMobile })

const PROFILES = [
  ['Pixel 7', forEngine(devices['Pixel 7']), true],
  ['iPhone 13', forEngine(devices['iPhone 13']), true],
  ['desktop 1440x900', { viewport: { width: 1440, height: 900 } }, false],
]
/** How long the page is recorded after it opens: the story's requests have answered well inside this. */
const WATCH_MS = 9000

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

for (const [name, profile, phone] of PROFILES) {
  const ctx = await browser.newContext(profile)
  const page = await ctx.newPage()
  const errors = []
  page.on('pageerror', (err) => errors.push(String(err.message ?? err).slice(0, 160)))
  // The recorder runs in the page, on the page's own frames, and reads two small things per frame (which screens are
  // marked, and whether the linked screen's element is one it has seen): nothing is cloned and no text is read.
  await page.addInitScript((target) => {
    const rec = { live: [], builds: 0, firstSeen: null, firstLive: null, frames: 0 }
    window.__steady = rec
    // Every time the mark is taken off the linked screen, painted or not: taking it off resets that screen's phone fit and
    // replays what plays on arrival, even when it is put back before the next frame.
    rec.unmarks = 0
    new MutationObserver((records) => {
      // A record whose old value was set is the mark coming off (it is only ever set to one value). The element may carry
      // it again by the time this runs, so the record is counted, not the element's state now.
      for (const r of records) if (r.oldValue != null && r.target.getAttribute('data-screen') === target) rec.unmarks++
    }).observe(document, { subtree: true, attributes: true, attributeFilter: ['data-live'], attributeOldValue: true })
    const seen = new WeakSet()
    const note = (el) => {
      if (seen.has(el)) return
      seen.add(el)
      rec.builds++
    }
    // The linked screen's element, counted when it is added: a list rebuilt twice inside one frame is two builds.
    const sel = `[data-screen="${target}"]`
    new MutationObserver((records) => {
      for (const r of records)
        for (const n of r.addedNodes) {
          if (n.nodeType !== 1) continue
          if (n.matches(sel)) note(n)
          else for (const el of n.querySelectorAll(sel)) note(el)
        }
    }).observe(document, { subtree: true, childList: true })
    rec.screens = []
    const tick = () => {
      rec.frames++
      const now = Math.round(performance.now())
      const el = document.querySelector(`[data-screen="${target}"]`)
      if (el) {
        if (rec.firstSeen == null) rec.firstSeen = now
        note(el)
        if (rec.firstLive == null && el.hasAttribute('data-live')) rec.firstLive = now
      }
      const live = [...document.querySelectorAll('[data-screen][data-live]')].map((e) => e.getAttribute('data-screen')).join('+')
      const last = rec.live[rec.live.length - 1]
      if (live && (!last || last[1] !== live)) rec.live.push([now, live])
      // How many screens the story has, each time that changes.
      const n = document.querySelectorAll('[data-screen]').length
      if (n && rec.screens[rec.screens.length - 1] !== n) rec.screens.push(n)
      requestAnimationFrame(tick)
    }
    requestAnimationFrame(tick)
  }, target)
  await page.goto(base + link, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector(`[data-screen="${target}"]`, { timeout: 30000 })
  await page.waitForTimeout(WATCH_MS)
  const rec = await page.evaluate(() => window.__steady)
  const said = rec.live.map(([t, id]) => `${id} at ${t}ms`).join(', ')
  const others = rec.live.filter(([, id]) => id !== target)

  // A handful of frames is enough to know the recorder ran: a heavy page in a software-rendered WebKit draws few a second.
  check(`${name}: the page was recorded`, rec.frames >= 10 && rec.firstSeen != null, `${rec.frames} frames`)
  check(`${name}: no screen but "${target}" is ever marked as the one in view`, rec.live.length > 0 && others.length === 0, said || 'no screen was marked')
  check(
    `${name}: "${target}" is marked from the first frame it exists`,
    rec.firstLive != null && rec.firstLive - rec.firstSeen <= 50,
    rec.firstLive == null ? 'never marked' : `marked ${rec.firstLive - rec.firstSeen}ms after it first existed`,
  )
  check(`${name}: once marked, "${target}" keeps its mark`, rec.unmarks === 0, `taken off ${rec.unmarks} time${rec.unmarks === 1 ? '' : 's'}`)
  // Without a drop, the position of the linked screen never changed and nothing above was put to the test.
  const most = Math.max(0, ...rec.screens)
  const end = rec.screens[rec.screens.length - 1] ?? 0
  check(`${name}: a screen dropped out while the page was watched`, end > 0 && end < most, `the story had ${rec.screens.join(', then ') || 'no'} screens: use a place whose story loses screens`)
  check(`${name}: no script error while the story loads`, errors.length === 0, [...new Set(errors)].join(' | '))
  if (phone) check(`${name}: the "${target}" screen is built once`, rec.builds === 1, `built ${rec.builds} times`)
  else console.log(`note ${name}: the "${target}" screen was built ${rec.builds} time${rec.builds === 1 ? '' : 's'} (the pinned layout rebuilds the list when a screen drops out)`)
  await ctx.close()
}

await browser.close()
console.log(`\n${checked} checked, ${failures} failed (${engine})`)
process.exit(failures ? 1 : 0)
