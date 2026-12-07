// Verify the compact shared header, scoped home link and search and account controls at mobile and desktop widths.
//   node e2e/home-link.check.mjs [--base http://localhost:5173] [--shots <dir>]
import { chromium } from 'playwright'

const arg = (n, d) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : d }
const base = arg('base', 'http://localhost:5173')
const shots = arg('shots', null)
let failures = 0
const ok = (c, m) => { console.log(`  ${c ? 'ok  ' : 'FAIL'} ${m}`); if (!c) failures++ }
const browser = await chromium.launch()
const saved = { state: 'AL', city: 'Tuscaloosa' }

for (const [w, h] of [[360, 740], [412, 915], [1440, 900]]) {
  console.log(`\n${w}x${h}`)
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, reducedMotion: 'reduce' })
  const page = await ctx.newPage()
  await page.addInitScript((loc) => localStorage.setItem('user_location', JSON.stringify(loc)), saved)
  const storyUrl = `${base}/stories/data-centers?state=AL&city=Tuscaloosa`
  await page.goto(storyUrl, { waitUntil: 'networkidle', timeout: 120_000 })
  const mark = page.locator('[data-testid="header-home-link"]')
  ok((await mark.getAttribute('aria-label')) === 'CommunityOne Navigator home', 'the mark is named "CommunityOne Navigator home"')
  const text = (await mark.evaluate((el) => el.innerText)).trim()
  ok(/C1|Open Navigator/.test(text), `and shows a visible label (${text.replace(/\n/g, ' / ')})`)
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
    const search = await page.locator('.site-header .sh-search-controls').boundingBox()
    ok(fit.tr < nav.x && nav.x + nav.width < search.x && search.x - nav.x - nav.width <= 20, 'the desktop text links sit in the right-hand control group')
  }
  ok(await page.getByRole('button', { name: /^(Open|Close) menu$/ }).count() === 0, 'there is no hamburger menu at any width')
  const header = page.locator('.site-header')
  const selectedStory = header.locator('.sh-trend .sh-pill[aria-current=true]')
  ok(await selectedStory.evaluate((pill) => Number(getComputedStyle(pill).fontWeight) >= 700), 'the current story pill uses bold text')
  const account = header.getByRole('button', { name: 'Register/Login', exact: true })
  ok(await account.count() === 1, 'the header has one guest account control')
  ok((await account.boundingBox()).height <= 36, 'the guest control is compact')
  ok(await header.getByRole('link', { name: /^(Home|Search)$/ }).count() === 0, 'the header omits Home and Search links')
  await account.click()
  const google = header.getByRole('button', { name: /^google$/i })
  await google.waitFor({ timeout: 5000 })
  ok(await google.isVisible(), 'the guest dropdown shows sign-in providers')
  ok(await header.getByRole('switch', { name: /^Story sound: (On|Off)$/ }).isVisible(), 'on a story the account dropdown has the story sound switch')
  const menuLinks = header.locator('a.sh-dd-nav:visible')
  ok((await menuLinks.count()) === (phone ? 3 : 0), phone ? 'on phones the account menu has Data Stories, How It Works and Search' : 'wider screens keep the links out of the account menu')
  await account.click()
  ok(await header.getByRole('searchbox').count() === 0, 'the header has no search field')
  const clickSearch = async () => {
    if (phone) {
      await account.click()
      await header.getByRole('link', { name: 'Search', exact: true }).click()
    } else {
      await header.getByRole('link', { name: 'Search meetings and stories' }).click()
    }
  }
  await clickSearch()
  await page.waitForURL((url) => url.pathname === '/' && url.hash === '#search')
  const searchSection = page.locator('#search')
  await page.waitForFunction(() => {
    const header = document.querySelector('.site-header')?.getBoundingClientRect()
    const section = document.querySelector('#search')?.getBoundingClientRect()
    return header && section && section.top >= header.bottom - 2 && section.top < header.bottom + 90
  })
  ok(new URL(page.url()).searchParams.get('city') === 'Tuscaloosa', 'the search icon opens the home search section and keeps the place')
  await page.evaluate(() => window.scrollTo(0, 0))
  await clickSearch()
  await page.waitForFunction(() => document.querySelector('#search')?.getBoundingClientRect().top < 200)
  ok(await searchSection.getByRole('heading', { name: 'Search your community' }).isVisible(), 'clicking search on home scrolls to the search section')
  const searchBox = searchSection.locator('input').first()
  await searchBox.fill('data centers')
  await searchBox.press('Enter')
  await page.waitForURL((url) => url.pathname === '/search')
  const searchUrl = new URL(page.url())
  ok(searchUrl.searchParams.get('q') === 'data centers' && searchUrl.searchParams.get('state') === 'AL' && searchUrl.searchParams.get('city') === 'Tuscaloosa', 'submitting search keeps the query and place')
  const sliders = header.getByRole('link', { name: 'Open search filters' })
  const filters = page.getByRole('dialog', { name: 'Advanced Filters' })
  if (w < 640) {
    // Phones keep search in the account menu (#1566); Search keeps its own Filters button.
    ok(!(await sliders.isVisible()), 'phones hide the header filters icon')
    await page.getByRole('button', { name: /^Filters/ }).click()
    await filters.waitFor()
    ok(true, 'Search opens its filters from the in-page button on phones')
  } else {
    await sliders.click()
    await filters.waitFor()
    const scopedFiltersUrl = new URL(page.url())
    ok(
      ['q', 'state', 'city'].every((key) => scopedFiltersUrl.searchParams.get(key) === searchUrl.searchParams.get(key)),
      'opening filters on Search preserves the query and scope',
    )
    await filters.getByRole('button', { name: 'Close search filters' }).click()
    await sliders.click()
    await filters.waitFor()
    await filters.getByRole('button', { name: 'Close search filters' }).click()
    await page.goto(storyUrl, { waitUntil: 'domcontentloaded' })
    await sliders.click()
    await filters.waitFor()
    const filterUrl = new URL(page.url())
    ok(filterUrl.pathname === '/search' && filterUrl.searchParams.get('state') === 'AL' && filterUrl.searchParams.get('city') === 'Tuscaloosa', 'the header sliders open Search filters and carry the place')
  }
  await filters.getByRole('button', { name: 'Close search filters' }).click()
  await page.goto(storyUrl, { waitUntil: 'domcontentloaded' })
  ok(await header.evaluate((element) => getComputedStyle(element).borderBottomWidth === '1px'), 'the header keeps its thin divider')
  const close = page.locator('[data-testid="story-close"]')
  await close.waitFor({ timeout: 20000 }).catch(() => {})
  if (await close.count()) {
    ok((await close.getAttribute('title')) === 'Close · back to home', 'the story close says "Close · back to home"')
    ok((await close.innerText()).includes('Close'), 'and shows a "Close" caption')
  }
  if (shots) await page.screenshot({ path: `${shots}/home-${w}-story.png`, clip: { x: 0, y: 0, width: w, height: 160 } })
  await mark.click()
  await page.waitForURL((u) => u.pathname === '/', { timeout: 8000 }).catch(() => {})
  const u = new URL(page.url())
  ok(u.pathname === '/' && u.searchParams.get('state') === 'AL' && u.searchParams.get('city') === 'Tuscaloosa', `the mark goes to / and keeps the place (${u.pathname}${u.search})`)
  if (w === 360) {
    const trend = header.locator('.sh-trend')
    const scroller = trend.locator('.sh-trend-scroll')
    const selectedTopic = trend.locator('.sh-pill[aria-current=true]')
    const selectedFits = () => selectedTopic.evaluate((pill) => {
      const box = pill.getBoundingClientRect()
      const viewport = pill.closest('.sh-trend-scroll').getBoundingClientRect()
      return box.left >= viewport.left - 1 && box.right <= viewport.right + 1
    })
    ok(await selectedFits(), 'the selected home topic is fully in view on load')
    await scroller.evaluate((el) => { el.scrollLeft = 0 })
    await trend.getByRole('button', { name: 'More topics' }).click({ timeout: 15000 })
    ok(await scroller.evaluate((el) => el.scrollLeft > 0), 'the right arrow scrolls the topic row')
    await trend.getByRole('button', { name: 'Previous topics' }).click()
    ok(await trend.locator('.sh-pill').evaluateAll((items) => new Set(items.map((pill) => pill.offsetTop)).size === 1), 'the topic pills stay on one line')
    const headline = page.locator('#home-story-dc')
    const beforeTopic = await headline.innerText()
    const pill = trend.locator('.sh-pill:not([aria-current])').first()
    const nextTopic = new URL(await pill.getAttribute('href'), page.url()).searchParams.get('topic')
    await pill.click()
    await page.waitForURL((url) => url.pathname === '/' && url.searchParams.get('topic') === nextTopic)
    await page.waitForFunction((previous) => {
      const text = document.querySelector('#home-story-dc')?.textContent?.trim()
      return text && text !== previous.trim()
    }, beforeTopic)
    const topicUrl = new URL(page.url())
    ok(topicUrl.searchParams.get('state') === 'AL' && topicUrl.searchParams.get('city') === 'Tuscaloosa', 'a topic pill changes the home hero and keeps the place')
    ok(await selectedFits(), 'the selected home topic is fully in view after switching')
    ok(await selectedTopic.count() === 1 && await selectedTopic.evaluate((pill) => Number(getComputedStyle(pill).fontWeight) >= 700), 'the selected home topic is bold')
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
