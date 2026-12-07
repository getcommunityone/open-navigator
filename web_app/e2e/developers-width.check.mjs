// The Developers page fits a phone screen: no section is wider than the viewport, and the code sample scrolls inside its
// own box instead of widening the page (#2381).
//   node e2e/developers-width.check.mjs [--base http://localhost:5173]
import { chromium } from 'playwright'

const arg = (n, d) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : d }
const base = arg('base', 'http://localhost:5173')
let failures = 0
const ok = (c, m) => { console.log(`  ${c ? 'ok  ' : 'FAIL'} ${m}`); if (!c) failures++ }
const browser = await chromium.launch()

for (const [w, h] of [[360, 740], [420, 900], [1440, 900]]) {
  console.log(`\n${w}x${h}`)
  const page = await browser.newPage({ viewport: { width: w, height: h } })
  await page.goto(`${base}/developers`, { waitUntil: 'networkidle', timeout: 120_000 })
  const fit = await page.evaluate(() => {
    const main = document.querySelector('main')
    const over = [...main.querySelectorAll('h1, h2, p, li, pre, a, button')].filter((e) => {
      const r = e.getBoundingClientRect()
      return r.width > 0 && (r.right > innerWidth + 1 || r.left < -1)
    })
    const pre = main.querySelector('pre')
    return { vw: innerWidth, over: over.slice(0, 3).map((e) => `${e.tagName} "${e.textContent.trim().slice(0, 30)}"`), preRight: pre ? pre.getBoundingClientRect().right : 0 }
  })
  ok(fit.over.length === 0, `nothing extends past the screen${fit.over.length ? `: ${fit.over.join(', ')}` : ''}`)
  ok(fit.preRight <= fit.vw + 1, 'the code sample stays inside the screen (it scrolls in its own box)')
  await page.close()
}

await browser.close()
if (failures) {
  console.log(`\n${failures} failed`)
  process.exit(1)
}
console.log('\nall ok')
