// Verify the compact shared header, scoped home link and search and account controls at mobile and desktop widths.
//   node e2e/home-link.check.mjs [--base http://localhost:5173] [--shots <dir>] [--width 360|412|1440]
import { chromium } from 'playwright'

const arg = (n, d) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : d }
const base = arg('base', 'http://localhost:5173')
const shots = arg('shots', null)
const only = arg('width', null)
const sizes = [[360, 740], [412, 915], [1440, 900]].filter(([w]) => !only || w === Number(only))
if (!sizes.length) throw new Error(`--width ${only}: use 360, 412 or 1440`)
let failures = 0
const ok = (c, m) => { console.log(`  ${c ? 'ok  ' : 'FAIL'} ${m}`); if (!c) failures++ }
/** True once `test` holds, or false after ten seconds: these parts change a moment after the page's address does. */
const soon = async (test) => {
  for (let i = 0; i < 40; i++) {
    if (await test()) return true
    await new Promise((done) => setTimeout(done, 250))
  }
  return false
}
const browser = await chromium.launch()
const saved = { state: 'AL', city: 'Tuscaloosa' }

for (const [w, h] of sizes) {
  console.log(`\n${w}x${h}`)
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, reducedMotion: 'reduce' })
  const page = await ctx.newPage()
  await page.addInitScript((loc) => localStorage.setItem('user_location', JSON.stringify(loc)), saved)
  const storyUrl = `${base}/stories/data-centers?state=AL&city=Tuscaloosa`
  await page.goto(storyUrl, { waitUntil: 'networkidle', timeout: 120_000 })
  const mark = page.locator('[data-testid="header-home-link"]')
  ok((await mark.getAttribute('aria-label')) === 'C1, CommunityOne Navigator home', 'the mark is named "C1, CommunityOne Navigator home"')
  const text = (await mark.evaluate((el) => el.innerText)).trim()
  ok(/C1|CommunityOne/.test(text), `and shows a visible label (${text.replace(/\n/g, ' / ')})`)
  const fit = await page.evaluate(() => {
    const hd = document.querySelector('.site-header'), inner = document.querySelector('.sh-top')
    const t = document.querySelector('[data-testid="header-place-toggle"]')?.getBoundingClientRect()
    return { over: hd.scrollWidth > innerWidth + 1, tall: inner.getBoundingClientRect().height, tr: t ? t.right : null, tl: t ? t.left : null, vw: innerWidth }
  })
  ok(!fit.over, 'no horizontal overflow in the header')
  // Phones (<640px): one row, brand · State/National · account; links live in the account menu. Tablets: the toggle
  // takes a second row (#1566).
  const phone = w < 640
  ok(fit.tall <= (phone || w >= 1024 ? 52 : 100), `primary header is compact (${Math.round(fit.tall)}px)`)
  ok(fit.tl !== null && fit.tl >= 0 && fit.tr <= fit.vw, 'the place toggle is fully on screen at every width')
  const nav = await page.locator('.site-header .sh-nav').boundingBox()
  const brand = await page.locator('.site-header .sh-brand').boundingBox()
  if (phone) {
    ok(nav === null, 'phones keep the text links out of the header row')
    ok(fit.tl > brand.x + brand.width - 1, 'phones show State/National in the header row beside the mark')
  } else {
    ok(nav && nav.x + nav.width <= w && nav.x > brand.x + brand.width, 'the text links are visible, right of the brand')
  }
  if (w >= 1024) {
    const account = await page.locator('.site-header').getByRole('button', { name: 'Sign in / Register', exact: true }).boundingBox()
    ok(fit.tr < nav.x && nav.x + nav.width < account.x, 'the desktop text links sit between the place toggle and the account control')
  }
  ok(await page.getByRole('button', { name: /^(Open|Close) menu$/ }).count() === 0, 'there is no hamburger menu at any width')
  const header = page.locator('.site-header')
  const selectedStory = header.locator('.sh-trend .sh-pill[aria-current=true]')
  ok(await selectedStory.evaluate((pill) => Number(getComputedStyle(pill).fontWeight) >= 700), 'the current story pill uses bold text')
  const account = header.getByRole('button', { name: 'Sign in / Register', exact: true })
  ok(await account.count() === 1, 'the header has one guest account control')
  ok((await account.boundingBox()).height <= 36, 'the guest control is compact')
  const bar = page.locator('.phone-nav')
  if (!phone) {
    const names = await header.locator('.sh-nav a').allInnerTexts()
    ok(names.map((n) => n.trim()).join('|') === 'How it works', `the header link after the Your Town and National items is How it works (${names.join(', ')})`)
  }
  ok(await soon(async () => !(await bar.isVisible())), 'a story has its own bottom bar, so the phone bar is hidden there')
  await account.click()
  const google = header.getByRole('button', { name: 'Continue with Google', exact: true })
  await google.waitFor({ timeout: 5000 })
  ok(await google.isVisible(), 'the guest dropdown shows sign-in providers')
  // Owner, 2027-01-02 (#6100): Google is the first thing in the menu, and the menu has no scroll bar.
  const menu = header.getByTestId('account-menu')
  ok((await menu.locator('button, a').first().innerText()).trim() === 'Continue with Google', 'Google sign-in is the first thing in the menu')
  ok(await menu.evaluate((m) => m.scrollHeight <= m.clientHeight), 'the account menu needs no scroll bar')
  ok(await header.getByRole('switch', { name: /^Story sound: (On|Off)$/ }).isVisible(), 'on a story the account dropdown has the story sound switch')
  ok((await menu.getByText(/^(Home|Reels|My Town|Maps|Search)$/).count()) === 0, 'the account menu repeats no link of the header or the phone bar')
  await account.click()
  ok(await header.locator('.sh-search').isVisible() === !phone, 'wider screens, and only they, show the header search box')
  // The header box searches from any page; the search section on home is reached by its address.
  await page.goto(`${base}/?state=AL&city=Tuscaloosa#search`)
  await page.waitForURL((url) => url.pathname === '/' && url.hash === '#search')
  const kept = new URL(page.url()).searchParams
  ok(kept.get('state') === 'AL' && kept.get('city') === 'Tuscaloosa', 'Search opens its section on home and keeps the place')
  ok(await soon(async () => phone === await bar.isVisible()), 'phones, and only phones, have the bottom bar')
  if (phone) {
    const items = (await bar.locator('a').allInnerTexts()).map((n) => n.trim()).join('|')
    ok(items === 'Your Town|National|How it works|Search', `the bar has the four sections (${items})`)
    ok((await bar.locator('a[aria-current=page]').innerText()).trim() === 'Search', 'and marks Search as the current page')
  }
  // The box suggests as you type, so its role is combobox (#4921).
  const searchBox = page.getByTestId('search-section').getByRole('combobox')
  ok((await searchBox.boundingBox()).width >= 180, 'the search box is wide enough to type in')
  await searchBox.fill('data centers')
  await searchBox.press('Enter')
  await page.waitForURL((url) => url.searchParams.get('q') === 'data centers')
  const searchUrl = new URL(page.url())
  ok(searchUrl.searchParams.get('state') === 'AL' && searchUrl.searchParams.get('city') === 'Tuscaloosa', 'submitting search keeps the query and place')
  const filters = page.getByRole('dialog', { name: 'Filters', exact: true })
  await page.getByRole('button', { name: /^Filters/ }).click()
  await filters.waitFor()
  ok(true, 'Search opens its filters from the button beside its box')
  await filters.getByRole('button', { name: 'Close search filters' }).click()
  await page.goto(storyUrl, { waitUntil: 'domcontentloaded' })
  ok(await header.evaluate((element) => getComputedStyle(element).borderBottomWidth === '1px'), 'the header keeps its thin divider')
  const close = page.locator('[data-testid="story-close"]')
  await close.waitFor({ timeout: 20000 }).catch(() => {})
  if (await close.count()) {
    ok((await close.getAttribute('title')) === 'Close · back to home', 'the story close says "Close · back to home"')
    ok((await close.innerText()).includes('Close'), 'and shows a "Close" caption')
  }
  if (phone) ok(!(await header.locator('.sh-trend').isVisible()), 'a phone\u2019s story has no topic row')
  if (shots) await page.screenshot({ path: `${shots}/home-${w}-story.png`, clip: { x: 0, y: 0, width: w, height: 160 } })
  await mark.click()
  await page.waitForURL((u) => u.pathname === '/', { timeout: 8000 }).catch(() => {})
  const u = new URL(page.url())
  ok(u.pathname === '/' && u.searchParams.get('state') === 'AL' && u.searchParams.get('city') === 'Tuscaloosa', `the mark goes to / and keeps the place (${u.pathname}${u.search})`)
  const trend = header.locator('.sh-trend')
  ok(!(await trend.isVisible()), 'home has no topic row')
  if (w >= 1024) {
    // Home and /stories have no row at any width (#5116, #5143); the topic browse page keeps it.
    await page.goto(`${base}/browse-topics?state=AL&city=Tuscaloosa`, { waitUntil: 'domcontentloaded' })
    // A topic chip always opens the topic's own page (#5116), and the page's own bar then replaces the row (#4774).
    const pill = trend.locator('.sh-pill[href^="/stories/"]').first()
    await pill.waitFor()
    const topicPath = new URL(await pill.getAttribute('href'), page.url()).pathname
    await pill.click()
    await page.waitForURL((url) => url.pathname === topicPath)
    const topicUrl = new URL(page.url())
    // A story's address holds the state in its path: /stories/data-centers/alabama?city=Tuscaloosa.
    ok(topicPath.endsWith('/alabama') && topicUrl.searchParams.get('city') === 'Tuscaloosa', `a topic chip opens the topic's page and keeps the place (${topicUrl.pathname}${topicUrl.search})`)
    ok(await soon(async () => !(await trend.isVisible())), "the topic's page has no second topic row")
  }
  if (w === 360) {
    await page.goto(`${base}/browse-topics?state=AL&city=Tuscaloosa`, { waitUntil: 'domcontentloaded' })
    const row = header.locator('.sh-trend')
    const scroller = row.locator('.sh-trend-scroll')
    await scroller.evaluate((el) => { el.scrollLeft = 0 })
    await row.getByRole('button', { name: 'More topics' }).click({ timeout: 15000 })
    ok(await scroller.evaluate((el) => el.scrollLeft > 0), 'the right arrow scrolls the topic row')
    ok(await row.locator('.sh-pill').evaluateAll((items) => new Set(items.map((pill) => pill.offsetTop)).size === 1), 'the topic pills stay on one line')
  }
  if (shots) await page.screenshot({ path: `${shots}/home-${w}-home.png`, clip: { x: 0, y: 0, width: w, height: 160 } })
  await ctx.close()
}
const signedIn = await browser.newPage({ viewport: { width: 1440, height: 900 } })
await signedIn.addInitScript(() => localStorage.setItem('auth_token', 'header-test-token'))
await signedIn.route('**/auth/me', (route) => route.fulfill({
  json: { id: 1, full_name: 'Test Account', email: 'header@example.test' },
}))
await signedIn.goto(`${base}/stories/data-centers`, { waitUntil: 'domcontentloaded' })
const profile = signedIn.getByRole('button', { name: 'Profile menu for Test Account' })
await profile.waitFor()
const nameBox = await profile.getByText('Test Account').boundingBox()
const avatarBox = await profile.getByText('T', { exact: true }).boundingBox()
ok(avatarBox.x > nameBox.x && avatarBox.x + avatarBox.width > 0, 'the signed-in avatar is to the right of the account name')
await profile.click()
ok(await signedIn.getByRole('button', { name: 'My Profile', exact: true }).isVisible(), 'the profile dropdown includes My Profile')
await signedIn.close()
await browser.close()
console.log(failures ? `\n${failures} FAILED` : '\nall ok')
process.exit(failures ? 1 : 0)
