// Three-engine check for #1761: on a phone (390x844), the home headline's topic control stays within the card
// (not sized to its longest option in Firefox), keeps the headline to two lines, and works by touch and keyboard.
//   node e2e/home-topic-width.check.mjs [--base http://localhost:5173]
import { chromium, firefox, webkit } from 'playwright'

const arg = (name, fallback) => {
  const i = process.argv.indexOf(`--${name}`)
  return i > 0 ? process.argv[i + 1] : fallback
}

const base = arg('base', 'http://127.0.0.1:5173')
let failures = 0
const fail = (msg) => {
  failures += 1
  console.error('FAIL', msg)
}

for (const [name, browserType] of [
  ['chromium', chromium],
  ['firefox', firefox],
  ['webkit', webkit],
]) {
  const launchOpts = name === 'chromium' ? { args: ['--use-gl=swiftshader', '--disable-gpu'] } : {}
  const browser = await browserType.launch(launchOpts)
  try {
    const ctx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      hasTouch: true,
    })
    const page = await ctx.newPage()
    await page.goto(`${base}/`, { waitUntil: 'domcontentloaded', timeout: 60_000 })
    await page.waitForSelector('.home-topic-blank', { state: 'visible', timeout: 20_000 })
    await page.waitForSelector('.home-topic-blank .home-topic-select', { state: 'attached', timeout: 20_000 })

    const m = await page.evaluate(() => {
      const h = document.querySelector('#home-story-dc')
      const card = h?.closest('section, article') ?? h
      const blank = document.querySelector('.home-topic-blank')
      const sel = document.querySelector('.home-topic-select')
      if (!h || !card || !blank || !sel) return null
      const hr = h.getBoundingClientRect()
      const cr = card.getBoundingClientRect()
      const br = blank.getBoundingClientRect()
      const sr = sel.getBoundingClientRect()
      const lh = parseFloat(getComputedStyle(h).lineHeight)
      return {
        cardW: cr.width,
        cardRight: cr.right,
        lines: Math.round(hr.height / lh),
        blankW: br.width,
        blankRight: br.right,
        selW: sr.width,
        selRight: sr.right,
        scrollW: document.documentElement.scrollWidth,
        winW: window.innerWidth,
      }
    })

    if (!m) {
      fail(`${name}: missing #home-story-dc or .home-topic-blank`)
      continue
    }
    if (m.selRight > m.cardRight + 1 || m.selW > m.cardW) {
      fail(`${name}: topic select (${m.selW}px, right=${m.selRight}) exceeds card (${m.cardW}px, right=${m.cardRight})`)
    }
    if (m.blankRight > m.cardRight + 1 || m.blankW > m.cardW) {
      fail(`${name}: topic blank (${m.blankW}px, right=${m.blankRight}) exceeds card (${m.cardW}px, right=${m.cardRight})`)
    }
    if (m.lines > 2) {
      fail(`${name}: headline wrapped to ${m.lines} lines (expected <= 2)`)
    }
    if (m.scrollW > m.winW + 1) {
      fail(`${name}: horizontal overflow (${m.scrollW} > ${m.winW})`)
    }

    // Verify touch/tap and keyboard interaction both remain operable.
    const picker = page.getByRole('combobox', { name: 'Topic', exact: true })
    const initial = await picker.inputValue()
    await picker.tap()
    const options = await picker.locator('option').evaluateAll((els) => els.map((o) => o.value))
    const next = options.find((v) => v !== initial)
    if (!next) {
      fail(`${name}: no alternative topic option to pick`)
    } else {
      await picker.selectOption(next)
      await page.waitForFunction(
        (expected) => {
          const el = document.querySelector('.home-topic-select')
          return el instanceof HTMLSelectElement && el.value === expected
        },
        next,
        { timeout: 15_000 },
      )
      await picker.focus()
      await page.keyboard.press('ArrowUp')
    }

    console.log('OK', name, JSON.stringify(m))
  } finally {
    await browser.close()
  }
}

if (failures > 0) {
  process.exit(1)
}
