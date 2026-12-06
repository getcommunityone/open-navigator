// Screenshots for the design lab (#2034): node tools/design-lab/shoot.mjs <model> [baseUrl]
// Writes public/design-lab/<model>/shots/<concept>-<width>.png (+ -scoped and any extra views you pass in EXTRA).
import { chromium } from 'playwright'
import { mkdirSync } from 'node:fs'

const [model, base = 'http://127.0.0.1:5173'] = process.argv.slice(2)
if (!model) throw new Error('usage: node tools/design-lab/shoot.mjs <model> [baseUrl]')
const out = `public/design-lab/${model}/shots`
mkdirSync(out, { recursive: true })
const sizes = { 1440: 900, 768: 1024, 390: 844 }
const views = [
  ['search', ''], ['map', ''], ['stories', ''],
  ['search', '?state=AL&city=Tuscaloosa', 'scoped'], ['map', '?state=AL&city=Tuscaloosa', 'scoped'],
  ['stories', '?state=AL&city=Tuscaloosa', 'scoped'],
  ...JSON.parse(process.env.EXTRA ?? '[]'),
]
const browser = await chromium.launch()
for (const [concept, query, tag] of views)
  for (const [w, h] of Object.entries(sizes)) {
    const ctx = await browser.newContext({ viewport: { width: +w, height: h } })
    const page = await ctx.newPage()
    await page.goto(`${base}/design-lab/${model}/${concept}${query}`, { waitUntil: 'networkidle', timeout: 120000 })
    await page.waitForTimeout(2000)
    await page.screenshot({ path: `${out}/${concept}${tag ? `-${tag}` : ''}-${w}.png`, fullPage: true })
    await ctx.close()
  }
await browser.close()
console.log(`saved to ${out}`)
