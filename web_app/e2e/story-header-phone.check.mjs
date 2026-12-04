// On a phone a story's page does not draw the site header's row of topic chips (#1764).
//
// A story has its own bar under the header that chooses the place and the topic. The header's row of topic chips said the
// same thing again and took 52px from every screen of the story: on a phone the two bars were 158px before a screen
// started. The row stays on every other page, and on a story's page from 768px up.
//
// This opens a story and the home page at a phone size and a story at a desktop size, and fails unless:
//   - phone, story: the row of topic chips is not drawn, the header is one row tall (under 64px), and the story's first
//     screen starts right under the header and the story's own bar (the story reads the header's height);
//   - phone, home: the row is drawn (this is the control: the rule is for a story's page only);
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
