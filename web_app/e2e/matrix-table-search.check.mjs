// Analysis table search (#894): rapid typing keeps every character and persists via ?q=.
//
//   node e2e/matrix-table-search.check.mjs [--base http://localhost:5173]
//
// Run by hand against a running dev server. Exits 1 on any failure.
import { chromium } from 'playwright'

const arg = (name, dflt) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : dflt
}
const base = arg('base', 'http://localhost:5173')

const browser = await chromium.launch({
  args: ['--use-gl=swiftshader', '--disable-gpu', '--disable-software-rasterizer'],
})
let failures = 0
const check = (label, ok, detail) => {
  if (!ok) failures++
  console.log(`${ok ? 'ok   ' : 'FAIL '} ${label}${ok || !detail ? '' : `: ${detail}`}`)
}

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  await page.goto(`${base}/data-explorer/matrix#table`, { waitUntil: 'networkidle' })
  const input = page.locator('#table input[type="search"]')
  await input.waitFor({ state: 'visible', timeout: 15000 })

  const sample = 'north-carolina-south' // 20 characters
  await input.click()
  await page.keyboard.type(sample, { delay: 30 })

  const typed = await input.inputValue()
  check('all 20 characters remain in table search box', typed === sample, `got ${JSON.stringify(typed)}`)

  // Wait past debounce and verify URL persistence + reload survival.
  await page.waitForTimeout(400)
  const urlQ = new URL(page.url()).searchParams.get('q')
  check('URL ?q= matches typed query after debounce', urlQ === sample, `got ${JSON.stringify(urlQ)}`)

  await page.reload({ waitUntil: 'networkidle' })
  await input.waitFor({ state: 'visible', timeout: 15000 })
  const afterReload = await input.inputValue()
  check('search term survives reload', afterReload === sample, `got ${JSON.stringify(afterReload)}`)
} finally {
  await browser.close()
}

process.exit(failures ? 1 : 0)
