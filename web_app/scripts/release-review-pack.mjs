// Builds the pack a person or another AI model reviews before a release (#4345): one PDF of labelled desktop and phone
// screenshots, the images, the site map, a review prompt, and checks.json with what went wrong on each page.
//
//   node web_app/scripts/release-review-pack.mjs --base http://127.0.0.1:5173 --out ~/review --label v1.0.0-rc.1
//
// It only opens pages, signed out. How it fits in a release: web_docs/docs/development/release-process.md.
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'
import { chromium } from 'playwright'

const { values: args } = parseArgs({
  options: {
    base: { type: 'string', default: 'http://127.0.0.1:5173' },
    out: { type: 'string' },
    label: { type: 'string', default: 'local' },
  },
})
if (!args.out) {
  console.error('Usage: release-review-pack.mjs --out <folder> [--base <url>] [--label <text>]')
  process.exit(2)
}
const base = args.base.replace(/\/$/, '')
const out = resolve(args.out)
const here = dirname(fileURLToPath(import.meta.url))
const siteMap = resolve(here, '../../web_docs/docs/development/site-map.md')

// The main pages, in about the order of site-map.md. A record page is found by a search, so no record id is kept here.
// `screenOnly`: a story fills the window one screen at a time, so only the first screen is taken.
const PAGES = [
  { title: 'Home', path: '/' },
  { title: 'All data stories', path: '/stories' },
  { title: 'Data center story, national', path: '/stories/data-centers', screenOnly: true },
  { title: 'Data center story, Alabama', path: '/stories/data-centers/alabama', screenOnly: true },
  { title: 'Short-term rental story', path: '/stories/short-term-rentals', screenOnly: true },
  { title: 'Data center records', path: '/data-centers' },
  { title: 'Your town', path: '/your-town' },
  { title: 'Town page, Tuscaloosa', path: '/jurisdiction/tuscaloosa_0177256/meetings' },
  { title: 'Our Town Weekly, Tuscaloosa', path: '/this-week/tuscaloosa_0177256' },
  { title: 'Who governs you', path: '/who-governs' },
  { title: 'Near home', path: '/near-home' },
  { title: 'Events', path: '/events' },
  { title: 'Search', path: '/search?q=data%20centers' },
  { title: 'Decision', record: 'decisions', prefix: '/decisions/' },
  { title: 'State bill or local law', record: 'bills', prefix: '/bill' },
  { title: 'Browse topics', path: '/browse-topics' },
  { title: 'Where towns stand', path: '/where-towns-stand' },
  { title: 'Money and talk', path: '/money-and-talk' },
  { title: 'Nonprofits', path: '/nonprofits' },
  { title: 'Officials', path: '/people' },
  { title: 'Take action', path: '/explore' },
  { title: 'Chat and contact', path: '/chat' },
  { title: 'How it works', path: '/how-it-works' },
  { title: 'About', path: '/about' },
  { title: 'Corrections', path: '/corrections' },
  { title: 'Developers', path: '/developers' },
]
const VIEWS = {
  desktop: { context: { viewport: { width: 1280, height: 900 } }, maxHeight: 2200 },
  phone: { context: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }, maxHeight: 2400 },
}
const QUIET_MS = 2000
const MAX_WAIT_MS = 45_000
const STEADY_SHOTS = 4
const MAX_SETTLE_MS = 40_000

async function recordPath(type, prefix) {
  const res = await fetch(`${base}/api/search/?q=data%20centers&types=${type}&limit=10`)
  if (!res.ok) return null
  const { results } = await res.json()
  const rows = Array.isArray(results) ? results : Object.values(results ?? {}).flat()
  return rows.map((r) => r.url).find((u) => u?.startsWith(prefix)) ?? null
}

/**
 * Wait until the screen stops changing: maps draw after their data arrives, so a quiet network isn't enough. True when
 * nothing on screen says "Loading" and STEADY_SHOTS shots in a row are the same; false after MAX_SETTLE_MS.
 */
async function settle(page) {
  const started = Date.now()
  let last = null
  let same = 0
  while (Date.now() - started < MAX_SETTLE_MS) {
    await page.waitForTimeout(1000)
    const shot = await page.screenshot({ type: 'jpeg', quality: 40 })
    same = last?.equals(shot) ? same + 1 : 0
    last = shot
    const loading = await page.evaluate(() =>
      [...document.querySelectorAll('p, span, div, h2, h3, td')].some((el) => {
        if (el.childElementCount > 0 || !/^Loading\b/.test(el.textContent.trim())) return false
        const box = el.getBoundingClientRect()
        return box.width > 1 && box.height > 1 && box.top < innerHeight && box.bottom > 0
      }),
    )
    if (!loading && same >= STEADY_SHOTS - 1) return true
  }
  return false
}

async function capture(browser, path, name, image, screenOnly) {
  const { context: options, maxHeight } = VIEWS[name]
  const context = await browser.newContext({ ...options, userAgent: 'Mozilla/5.0 (compatible; open-navigator)' })
  const page = await context.newPage()
  const failed = new Set()
  const errors = new Set()
  page.on('response', (r) => {
    if (r.status() >= 400 && r.url().startsWith(base)) failed.add(`${r.status()} ${r.url().slice(base.length)}`)
  })
  let open = 0
  let lastChange = Date.now()
  const count = (by) => (r) => {
    if (!r.url().includes('/api/')) return
    open += by
    lastChange = Date.now()
  }
  page.on('request', count(1))
  page.on('requestfinished', count(-1))
  page.on('requestfailed', count(-1))
  page.on('pageerror', (e) => errors.add(String(e).slice(0, 200)))
  const view = {}
  try {
    await page.goto(base + path, { waitUntil: 'load', timeout: 60_000 })
    // Ready when no API request is open and none has started or ended for QUIET_MS.
    const started = Date.now()
    await page.waitForTimeout(QUIET_MS)
    while ((open > 0 || Date.now() - lastChange < QUIET_MS) && Date.now() - started < MAX_WAIT_MS)
      await page.waitForTimeout(250)
    view.seconds = Math.round((Date.now() - started) / 1000)
    view.stillLoading = open > 0
    Object.assign(
      view,
      await page.evaluate(() => ({
        notFound: document.body.innerText.includes('Page Not Found'),
        sidewaysScroll: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
        height: document.documentElement.scrollHeight,
      })),
    )
    // A taller window, not a full-page shot: that one draws the fixed bottom bar across the middle of the page.
    const height = screenOnly ? options.viewport.height : Math.min(Math.max(view.height, options.viewport.height), maxHeight)
    // Keep screen-high sections at their normal height, or they stretch with the window and leave a blank gap (#4381).
    await page.evaluate(() => {
      for (const el of document.querySelectorAll('main, main *')) {
        const { minHeight } = getComputedStyle(el)
        if (parseFloat(minHeight) > 0 && minHeight.endsWith('px')) el.style.minHeight = minHeight
      }
    })
    await page.setViewportSize({ ...options.viewport, height })
    view.settled = await settle(page)
    await page.screenshot({ path: join(out, 'images', image), type: 'jpeg', quality: 72 })
    view.image = image
    view.cut = !screenOnly && view.height > maxHeight
  } catch (e) {
    view.problem = String(e).slice(0, 200)
  }
  await context.close()
  return { ...view, failed: [...failed], errors: [...errors] }
}

const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
const ENTITIES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }
const escapeHtml = (s) => s.replace(/[&<>"]/g, (c) => ENTITIES[c])

mkdirSync(join(out, 'images'), { recursive: true })
const browser = await chromium.launch()
const checks = []
for (const [i, { title, path: fixed, record, prefix, screenOnly }] of PAGES.entries()) {
  const path = fixed ?? (await recordPath(record, prefix))
  const entry = { title, path, views: {} }
  checks.push(entry)
  if (!path) entry.problem = 'no record found to open'
  else
    for (const name of Object.keys(VIEWS)) {
      const image = `${String(i + 1).padStart(2, '0')}-${slug(title)}-${name}.jpg`
      entry.views[name] = await capture(browser, path, name, image, screenOnly)
    }
  console.log(`${i + 1}/${PAGES.length} ${title}`)
}

const figure = (view, name) => {
  if (!view?.image) return `<p>No ${name} screenshot.</p>`
  const data = readFileSync(join(out, 'images', view.image)).toString('base64')
  const note = view.cut ? ': the page goes on below this' : ''
  return `<figure class="${name}"><img src="data:image/jpeg;base64,${data}"><figcaption>${name}${note}</figcaption></figure>`
}
const sections = checks.map(
  (c, i) => `<section><h1>${i + 1}. ${escapeHtml(c.title)}</h1><p>${escapeHtml(c.path ?? c.problem)}</p>
    <div>${figure(c.views.desktop, 'desktop')}${figure(c.views.phone, 'phone')}</div></section>`,
)
const pdf = await browser.newPage()
await pdf.setContent(
  `<!doctype html><meta charset="utf-8"><style>
    body{font:15px system-ui;margin:0} section{break-after:page;padding:24px} h1{font-size:22px;margin:0}
    p{margin:4px 0 12px;color:#444} div{display:flex;gap:20px;align-items:flex-start} figure{margin:0}
    figcaption{color:#444;font-size:13px} img{border:1px solid #bbb;display:block}
    .desktop img{width:900px} .phone img{width:290px}
  </style>${sections.join('')}`,
  { waitUntil: 'load' },
)
await pdf.pdf({ path: join(out, 'release-review.pdf'), width: '1280px', height: '1920px', printBackground: true })
await browser.close()

copyFileSync(siteMap, join(out, 'site-map.md'))
const prompt = readFileSync(join(here, 'release-review-prompt.txt'), 'utf8')
writeFileSync(join(out, 'prompt.txt'), prompt.replace('{{LABEL}}', args.label))
writeFileSync(join(out, 'checks.json'), JSON.stringify({ label: args.label, base, pages: checks }, null, 2))

let problems = 0
for (const c of checks) {
  const notes = c.problem ? [c.problem] : []
  for (const [name, v] of Object.entries(c.views)) {
    if (v.problem) notes.push(`${name}: ${v.problem}`)
    if (v.notFound) notes.push(`${name}: not found page`)
    if (v.stillLoading) notes.push(`${name}: still loading after ${v.seconds} s`)
    if (v.sidewaysScroll) notes.push(`${name}: scrolls sideways`)
    for (const note of [...v.failed, ...v.errors]) notes.push(`${name}: ${note}`)
  }
  if (!notes.length) continue
  problems += 1
  console.log(`PROBLEM ${c.title} (${c.path}): ${notes.join('; ')}`)
}
console.log(`${checks.length} pages, ${problems} with problems. Pack: ${out}`)
process.exitCode = problems ? 1 : 0
