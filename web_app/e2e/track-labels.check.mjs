// The milestone track's row labels are drawn with no outline (#1777).
//
// On a story's Meetings screen the track names each of its rows at the right ("Approved · 17", "Tabled · 6"). The track's
// <svg> carried the class of another chart's thin line, whose rule set a 2px stroke in the rule colour, and text inherits a
// stroke: 11px letters came out pale and smeared.
//
// This fails unless, on a desktop window:
//   - the track draws at least one row label (so the check is not passing on nothing);
//   - every row label's computed stroke is "none";
//   - the label's fill has a contrast of at least 4.5 to 1 against the page behind it.
//
//   node e2e/track-labels.check.mjs [--base http://localhost:5173] [--state AL] [--browser chromium|firefox|webkit]
//
// Run by hand: no CI job runs the e2e checks. Exits 1 on a failure. Needs the app (and its API) running; it reads the
// page, it changes nothing.
import { chromium, firefox, webkit } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')
const state = arg('state', 'AL')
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

for (const place of [state, null]) {
  const where = place ?? 'the country'
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  const page = await ctx.newPage()
  await page.goto(`${base}/stories/data-centers?${place ? `state=${place}&` : ''}screen=meetings`, { waitUntil: 'domcontentloaded' })
  const found = await page.waitForSelector('svg.sc-track text.sc-micro', { timeout: 60_000 }).catch(() => null)
  if (!found) {
    check(`${where}: the milestone track draws its row labels`, false, `no label was drawn: is the app running at ${base}, and does ${where} have dated milestones?`)
    await ctx.close()
    continue
  }
  await page.waitForTimeout(2500)
  const m = await page.evaluate(() => {
    const rgb = (s) => (s.match(/[\d.]+/g) || []).slice(0, 3).map(Number)
    const lum = ([r, g, b]) => {
      const f = (c) => ((c /= 255) <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)
      return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
    }
    /** The first opaque background behind an element. */
    const behind = (e) => {
      for (let n = e; n; n = n.parentElement) {
        const bg = getComputedStyle(n).backgroundColor
        const a = (bg.match(/[\d.]+/g) || []).map(Number)
        if (a.length >= 3 && (a.length === 3 || a[3] > 0.99)) return a.slice(0, 3)
      }
      return [255, 255, 255]
    }
    return [...document.querySelectorAll('svg.sc-track text.sc-micro')].map((t) => {
      const cs = getComputedStyle(t)
      const fg = lum(rgb(cs.fill))
      const bg = lum(behind(t.closest('svg').parentElement))
      return { text: t.textContent, stroke: cs.stroke, strokeWidth: cs.strokeWidth, contrast: (Math.max(fg, bg) + 0.05) / (Math.min(fg, bg) + 0.05) }
    })
  })
  console.log(`      ${where}: ${m.map((l) => `"${l.text}" stroke ${l.stroke}`).join('; ')}`)
  check(`${where}: the milestone track draws its row labels`, m.length > 0, 'none')
  const outlined = m.filter((l) => l.stroke !== 'none')
  check(`${where}: no row label has an outline`, m.length > 0 && outlined.length === 0, outlined.map((l) => `"${l.text}" has stroke ${l.stroke} at ${l.strokeWidth}`).join('; '))
  const faint = m.filter((l) => l.contrast < 4.5)
  check(`${where}: every row label has a contrast of at least 4.5 to 1`, m.length > 0 && faint.length === 0, faint.map((l) => `"${l.text}" ${l.contrast.toFixed(1)} to 1`).join('; '))
  await ctx.close()
}

await browser.close()
console.log(`\n${checked} checked, ${failures} failed (${engine})`)
process.exit(failures ? 1 : 0)
