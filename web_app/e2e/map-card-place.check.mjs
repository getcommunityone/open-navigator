// A story map's hover card is drawn beside the map, at the lower left, never over it (#1768, the owner's rule of #1277).
//
// #1712 drew the state map's card as an overlay inside the map's box (it covered 62% of the map at 1280 x 720), and the national
// map's card sat under the map where the window cut it off (#1738). Now a story screen keeps one place for the card in its text
// column (.stance-card-slot) and both maps draw the card there.
//
// For the state map (/stories/data-centers?state=AL) and the national map (/stories/data-centers), at 1280 x 720, 1440 x 900
// and 1694 x 766, and once with reduced motion at 1440 x 900 (two columns, the screen scrolls inside itself), this fails
// unless, with the pointer on an area that has a card:
//   - the card is drawn (nothing is measured on a card that is not there);
//   - the card is wholly inside the window, and below the story's top bar (.stance-top);
//   - the card is really on top: the point at its centre and the point 8px inside its top-left corner are inside it;
//   - the card's box does not meet the map's <svg> box, and it is to the left of the map;
//   - keyboard: with the map focused and a card shown by the map's own keys, one Tab moves focus into the card and the card
//     stays;
//   - state map only: a click on the county keeps the card once the pointer has left the map, the point at the centre of its
//     link or player is inside it, and it has a Close button; a click on that button removes the card (focus goes back to
//     the map); on another card kept the same way, Escape with focus inside it removes it too. The story stays on screen.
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

// --only <text> runs the cases whose name has that text (for example "reduced"); with none, every case runs.
const only = arg('only', '')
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

/** Wait until the card's box is the same on two frames in a row (it may be sliding or sizing in). */
const settled = (page) =>
  page.evaluate(
    () =>
      new Promise((resolve) => {
        let last = ''
        let same = 0
        const tick = () => {
          const b = document.querySelector('.map-hover-card')?.getBoundingClientRect()
          const now = b ? `${b.x},${b.y},${b.width},${b.height}` : ''
          same = now && now === last ? same + 1 : 0
          last = now
          if (same >= 3) resolve(true)
          else requestAnimationFrame(tick)
        }
        tick()
      }),
  )

async function measure(page, mapSel) {
  return page.evaluate((sel) => {
    const cardEl = document.querySelector('.map-hover-card')
    const card = cardEl?.getBoundingClientRect()
    const map = document.querySelector(sel)?.getBoundingClientRect()
    const bar = document.querySelector('.stance-top')?.getBoundingClientRect()
    const box = (b) => (b ? { x: b.x, y: b.y, width: b.width, height: b.height, right: b.right, bottom: b.bottom } : null)
    const on = (x, y) => {
      const at = document.elementFromPoint(x, y)
      return !!at && !!cardEl && cardEl.contains(at)
    }
    return {
      card: box(card),
      map: box(map),
      bar: box(bar),
      topOk: card ? on(card.x + 8, card.y + 8) : false,
      centreOk: card ? on(card.x + card.width / 2, card.y + card.height / 2) : false,
      win: { w: window.innerWidth, h: window.innerHeight },
    }
  }, mapSel)
}

const cardGone = (page) => page.waitForFunction(() => !document.querySelector('.map-hover-card'), null, { timeout: 10_000 }).then(() => true).catch(() => false)
const storyOn = (page) => page.evaluate(() => !!document.querySelector('[data-screen][data-live]') && location.pathname.startsWith('/stories/'))

async function run(kind, size, reduced) {
  const national = kind === 'national'
  const tag = `${national ? 'national' : 'state'} map, ${size.w}x${size.h}${reduced ? ', reduced motion' : ''}`
  if (only && !tag.includes(only)) return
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
  await page.waitForSelector('.stance-top', { timeout: 15_000 }).catch(() => null)
  if (reduced) await page.locator(mapSel).scrollIntoViewIfNeeded()
  const areas = national ? page.locator(`${mapSel} :is(rect,path)[data-state]`) : page.locator(`${mapSel} path[data-box][data-group]`)
  const hit = await hoverUntilCard(page, areas)
  if (hit == null) {
    check(`${tag}: some area shows a card`, false, `none of the first ${Math.min(await areas.count(), 60)} areas drew a .map-hover-card`)
    await ctx.close()
    return
  }
  await settled(page)
  const m = await measure(page, mapSel)
  console.log(`      ${tag}: card ${r(m.card)}, map ${r(m.map)}, top bar ends ${m.bar ? Math.round(m.bar.bottom) : 'none'}`)
  const c = m.card
  const p = m.map
  check(`${tag}: the card is wholly inside the window`, !!c && c.x >= 0 && c.y >= 0 && c.right <= m.win.w && c.bottom <= m.win.h, `card ${r(c)} in ${m.win.w}x${m.win.h}`)
  check(`${tag}: the card is below the story's top bar`, !!c && !!m.bar && c.y >= m.bar.bottom - 1, `card ${r(c)}, bar ends ${m.bar ? Math.round(m.bar.bottom) : 'none'}`)
  check(`${tag}: the card is on top (its centre and its top-left corner hit the card)`, m.centreOk && m.topOk, `centre ${m.centreOk}, corner ${m.topOk}`)
  const overlap = !!c && !!p && c.x < p.right && c.right > p.x && c.y < p.bottom && c.bottom > p.y
  check(`${tag}: the card does not cover the map`, !!c && !!p && !overlap, `card ${r(c)}, map ${r(p)}`)
  check(`${tag}: the card is to the left of the map`, !!c && !!p && c.right <= p.x + 1, `card ${r(c)}, map ${r(p)}`)
  if (!national) {
    // A click keeps the card open; the pointer then leaves the map and the card is still there and takes clicks.
    const keepOne = async () => {
      const b = await areas.nth(hit).boundingBox()
      await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2)
      await page.waitForSelector('.map-hover-wrap[data-pinned]', { timeout: 3000 }).catch(() => null)
      await page.mouse.move(2, m.win.h - 2, { steps: 4 })
      // Absence has no event to wait for: the card hides 400ms after the pointer leaves, so wait past that.
      await page.waitForTimeout(900)
    }
    await keepOne()
    const kept = await page.evaluate(() => {
      const card = document.querySelector('.map-hover-card')
      if (!card) return { card: false }
      const target = card.querySelector('iframe, a[href], button')
      const close = document.querySelector('.map-hover-wrap[data-pinned] button[aria-label="Close this card"]')
      const cb = close?.getBoundingClientRect()
      const out = { card: true, close: !!close, closeSize: cb ? Math.round(Math.min(cb.width, cb.height)) : 0, target: !!target }
      if (target) {
        const t = target.getBoundingClientRect()
        const at = document.elementFromPoint(t.x + t.width / 2, t.y + t.height / 2)
        out.inside = !!at && card.contains(at)
      }
      return out
    })
    check(`${tag}: after a click the card stays once the pointer has left the map`, kept.card, 'the card is gone')
    check(`${tag}: the card's link or player takes clicks`, kept.card && kept.target && kept.inside, JSON.stringify(kept))
    check(`${tag}: a kept card has a Close button, 32px or more`, kept.card && kept.close && kept.closeSize >= 32, JSON.stringify(kept))
    if (kept.close) {
      await page.locator('.map-hover-wrap[data-pinned] button[aria-label="Close this card"]').click()
      check(`${tag}: the Close button removes the card`, await cardGone(page))
      const after = await page.evaluate(() => ({ onMap: !!document.activeElement?.closest?.('svg[data-map="county"]') }))
      check(`${tag}: ...and focus goes back to the map`, after.onMap, JSON.stringify(after))
      check(`${tag}: ...and the story is still on screen`, await storyOn(page))
    }
    // Escape with focus inside a kept card does what Close does. A second card, kept the same way.
    await keepOne()
    const has = await page.locator('.map-hover-wrap[data-pinned] button[aria-label="Close this card"]').count()
    if (has) {
      await page.locator('.map-hover-wrap[data-pinned] button[aria-label="Close this card"]').focus()
      await page.keyboard.press('Escape')
      const gone = await cardGone(page)
      check(`${tag}: Escape with focus inside the kept card removes it`, gone, await page.evaluate(() => `active ${document.activeElement?.tagName}.${document.activeElement?.getAttribute('class')}, cards ${document.querySelectorAll('.map-hover-card').length}`))
      check(`${tag}: ...and the story is still on screen`, await storyOn(page))
    } else check(`${tag}: a second kept card to press Escape in`, false, 'no kept card with a Close button')
  }
  await ctx.close()
}

/** Keyboard: focus the map, walk its areas with the arrow keys until a card shows, then one Tab must land inside the card. */
async function runKeyboard(kind, size, reduced) {
  const national = kind === 'national'
  const tag = `${national ? 'national' : 'state'} map by keyboard, ${size.w}x${size.h}${reduced ? ', reduced motion' : ''}`
  if (only && !tag.includes(only)) return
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
  await page.locator(mapSel).focus()
  let shown = await page.locator('.map-hover-card').count()
  for (let i = 0; i < 80 && !shown; i++) {
    await page.keyboard.press('ArrowRight')
    shown = await page.locator('.map-hover-card').count()
  }
  if (!shown) {
    check(`${tag}: the map's keys show a card`, false, 'no card after 80 arrow presses')
    await ctx.close()
    return
  }
  await settled(page)
  await page.keyboard.press('Tab')
  const got = await page.evaluate(() => {
    const card = document.querySelector('.map-hover-card')
    const ae = document.activeElement
    return { card: !!card, inside: !!card && !!ae && card.contains(ae), tag: ae?.tagName ?? null }
  })
  check(`${tag}: Tab moves focus into the card, and the card stays`, got.card && got.inside, JSON.stringify(got))
  await ctx.close()
}

for (const s of sizes) {
  await run('state', s, false)
  await run('national', s, false)
}
await run('state', { w: 1440, h: 900 }, true)
await run('national', { w: 1440, h: 900 }, true)
await runKeyboard('state', { w: 1440, h: 900 }, false)
await runKeyboard('national', { w: 1440, h: 900 }, false)
await runKeyboard('state', { w: 1440, h: 900 }, true)
await runKeyboard('national', { w: 1440, h: 900 }, true)

await browser.close()
console.log(`\n${checked} checked, ${failures} failed (${engine})`)
process.exit(failures ? 1 : 0)
