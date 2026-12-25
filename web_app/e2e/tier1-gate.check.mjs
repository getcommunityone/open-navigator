// Tier-1 deterministic Playwright layout & policy gate for web_app (#5190).
// Checks 1440×900, 768×900, and 390×844 across core routes for:
//   - zero horizontal overflow
//   - zero header overflow / nav collision
//   - zero broken visible images
//   - zero unexpected console/page errors
//   - exact NEUTRAL_LINE presence on neutral-gated routes
//
// Run against a local frontend:
//   node e2e/tier1-gate.check.mjs [baseUrl]
import { chromium } from 'playwright'

const BASE = process.argv[2] || process.env.BASE_URL || 'http://127.0.0.1:5173'
const NEUTRAL_LINE =
  'For information and research only. CommunityOne is a nonprofit and takes no position on legislation, ballot measures, candidates, parties or religion.'

const VIEWPORTS = [
  { name: 'desktop', width: 1440, height: 900, isMobile: false },
  { name: 'tablet', width: 768, height: 900, isMobile: false },
  { name: 'phone', width: 390, height: 844, isMobile: true },
]

const ROUTES = ['/', '/search', '/stories']

const failures = []
const consoleErrors = []

const browser = await chromium.launch()
try {
  for (const vp of VIEWPORTS) {
    const context = await browser.newContext({
      viewport: { width: vp.width, height: vp.height },
      isMobile: vp.isMobile,
      hasTouch: vp.isMobile,
    })
    const page = await context.newPage()
    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(`${vp.name}: ${msg.text()}`)
    })
    page.on('pageerror', (err) => consoleErrors.push(`${vp.name}: ${err.message}`))

    for (const route of ROUTES) {
      await page.goto(`${BASE}${route}`, { waitUntil: 'domcontentloaded' })
      await page.waitForTimeout(800)

      const res = await page.evaluate((neutral) => {
        const sw = document.documentElement.scrollWidth
        const iw = window.innerWidth
        const hdr = document.querySelector('header')
        const hdrOv = hdr ? hdr.scrollWidth > hdr.clientWidth + 2 : false
        const broken = Array.from(document.querySelectorAll('img'))
          .filter((img) => img.offsetParent !== null && img.complete && img.naturalWidth === 0)
          .map((img) => img.getAttribute('src'))
        const hasNeutral = document.body.innerText.includes(neutral)
        return { sw, iw, hdrOv, broken, hasNeutral }
      }, NEUTRAL_LINE)

      if (res.sw > res.iw + 1) {
        failures.push(`${vp.name} ${route}: horizontal overflow (${res.sw}/${res.iw})`)
      }
      if (res.hdrOv) {
        failures.push(`${vp.name} ${route}: header horizontal overflow`)
      }
      if (res.broken.length > 0) {
        failures.push(`${vp.name} ${route}: broken images ${res.broken.join(', ')}`)
      }
      if (route === '/stories' && !res.hasNeutral) {
        failures.push(`${vp.name} ${route}: missing exact NEUTRAL_LINE`)
      }
    }
    await context.close()
  }
} finally {
  await browser.close()
}

if (consoleErrors.length > 0) {
  failures.push(`console/page errors: ${consoleErrors.slice(0, 5).join(' | ')}`)
}

if (failures.length > 0) {
  console.error('Tier-1 gate FAILED:')
  for (const f of failures) console.error(`  - ${f}`)
  process.exit(1)
}

console.log(`Tier-1 gate PASSED (${VIEWPORTS.length} viewports x ${ROUTES.length} routes, 0 failures).`)
