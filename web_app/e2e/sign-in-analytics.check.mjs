// #4306: a finished sign-in sends GA one event (sign_up or login) and never the session token. Every hit is caught and
// dropped here, so nothing reaches our GA property. `?ga_debug=1` turns GA on for a local host.
// Run: node e2e/sign-in-analytics.check.mjs [base]   (a running app; default http://localhost:5173)
import { chromium } from 'playwright'

const base = process.argv[2] ?? 'http://localhost:5173'
const TOKEN = 'secret-test-token'
const browser = await chromium.launch()
let failed = false
for (const auth of ['sign_up', 'login']) {
  const page = await browser.newPage()
  const hits = []
  await page.route(/google-analytics\.com|analytics\.google\.com|googletagmanager\.com\/(?!gtag\/js)/, (route) => {
    const r = route.request()
    hits.push(`${decodeURIComponent(r.url())}\n${decodeURIComponent(r.postData() ?? '')}`)
    return route.fulfill({ status: 204 })
  })
  await page.route('**/api/auth/me', (route) => route.fulfill({ json: { id: 1, email: 'reader@example.com' } }))
  await page.goto(`${base}/?ga_debug=1&token=${TOKEN}&auth=${auth}&auth_method=google`, { waitUntil: 'commit' })
  for (let i = 0; i < 90 && !hits.some((h) => h.includes(`en=${auth}`)); i++) await page.waitForTimeout(1000)
  await page.waitForTimeout(6000) // a second, late copy would show here
  const all = hits.join('\n')
  const count = (all.match(new RegExp(`en=${auth}(?![a-z_])`, 'g')) ?? []).length
  const pageViews = (all.match(/en=page_view/g) ?? []).length
  const leaked = all.includes(TOKEN) || page.url().includes(TOKEN)
  const ok = count === 1 && pageViews > 0 && !leaked
  if (!ok) failed = true
  console.log(`${ok ? 'ok' : 'FAIL'}: ${auth} sent ${count} time(s), ${pageViews} page view(s), token ${leaked ? 'LEAKED' : 'not sent'}, ${hits.length} hit(s)`)
  await page.close()
}
await browser.close()
process.exit(failed ? 1 : 0)
