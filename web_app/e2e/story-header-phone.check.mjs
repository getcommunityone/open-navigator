// On a phone a story does not draw the site header's row of topic chips (#1764).
//
// A story has its own bar under the header that chooses the place and the topic. With the header's row of topic chips
// above it, the two bars were 158px on a phone before a screen of the story started. The row is left out while the
// story's bar is in the page; it stays everywhere else, and on a story from 768px up.
//
// This fails unless:
//   - phone, story: the row of topic chips is not drawn, the header is one row tall (under 64px), and the story's first
//     screen starts right under the story's own bar (the story reads the header's height);
//   - phone, home, then into the story by its Start link: the same, so the header's height is followed when the page
//     changes without a reload;
//   - phone, home: the row is drawn (the control: the rule is for a story only);
//   - phone, a story's address with no story behind it: the row is drawn, because there is no bar to choose a topic with;
//   - desktop, story: the row is drawn.
//
//   node e2e/story-header-phone.check.mjs [--base http://localhost:5173] [--browser chromium|firefox|webkit]
//
// Run by hand: no CI job runs the e2e checks. Exits 1 on a failure. Needs the app (and its API) running; it reads the
// page, it changes nothing.
import { chromium, firefox, webkit } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const engine = arg('browser', 'chromium')
const phone = { viewport: { width: 390, height: 844 }, hasTouch: true, ...(engine === 'firefox' ? {} : { isMobile: true }) }
const desktop = { viewport: { width: 1440, height: 900 } }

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

const read = (page) =>
  page.evaluate(() => {
    const header = document.querySelector('.site-header')
    const row = header?.querySelector('.sh-trend')
    const top = document.querySelector('.stance-top')
    const first = document.querySelector('[data-screen][data-live]') ?? document.querySelector('[data-screen]')
    const h = (e) => (e ? Math.round(e.getBoundingClientRect().height) : 0)
    return {
      header: h(header),
      rowInPage: Boolean(row),
      row: row ? h(row) : 0,
      chips: row ? row.querySelectorAll('.sh-pill').length : 0,
      storyBarBottom: top ? Math.round(top.getBoundingClientRect().bottom) : null,
      screenTop: first ? Math.round(first.getBoundingClientRect().top) : null,
    }
  })

/** The header's chips arrive from a request: wait until they are in the page, or 15 seconds. */
const chipsReady = (page) => page.waitForSelector('.site-header .sh-trend .sh-pill', { state: 'attached', timeout: 15_000 }).catch(() => null)

{
  const ctx = await browser.newContext(phone)
  const page = await ctx.newPage()
  await page.goto(`${base}/stories/data-centers?state=OR&screen=sites`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('[data-screen="sites"]', { timeout: 45_000 })
  await chipsReady(page)
  await page.waitForTimeout(3000)
  const m = await read(page)
  console.log(`      phone, story: header ${m.header}px, the row of chips ${m.rowInPage ? `${m.row}px with ${m.chips} chips in the page` : 'not in the page'}; the story's bar ends at ${m.storyBarBottom}, the screen starts at ${m.screenTop}`)
  // The chips are in the page (so the check is not passing on a row that never loaded) and take no room.
  check('phone, story: the chips loaded, so the row would have been drawn', m.rowInPage && m.chips > 0, 'the header has no chips: the request for them did not answer, so nothing was tested')
  check('phone, story: the row of topic chips is not drawn', m.row === 0, `${m.row}px tall`)
  check('phone, story: the header is one row tall', m.header > 0 && m.header < 64, `${m.header}px`)
  check('phone, story: the screen starts right under the story\'s own bar', m.screenTop != null && m.storyBarBottom != null && Math.abs(m.screenTop - m.storyBarBottom) <= 2, `the bar ends at ${m.storyBarBottom}, the screen starts at ${m.screenTop}`)
  await ctx.close()
}
{
  const ctx = await browser.newContext(phone)
  const page = await ctx.newPage()
  await page.goto(`${base}/`, { waitUntil: 'domcontentloaded' })
  await chipsReady(page)
  await page.waitForTimeout(2000)
  const m = await read(page)
  console.log(`      phone, home: header ${m.header}px, the row of chips ${m.row}px with ${m.chips} chips`)
  check('phone, home: the row of topic chips is drawn', m.row > 0 && m.chips > 0, `${m.row}px, ${m.chips} chips`)
  // Into the story without a reload: the header loses its row, and the story has to follow the new height.
  const start = page.locator('a.home-story-start').first()
  if (await start.count()) {
    await start.scrollIntoViewIfNeeded()
    const b = await start.boundingBox()
    await page.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2)
    await page.waitForSelector('[data-screen][data-live]', { timeout: 45_000 })
    await page.waitForTimeout(3000)
    const s = await read(page)
    console.log(`      phone, home then story: header ${s.header}px, the row of chips ${s.row}px; the story's bar ends at ${s.storyBarBottom}, the screen starts at ${s.screenTop}`)
    check('phone, home then story: the row of topic chips is not drawn', s.row === 0 && s.chips > 0, `${s.row}px with ${s.chips} chips in the page`)
    check('phone, home then story: the header is one row tall', s.header > 0 && s.header < 64, `${s.header}px`)
    check('phone, home then story: the screen starts right under the story\'s own bar', s.screenTop != null && s.storyBarBottom != null && Math.abs(s.screenTop - s.storyBarBottom) <= 2, `the bar ends at ${s.storyBarBottom}, the screen starts at ${s.screenTop}`)
  } else {
    check('phone, home then story: the home page has a Start link to tap', false, 'no a.home-story-start on the home page')
  }
  await ctx.close()
}
{
  const ctx = await browser.newContext(phone)
  const page = await ctx.newPage()
  await page.goto(`${base}/stories/no-such-story-as-this`, { waitUntil: 'domcontentloaded' })
  await chipsReady(page)
  await page.waitForTimeout(3000)
  const m = await read(page)
  console.log(`      phone, no such story: header ${m.header}px, the row of chips ${m.row}px with ${m.chips} chips; a story's bar is ${m.storyBarBottom == null ? 'not in the page' : 'in the page'}`)
  check('phone, no such story: there is no story bar, and the row of topic chips is drawn', m.storyBarBottom == null && m.row > 0 && m.chips > 0, `bar ${m.storyBarBottom == null ? 'absent' : 'present'}, row ${m.row}px, ${m.chips} chips`)
  await ctx.close()
}
{
  const ctx = await browser.newContext(desktop)
  const page = await ctx.newPage()
  await page.goto(`${base}/stories/data-centers?state=OR&screen=sites`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('[data-screen="sites"]', { timeout: 45_000 })
  await chipsReady(page)
  await page.waitForTimeout(2000)
  const m = await read(page)
  console.log(`      desktop, story: header ${m.header}px, the row of chips ${m.row}px with ${m.chips} chips`)
  check('desktop, story: the row of topic chips is drawn', m.row > 0 && m.chips > 0, `${m.row}px, ${m.chips} chips`)
  await ctx.close()
}

await browser.close()
console.log(`\n${checked} checked, ${failures} failed (${engine})`)
process.exit(failures ? 1 : 0)
