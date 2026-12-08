// #2402 screenshots: node tools/design-lab/shoot-2402.cjs <baseUrl> <atlasDir> [layer]
// Drilled state maps on the home page at desktop (1440) and phone (390). The us-atlas files are read from <atlasDir>
// (the jsdelivr CDN is not reachable from every sandbox); the API is whatever the dev server proxies to.
const { chromium } = require('playwright')
const fs = require('node:fs')
const path = require('node:path')

const [base = 'http://127.0.0.1:5173', atlas, layer = ''] = process.argv.slice(2)
const out = path.join(__dirname, 'screens-2402')
fs.mkdirSync(out, { recursive: true })
const SIZES = { desktop: [1440, 900], phone: [390, 844] }

;(async () => {
  const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : {})
  for (const state of (process.env.STATES ?? 'AL,WA').split(',')) {
    for (const [name, [w, h]] of Object.entries(SIZES)) {
      const page = await (await browser.newContext({ viewport: { width: w, height: h } })).newPage()
      if (atlas)
        await page.route('**/us-atlas@3/*.json', (route) => {
          const f = route.request().url().split('/').pop()
          route.fulfill({ status: 200, contentType: 'application/json', headers: { 'access-control-allow-origin': '*' }, body: fs.readFileSync(path.join(atlas, f)) })
        })
      await page.goto(`${base}/?state=${state}${layer ? `&layer=${layer}` : ''}`, { waitUntil: 'networkidle', timeout: 120000 })
      await page.waitForSelector('svg[data-map="county"][data-grid-complete]', { timeout: 60000 })
      await page.waitForTimeout(1500)
      const el = await page.$('.home-story-map')
      await (el ?? page).screenshot({ path: path.join(out, `${state.toLowerCase()}-${layer || 'default'}-${name}.png`) })
      await page.close()
    }
  }
  await browser.close()
})()
