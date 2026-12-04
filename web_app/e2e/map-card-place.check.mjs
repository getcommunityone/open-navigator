// A story map's hover card is drawn beside the map, at the lower left, never over it (#1768, the owner's rule of #1277).
//
// #1712 drew the state map's card as an overlay inside the map's box (it covered 62% of the map at 1280 x 720), and the national
// map's card sat under the map where the window cut it off (#1738). Now a story screen keeps one place for the card in its text
// column (.stance-card-slot) and both maps draw the card there.
//
// For the state map (/stories/data-centers?state=AL) and the national map (/stories/data-centers), at 1280 x 720, 1440 x 900
// and 1694 x 766, and once with reduced motion at 1440 x 900 (the stacked layout), this fails unless, with the pointer on an
// area that has a card:
//   - the card is drawn (nothing is measured on a card that is not there);
//   - the card is wholly inside the window;
//   - the card's box does not meet the map's <svg> box, and it is to the left of the map;
//   - state map only: after a click on the county the card is still drawn once the pointer has left the map, and the point at
//     the centre of its link or player is inside the card (it takes clicks).
//
//   node e2e/map-card-place.check.mjs [--base http://localhost:5173] [--browser chromium|firefox|webkit]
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

const sizes = [
  { w: 1280, h: 720 },
  { w: 1440, h: 900 },
  { w: 1694, h: 766 },
]
const r = (b) => (b ? `${Math.round(b.x)},${Math.round(b.y)} ${Math.round(b.width)}x${Math.round(b.height)}` : 'none')

/** Move the pointer over the areas one after another until a card is drawn; returns the area's key, or null. */
async function hoverUntilCard(page, areas) {
  const n = await areas.count()
  for (let i = 0; i < Math.min(n, 60); i++) {
    const b = await areas.nth(i).boundingBox().catch(() => null)
    if (!b || b.width < 2 || b.height < 2) continue
    await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 3 })
    const shown = await page.waitForSelector('.map-hover-card', { state: 'visible', timeout: 700 }).then(() => true).catch(() => false)
    if (shown) return i
  }
  return null
}

async function measure(page, mapSel) {
  return page.evaluate((sel) => {
    const card = document.querySelector('.map-hover-card')?.getBoundingClientRect()
    const map = document.querySelector(sel)?.getBoundingClientRect()
    const box = (b) => (b ? { x: b.x, y: b.y, width: b.width, height: b.height, right: b.right, bottom: b.bottom } : null)
    return { card: box(card), map: box(map), win: { w: window.innerWidth, h: window.innerHeight } }
  }, mapSel)
}

async function run(kind, size, reduced) {
  const national = kind === 'national'
  const tag = `${national ? 'national' : 'state'} map, ${size.w}x${size.h}${reduced ? ', reduced motion' : ''}`
  const ctx = await browser.newContext({ viewport: { width: size.w, height: size.h }, ...(reduced ? { reducedMotion: 'reduce' } : {}) })
  const page = await ctx.newPage()
  await page.goto(`${base}/stories/data-centers${national ? '' : '?state=AL'}`, { waitUntil: 'domcontentloaded', timeout: 90_000 })
  const mapSel = national ? 'svg[data-map="national"]' : 'svg[data-map="county"]'
  const ready = await page.waitForSelector(`${mapSel}[data-grid-complete]`, { timeout: 60_000 }).then(() => true).catch(() => false)
  if (!ready) {
    check(`${tag}: the map is drawn`, false, `no ${mapSel}[data-grid-complete]`)
    await ctx.close()
    return
  }
  await page.waitForTimeout(1500)
  if (reduced) await page.locator(mapSel).scrollIntoViewIfNeeded()
  const areas = national ? page.locator(`${mapSel} rect[data-state]`) : page.locator(`${mapSel} rect[data-box][data-group]`)
  const hit = await hoverUntilCard(page, areas)
  if (hit == null) {
    check(`${tag}: some area shows a card`, false, `none of the first ${Math.min(await areas.count(), 60)} areas drew a .map-hover-card`)
    await ctx.close()
    return
  }
  await page.waitForTimeout(500)
  const m = await measure(page, mapSel)
  console.log(`      ${tag}: card ${r(m.card)}, map ${r(m.map)}`)
  const c = m.card
  const p = m.map
  check(`${tag}: the card is wholly inside the window`, !!c && c.x >= 0 && c.y >= 0 && c.right <= m.win.w && c.bottom <= m.win.h, `card ${r(c)} in ${m.win.w}x${m.win.h}`)
  const overlap = !!c && !!p && c.x < p.right && c.right > p.x && c.y < p.bottom && c.bottom > p.y
  check(`${tag}: the card does not cover the map`, !!c && !!p && !overlap, `card ${r(c)}, map ${r(p)}`)
  check(`${tag}: the card is to the left of the map`, !!c && !!p && c.right <= p.x + 1, `card ${r(c)}, map ${r(p)}`)
  if (!national) {
    // A click keeps the card open; the pointer then leaves the map and the card is still there and takes clicks.
    const b = await areas.nth(hit).boundingBox()
    await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2)
    await page.mouse.move(2, m.win.h - 2, { steps: 4 })
    await page.waitForTimeout(1200)
    const kept = await page.evaluate(() => {
      const card = document.querySelector('.map-hover-card')
      if (!card) return { card: false }
      const target = card.querySelector('iframe, a[href], button')
      if (!target) return { card: true, target: false }
      const t = target.getBoundingClientRect()
      const at = document.elementFromPoint(t.x + t.width / 2, t.y + t.height / 2)
      return { card: true, target: true, inside: !!at && card.contains(at) }
    })
    check(`${tag}: after a click the card stays once the pointer has left the map`, kept.card, 'the card is gone')
    check(`${tag}: the card's link or player takes clicks`, kept.card && kept.target && kept.inside, JSON.stringify(kept))
  }
  await ctx.close()
}

for (const s of sizes) {
  await run('state', s, false)
  await run('national', s, false)
}
await run('state', { w: 1440, h: 900 }, true)
await run('national', { w: 1440, h: 900 }, true)

await browser.close()
console.log(`\n${checked} checked, ${failures} failed (${engine})`)
process.exit(failures ? 1 : 0)
