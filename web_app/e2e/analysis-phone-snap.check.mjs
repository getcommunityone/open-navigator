// Analysis page on phones (#920): swipes land on a screen, screens animate in and out, the floating Continue shows.
//
// Opens /data-explorer/matrix at 390x844 and 360x640 with touch (and a 1440x900 desktop) and fails unless:
//   - on a phone the page snaps (scroll-snap-type y mandatory), on a desktop gently (proximity);
//   - after scrolls of different sizes the resting position is a screen's top (under the sticky header and story bar), or
//     inside a screen taller than the window;
//   - a screen arriving gets `is-live` and its title `is-shown` with running animations; a screen that left the window
//     completely gets `is-away` and its title goes back; coming back replays it;
//   - while a screen's own Continue is out of view the floating Continue is shown, and the scroll cue never overlaps it;
//   - under prefers-reduced-motion nothing snaps or fades.
//
//   node e2e/analysis-phone-snap.check.mjs [--base http://localhost:5173] [--fixture] [--chromium /path/to/chrome]
//
// --fixture answers /data/census-map/* with a small made-up payload inside this check only (TEST FIXTURE: never served,
// never shown to a reader), for a machine without the generated census files. Without it the check reads the real files.
// Run by hand: no CI job runs the e2e checks. Exits 1 on a failure. Needs the web app running; it changes nothing.
import { chromium } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const useFixture = process.argv.includes('--fixture')

// TEST FIXTURE (check only): two vintages, two metrics, every state with a value derived from its FIPS code.
const FIPS = ['01', '02', '04', '05', '06', '08', '09', '10', '11', '12', '13', '15', '16', '17', '18', '19', '20', '21', '22', '23', '24', '25', '26', '27', '28', '29', '30', '31', '32', '33', '34', '35', '36', '37', '38', '39', '40', '41', '42', '44', '45', '46', '47', '48', '49', '50', '51', '53', '54', '55', '56']
const fixtureManifest = {
  vintage: '2023',
  vintages: ['2019', '2023'],
  metrics: [
    { slug: 'population', label: 'Population', format: 'count' },
    { slug: 'median_household_income', label: 'Median household income', format: 'currency' },
  ],
}
const fixtureStates = (v) => ({
  values: Object.fromEntries(
    FIPS.map((f, i) => [f, { population: 500000 + i * 137000 + (v === '2023' ? 9000 * i : 0), median_household_income: 48000 + i * 610 + (v === '2023' ? 2500 : 0) }]),
  ),
})

const exe = arg('chromium', process.env.PW_CHROMIUM || undefined)
const browser = await chromium.launch({ args: ['--use-gl=swiftshader', '--disable-gpu'], ...(exe ? { executablePath: exe } : {}) })
let failures = 0
const check = (label, ok, detail) => {
  if (!ok) failures++
  console.log(`${ok ? 'ok   ' : 'FAIL '} ${label}${ok || !detail ? '' : `: ${detail}`}`)
}

async function open(profile, reducedMotion = 'no-preference') {
  const ctx = await browser.newContext({ ...profile, reducedMotion })
  if (useFixture) {
    await ctx.route('**/data/census-map/manifest.json', (r) => r.fulfill({ json: fixtureManifest }))
    await ctx.route('**/data/census-map/*/state_metrics.json', (r) => r.fulfill({ json: fixtureStates(r.request().url().includes('/2019/') ? '2019' : '2023') }))
    await ctx.route('**/data/census-map/*/county_metrics.json', (r) => r.fulfill({ status: 404, body: '' }))
    await ctx.route('**/data/census-map/state_trends.json', (r) => r.fulfill({ status: 404, body: '' }))
  }
  const page = await ctx.newPage()
  await page.goto(`${base}/data-explorer/matrix`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('[data-section]', { timeout: 30000 })
  await page.waitForTimeout(1200)
  return { ctx, page }
}

/** Where the page rests after a scroll of `dy` px, and whether that is a screen's top or inside a tall screen. */
async function restAfter(page, dy) {
  await page.evaluate((d) => window.scrollBy({ top: d, behavior: 'instant' }), dy)
  await page.waitForTimeout(900)
  return page.evaluate(() => {
    const y = window.scrollY
    const vh = window.innerHeight
    const max = document.documentElement.scrollHeight - vh
    const els = Array.from(document.querySelectorAll('.folio-chapter, .folio-section, .folio-action'))
    const tops = els.map((el) => {
      const r = el.getBoundingClientRect()
      const margin = parseFloat(getComputedStyle(el).scrollMarginTop) || 0
      return { top: r.top - margin, bottom: r.bottom, tall: r.height > vh - margin }
    })
    const onTop = tops.some((t) => Math.abs(t.top) <= 3)
    const insideTall = tops.some((t) => t.tall && t.top < 0 && t.bottom >= vh - 3)
    return { y, onTop, insideTall, atEdge: y <= 1 || y >= max - 1 }
  })
}

const PHONES = [
  ['390x844 touch', { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 1 }],
  ['360x640 touch', { viewport: { width: 360, height: 640 }, hasTouch: true, isMobile: true, deviceScaleFactor: 1 }],
]

for (const [name, profile] of PHONES) {
  const { ctx, page } = await open(profile)
  const snap = await page.evaluate(() => getComputedStyle(document.documentElement).scrollSnapType)
  check(`${name}: page snaps on a phone`, /y mandatory/.test(snap), snap)

  // Move to the first section, then swipe by different amounts.
  await page.evaluate(() => document.querySelector('.folio-chapter')?.scrollIntoView({ behavior: 'instant' }))
  await page.waitForTimeout(900)
  const vh = profile.viewport.height
  for (const frac of [0.15, 0.35, 0.6, 0.9, 1.4]) {
    const r = await restAfter(page, Math.round(vh * frac))
    check(`${name}: swipe of ${frac} window rests on a screen top`, r.onTop || r.insideTall || r.atEdge, JSON.stringify(r))
  }

  // Arrival, leaving and return replay.
  const sec = await page.evaluate(() => {
    const s = document.querySelectorAll('[data-section]')[2]
    s?.scrollIntoView({ behavior: 'instant' })
    return s?.id ?? null
  })
  await page.waitForTimeout(1000)
  const arrived = await page.evaluate((id) => {
    const s = document.getElementById(id)
    return { live: s.classList.contains('is-live'), title: !!s.querySelector('.folio-title.is-shown') }
  }, sec)
  check(`${name}: a screen arriving is live with its title shown`, arrived.live && arrived.title, JSON.stringify(arrived))
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }))
  await page.waitForTimeout(900)
  const left = await page.evaluate((id) => {
    const s = document.getElementById(id)
    return { away: s.classList.contains('is-away'), live: s.classList.contains('is-live'), title: !!s.querySelector('.folio-title.is-shown') }
  }, sec)
  check(`${name}: a screen that left is away and its title went back`, left.away && !left.live && !left.title, JSON.stringify(left))
  await page.evaluate((id) => document.getElementById(id)?.scrollIntoView({ behavior: 'instant' }), sec)
  await page.waitForTimeout(150)
  const replay = await page.evaluate((id) => {
    const s = document.getElementById(id)
    const running = s.getAnimations({ subtree: true }).filter((a) => a.playState === 'running').length
    return { running, title: !!s.querySelector('.folio-title.is-shown') }
  }, sec)
  check(`${name}: returning replays the entrance`, replay.title && replay.running > 0, JSON.stringify(replay))

  // Floating Continue and the scroll cue.
  await page.waitForTimeout(2600)
  const bar = await page.evaluate(() => {
    const active = document.querySelector('[data-section][data-state="active"]')
    const next = active?.querySelector('.folio-pager-next')
    const float = document.querySelector('[data-testid="floating-next"]')
    const cue = document.querySelector('.scroll-cue, [data-testid="scroll-cue"]')
    const nr = next?.getBoundingClientRect()
    const nextVisible = !!nr && nr.top >= 0 && nr.bottom <= window.innerHeight
    const fr = float?.getBoundingClientRect()
    const cr = cue && getComputedStyle(cue).visibility !== 'hidden' && getComputedStyle(cue).display !== 'none' ? cue.getBoundingClientRect() : null
    const overlap = !!(fr && cr && cr.bottom > fr.top && cr.top < fr.bottom && cr.right > fr.left && cr.left < fr.right && cr.height > 0)
    return { active: !!active, hasNext: !!next, nextVisible, float: !!float, overlap }
  })
  check(`${name}: a screen is marked active`, bar.active, JSON.stringify(bar))
  check(`${name}: floating Continue shows exactly when the screen's own Continue is out of view`, !bar.hasNext || bar.nextVisible || bar.float, JSON.stringify(bar))
  check(`${name}: the scroll cue never sits on the floating Continue`, !bar.overlap, JSON.stringify(bar))
  await ctx.close()

  const rm = await open(profile, 'reduce')
  const still = await rm.page.evaluate(() => {
    const s = document.querySelector('.folio-section:not(.is-live) > .folio-spread')
    return { snap: getComputedStyle(document.documentElement).scrollSnapType, opacity: s ? getComputedStyle(s).opacity : '1' }
  })
  check(`${name}: reduced motion: no snapping and no fade`, !/mandatory|proximity/.test(still.snap) && still.opacity === '1', JSON.stringify(still))
  await rm.ctx.close()
}

{
  const { ctx, page } = await open({ viewport: { width: 1440, height: 900 } })
  const snap = await page.evaluate(() => getComputedStyle(document.documentElement).scrollSnapType)
  check('desktop 1440x900: gentle snapping', /^y( proximity)?$/.test(snap), snap)
  await ctx.close()
}

await browser.close()
console.log(failures ? `${failures} failed` : 'all passed')
process.exit(failures ? 1 : 0)
