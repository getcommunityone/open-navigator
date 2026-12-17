// Home topic landing check (#4307): after a header topic pill, or a link to /#data-stories, the whole story headline is
// below the sticky header, and close under it.
//   node e2e/home-topic-landing.check.mjs [--base http://localhost:5173]
import { chromium } from 'playwright'

const arg = (n, d) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : d }
const base = arg('base', 'http://localhost:5173')
const TOPIC = 'homelessness-and-shelters'
const VIEWPORTS = [[1712, 870], [1370, 700], [1100, 800], [390, 800]]
let failures = 0
const ok = (c, m) => { console.log(`  ${c ? 'ok  ' : 'FAIL'} ${m}`); if (!c) failures++ }

const browser = await chromium.launch()
for (const [width, height] of VIEWPORTS) {
  console.log(`\n${width}x${height}`)
  const ctx = await browser.newContext({ viewport: { width, height }, reducedMotion: 'reduce' })
  const page = await ctx.newPage()
  /** Pixels from the header's bottom edge to the top of the headline; negative when the header covers it. */
  const gap = () => page.evaluate(() => {
    const header = document.querySelector('.site-header').getBoundingClientRect()
    const headline = document.querySelector('#data-stories h1, #data-stories h2').getBoundingClientRect()
    return Math.round(headline.top - header.bottom)
  })
  const landed = (g, how) => ok(g >= 0 && g <= 40, `${how}: the headline starts ${g}px below the header`)

  await page.goto(`${base}/?scope=national&topic=${TOPIC}#data-stories`, { waitUntil: 'domcontentloaded', timeout: 120_000 })
  await page.waitForSelector('#data-stories h1, #data-stories h2', { timeout: 120_000 })
  await page.waitForTimeout(5000) // the hash scroll settles for 4s while the page fills in (#975)
  landed(await gap(), 'link to #data-stories')

  // Phones have no pill row on home; the headline picker is right there.
  await page.goto('about:blank')
  await page.goto(`${base}/?scope=national`, { waitUntil: 'domcontentloaded', timeout: 120_000 })
  await page.waitForSelector('#data-stories h1, #data-stories h2', { timeout: 120_000 })
  await page.waitForTimeout(3000)
  const pill = page.locator(`.site-header .sh-pill[href*="${TOPIC}"]`).first()
  if (width >= 1024) {
    await pill.click()
    await page.waitForTimeout(3000)
    landed(await gap(), 'topic pill')
  }
  await ctx.close()
}
await browser.close()
console.log(failures ? `\n${failures} failed` : '\nall passed')
process.exit(failures ? 1 : 0)
