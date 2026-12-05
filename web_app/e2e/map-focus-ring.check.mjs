// A click on a story map draws no box around it; the keyboard's ring stays (#1806).
//
// A story map's <svg> is one tab stop, so a click or a tap focuses it. The app styled the ring for keyboard focus only,
// and for a focus that came from the mouse the browser drew its own dark outline around the whole map, which stayed
// until the next click elsewhere.
//
// On the state map and the national map this fails unless:
//   - at rest the map has no outline;
//   - after a mouse click on the map it is focused and still has no outline;
//   - after Shift+Tab and Tab bring focus back to it (keyboard), it has an outline.
//
//   node e2e/map-focus-ring.check.mjs [--base http://localhost:5173] [--browser chromium|firefox|webkit]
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

const MAPS = [
  ['the state map', '/stories/data-centers?state=AL&screen=overview', 'svg[data-map="county"]'],
  ['the national map', '/stories/data-centers?screen=overview', 'svg[data-map="national"]'],
]

for (const [where, path, sel] of MAPS) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  const page = await ctx.newPage()
  await page.goto(`${base}${path}`, { waitUntil: 'domcontentloaded' })
  const found = await page.waitForSelector(`${sel}[data-grid-complete]`, { timeout: 120_000 }).catch(() => null)
  if (!found) {
    check(`${where}: the map is drawn`, false, `no map at ${base}${path}`)
    await ctx.close()
    continue
  }
  const read = () =>
    page.evaluate((sel) => {
      const svg = document.querySelector(sel)
      const cs = getComputedStyle(svg)
      return { focused: document.activeElement === svg, style: cs.outlineStyle, width: cs.outlineWidth, color: cs.outlineColor }
    }, sel)
  const said = (o) => `${o.style} ${o.width} ${o.color}`

  const rest = await read()
  check(`${where}: at rest the map has no outline`, rest.style === 'none', said(rest))

  // A click in the middle of the map, on whatever is there.
  const box = await page.locator(sel).boundingBox()
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2)
  await page.waitForFunction((sel) => document.activeElement === document.querySelector(sel), sel, { timeout: 5000 }).catch(() => null)
  const clicked = await read()
  console.log(`      ${where}: after a click the map is ${clicked.focused ? 'focused' : 'not focused'}, outline ${said(clicked)}`)
  check(`${where}: a click focuses the map`, clicked.focused, 'the click did not focus it, so the next item tests nothing')
  check(`${where}: after a click the map has no outline`, clicked.focused && clicked.style === 'none', said(clicked))

  // Keyboard: from the map (focused by the click), Shift+Tab to what stands before it, then Tab back. The browser then
  // treats the focus as the keyboard's.
  await page.keyboard.press('Shift+Tab')
  await page.keyboard.press('Tab')
  const onMap = await page.evaluate((sel) => document.activeElement === document.querySelector(sel), sel)
  const keyed = await read()
  console.log(`      ${where}: after Tab the map is ${onMap ? 'focused' : 'not focused'}, outline ${said(keyed)}`)
  check(`${where}: Tab returns to the map`, onMap, 'focus did not come back to the map')
  check(`${where}: keyboard focus draws the ring`, onMap && keyed.style !== 'none' && parseFloat(keyed.width) >= 2, said(keyed))
  await ctx.close()
}

await browser.close()
console.log(`\n${checked} checked, ${failures} failed (${engine})`)
process.exit(failures ? 1 : 0)
