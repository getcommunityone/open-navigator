// Story deep-link check (#1702): a link that names a screen opens that screen and keeps its address.
//
// On a phone the story's screens are as tall as their content, and screens with no data drop out as the data arrives.
// Before #1702 two things went wrong. The address was rewritten to whichever screen was scrolling past while the page
// landed, so the page ended on the right screen while `?screen=` named another, and a copied or reloaded link went
// somewhere else. And the landing was a smooth scroll toward a position measured before the empty screens dropped out,
// so the page could come to rest on another screen, or at the end of the document for the last screen.
//
// For each device and each `?screen=` link this loads the page, waits for it to settle and fails unless:
//   - the address still names the screen asked for;
//   - no other screen was written to the address while loading;
//   - the screen asked for is the one in view (its top is in the upper part of the window).
// A screen the place has no data for is dropped by the story (it then opens on its first screen); such a link is skipped,
// not failed, and the skip is printed.
//
//   node e2e/story-deep-link.check.mjs [--base http://localhost:5173] [--links "<path?query>,<path?query>"] [--repeat 2]
//
// Exits 1 on a mismatch. Needs the app (and its API) running; it reads the page, it changes nothing.
import { chromium, devices } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const links = arg(
  'links',
  [
    '/stories/data-centers?screen=sites',
    '/stories/data-centers?screen=meetings',
    '/stories/data-centers?state=OR&screen=over-time',
    '/stories/data-centers?state=OR&screen=voices',
    '/stories/data-centers?state=TX&screen=verdict',
    // The last screen at state scope: before #1702 it came to rest at the end of the document about one time in three.
    '/stories/data-centers?state=OR&screen=verdict',
  ].join(','),
).split(',')
const repeat = Number(arg('repeat', '2'))

const PROFILES = [
  ['Pixel 7', devices['Pixel 7']],
  ['iPhone 13', devices['iPhone 13']],
  ['desktop 1440x900', { viewport: { width: 1440, height: 900 } }],
]

// Software GL: on some machines (WSL after a restart) headless Chromium produces no frames with the default GPU path.
const browser = await chromium.launch({ args: ['--use-gl=swiftshader', '--disable-gpu', '--disable-software-rasterizer'] })
let failures = 0
let checked = 0

for (const [name, profile] of PROFILES) {
  const context = await browser.newContext(profile)
  // Record every screen written to the address, from the first script on.
  await context.addInitScript(() => {
    window.__screenWrites = []
    for (const k of ['replaceState', 'pushState']) {
      const orig = history[k].bind(history)
      history[k] = function (s, t, url) {
        const m = String(url).match(/[?&]screen=([\w-]+)/)
        if (m) window.__screenWrites.push(m[1])
        return orig(s, t, url)
      }
    }
  })
  for (const link of links) {
    const want = new URL(link, base).searchParams.get('screen')
    for (let run = 1; run <= repeat; run++) {
      const page = await context.newPage()
      await page.goto(base + link, { waitUntil: 'domcontentloaded' })
      // Settled: the screens exist and the page has stopped moving for a second.
      await page.waitForSelector('[data-screen]', { timeout: 30_000 })
      let last = -1
      let still = 0
      for (let i = 0; i < 60 && still < 4; i++) {
        await page.waitForTimeout(250)
        const y = await page.evaluate(() => Math.round(window.scrollY) + document.querySelectorAll('[data-screen]').length * 100_000)
        still = y === last ? still + 1 : 0
        last = y
      }
      await page.waitForTimeout(1500)
      const r = await page.evaluate((want) => {
        const sec = document.querySelector(`[data-screen="${want}"]`)
        return {
          screen: new URLSearchParams(location.search).get('screen'),
          exists: !!sec,
          top: sec ? Math.round(sec.getBoundingClientRect().top) : null,
          bottom: sec ? Math.round(sec.getBoundingClientRect().bottom) : null,
          h: window.innerHeight,
          writes: [...new Set(window.__screenWrites || [])],
        }
      }, want)
      await page.close()
      const label = `${name} ${link} (run ${run})`
      if (!r.exists) {
        console.log(`skip  ${label}: the story has no "${want}" screen for this place`)
        continue
      }
      checked++
      const problems = []
      if (r.screen !== want) problems.push(`the address says screen=${r.screen}`)
      const strays = r.writes.filter((w) => w !== want)
      if (strays.length) problems.push(`other screens were written to the address while loading: ${strays.join(', ')}`)
      // In view: the screen's top is in the upper 40% of the window and it reaches past the middle.
      if (!(r.top <= r.h * 0.4 && r.bottom >= r.h * 0.5)) problems.push(`the screen is not in view (top ${r.top}, bottom ${r.bottom}, window ${r.h})`)
      if (problems.length) {
        failures++
        console.log(`FAIL  ${label}: ${problems.join('; ')}`)
      } else {
        console.log(`ok    ${label}`)
      }
    }
  }
  await context.close()
}
await browser.close()
console.log(`\n${checked} checked, ${failures} failed`)
if (checked === 0) {
  console.log('Nothing was checked: is the app running at ' + base + '?')
  process.exit(1)
}
process.exit(failures ? 1 : 0)
