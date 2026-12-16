// Loading states check (#3687): what a reader sees while a page waits. Rules: web_docs/docs/development/loading-states.md.
//
//   node e2e/loading-states.check.mjs [--base http://localhost:5173] [--arrive]
//
// Every /api/ request is held, so the page stays in its loading state. At 1440×900 and 390×844 it checks that:
//   - the home page and a story show a map outline, at least 300px wide on a phone;
//   - there is at most one visible slow line from the kit, and one spoken status;
//   - a home page still loading makes no claim ("Not enough recorded…") and keeps its numbers card rows on a wide screen;
//   - under reduced motion nothing sweeps;
//   - a load that fails says so, with Try again.
// With --arrive it checks something else instead: the real API answers, and the home map's top edge moves 8px or less (slow:
// up to 3 min a view).
// Exits 1 on a failure. Needs the app running; --arrive needs its API too. It changes nothing.
import { chromium } from 'playwright'

const i = process.argv.indexOf('--base')
const base = i > 0 ? process.argv[i + 1] : 'http://localhost:5173'
const arrive = process.argv.includes('--arrive')
const SIZES = { desktop: { width: 1440, height: 900 }, phone: { width: 390, height: 844 } }
let failures = 0
const check = (label, ok, detail = '') => {
  if (!ok) failures++
  console.log(`${ok ? 'ok   ' : 'FAIL '} ${label}${ok ? '' : ` ${detail}`}`)
}
// The path, not '**/api/**', which also matches the dev server's own src/api modules.
const isApi = (url) => new URL(url).pathname.startsWith('/api/')

const browser = await chromium.launch({ args: ['--use-gl=swiftshader', '--disable-gpu'] })
const open = async (size, path, { reducedMotion = 'no-preference', onApi } = {}) => {
  const phone = size === 'phone'
  const ctx = await browser.newContext({ viewport: SIZES[size], isMobile: phone, hasTouch: phone, reducedMotion, serviceWorkers: 'block' })
  const page = await ctx.newPage()
  if (onApi) await page.route(isApi, onApi)
  await page.goto(base + path, { waitUntil: 'commit', timeout: 120_000 })
  return { ctx, page }
}
const hold = () => {}

if (!arrive) {
  for (const size of Object.keys(SIZES)) {
    for (const [name, path] of [['home', '/'], ['home Georgia', '/?map_state=GA'], ['story', '/stories/data-centers']]) {
      const { ctx, page } = await open(size, path, { onApi: hold })
      const at = `${name}, ${size}:`
      const drawn = await page.waitForSelector('.map-skeleton-shapes', { timeout: 180_000 }).then(() => true, () => false)
      check(`${at} the map outline shows`, drawn)
      if (!drawn) { await ctx.close(); continue }
      await page.waitForTimeout(3500)
      const s = await page.evaluate(() => ({
        width: document.querySelector('.map-skeleton').getBoundingClientRect().width,
        lines: [...document.querySelectorAll('[data-loading-line]')].filter((e) => e.offsetParent).map((e) => e.textContent),
        spoken: document.querySelectorAll('[data-loading-status]').length,
        claims: /Not enough recorded/.test(document.body.innerText),
        rows: [...document.querySelectorAll('[data-home-kpis]')].filter((e) => e.offsetParent).length,
        wave: getComputedStyle(document.querySelector('.map-skeleton-wave')).animationName,
        round: parseFloat(getComputedStyle(document.querySelector('[data-loading-spinner]')).borderTopLeftRadius) >= 10,
        spinners: [...document.querySelectorAll('[data-loading-spinner]')].filter((e) => e.offsetParent).map((e) => getComputedStyle(e).animationName),
      }))
      if (size === 'phone') check(`${at} the map is at least 300px wide`, s.width >= 300, `${s.width}px`)
      check(`${at} one slow line at most`, s.lines.length <= 1, JSON.stringify(s.lines))
      check(`${at} one spoken status`, s.spoken === 1, String(s.spoken))
      check(`${at} claims nothing yet`, !s.claims)
      check(`${at} the wave runs`, s.wave === 'map-skeleton-wave', s.wave)
      check(`${at} the spinner is round`, s.round, '')
      check(`${at} one spinner, turning`, s.spinners.length === 1 && s.spinners[0] === 'spin', JSON.stringify(s.spinners))
      if (name.startsWith('home') && size === 'desktop') check(`${at} the numbers card has its rows, once`, s.rows === 1, String(s.rows))
      await ctx.close()
    }
  }

  {
    const { ctx, page } = await open('desktop', '/', { reducedMotion: 'reduce', onApi: hold })
    await page.waitForSelector('.map-skeleton-shapes', { timeout: 180_000 }).catch(() => {})
    await page.waitForTimeout(2000)
    const still = await page.evaluate(() => ({
      sweep: getComputedStyle(document.querySelector('.map-skeleton') ?? document.body, '::after').content,
      wave: getComputedStyle(document.querySelector('.map-skeleton-wave') ?? document.body).display,
      spinner: getComputedStyle(document.querySelector('[data-loading-spinner]') ?? document.body).animationName,
    }))
    check('reduced motion: nothing sweeps, waves or turns', still.sweep === 'none' && still.wave === 'none' && still.spinner === 'none', JSON.stringify(still))
    await ctx.close()
  }
  {
    const { ctx, page } = await open('desktop', '/stories/data-centers', { onApi: (r) => setTimeout(() => void r.abort().catch(() => {}), 500) })
    const said = await page.getByRole('button', { name: 'Try again' }).first().waitFor({ timeout: 180_000 }).then(() => true, () => false)
    check('a failed load offers Try again', said)
    await ctx.close()
  }
} else {
  for (const size of Object.keys(SIZES)) {
    for (const [name, path] of [['home', '/'], ['home Georgia', '/?map_state=GA']]) {
      // Hold the API until the loading layout is measured, then let it answer.
      let go
      const gate = new Promise((res) => (go = res))
      const { ctx, page } = await open(size, path, { onApi: async (r) => { await gate; await r.continue().catch(() => {}) } })
      const top = (sel) => page.evaluate((q) => { const e = document.querySelector(q); return e ? Math.round(e.getBoundingClientRect().top + scrollY) : null }, sel)
      await page.waitForSelector('.map-skeleton-shapes', { timeout: 180_000 }).catch(() => {})
      await page.waitForTimeout(600)
      const before = await top('.map-skeleton')
      go()
      const map = '[data-home-map] svg[data-national-grid="ready"], [data-shape-map] svg[data-map]'
      const came = await page.waitForSelector(map, { timeout: 180_000 }).then(() => true, () => false)
      if (!came) {
        // A slow API says nothing about the layout: say it wasn't checked, and don't pass.
        check(`${name}, ${size}: the map arrived within 3 min`, false, '(API too slow; the layout was not checked)')
        await ctx.close()
        continue
      }
      await page.waitForTimeout(8000)
      const after = await top(map)
      check(`${name}, ${size}: the map stays put when it arrives`, before != null && after != null && Math.abs(after - before) <= 8, `${before}px to ${after}px`)
      await ctx.close()
    }
  }
}
await browser.close()
console.log(failures ? `${failures} failed` : 'all passed')
process.exit(failures ? 1 : 0)
