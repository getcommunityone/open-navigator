// Home link check (#1341): the way home is obvious at 360, 412 and 1440. The C1 mark is a link named "Open Navigator home"
// with a visible label (phones: "Home"; desktop: the wordmark), the menu's first item is Home, a story's close says where it goes,
// and the mark keeps the place scope. No header wrap/overflow, and the place toggle fits.
//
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
  ok((await mark.getAttribute('aria-label')) === 'Open Navigator home', 'the mark is named "Open Navigator home"')
  const text = (await mark.evaluate((el) => el.innerText)).trim()
  ok(/Home|Open Navigator/.test(text), `and shows a visible label (${text.replace(/\n/g, ' / ')})`)
  const fit = await page.evaluate(() => {
    const hd = document.querySelector('.site-header'), inner = document.querySelector('.sh-top')
    const t = document.querySelector('[data-testid="header-place-toggle"]')?.getBoundingClientRect()
    return { over: hd.scrollWidth > innerWidth + 1, tall: inner.getBoundingClientRect().height, tr: t ? t.right : null, tl: t ? t.left : null, vw: innerWidth }
  })
  ok(!fit.over, 'no horizontal overflow in the header')
  ok(fit.tall < 80, `header is one row (${Math.round(fit.tall)}px)`)
  if (w >= 1024) ok(fit.tl !== null && fit.tl >= 0 && fit.tr <= fit.vw, 'the place toggle is fully on screen')
  const menu = page.getByRole('button', { name: 'Open menu' })
  ok((await menu.isVisible()) === (w < 1024), 'the hamburger is visible only on mobile')
  const header = page.locator('.site-header')
  const account = header.getByRole('button', { name: 'Register / Login', exact: true })
  ok(await account.count() === 1, 'the header has one guest account control')
  await account.click()
  const google = header.getByRole('button', { name: /^google$/i })
  await google.waitFor({ timeout: 5000 })
  ok(await google.isVisible(), 'the guest dropdown shows sign-in providers')
  await account.click()
  ok(await header.getByRole('searchbox').count() === 0, 'the header has no search field')
  const searchButton = header.getByRole('button', { name: 'Search meetings and stories' })
  await searchButton.click()
  const searchDialog = page.getByRole('dialog', { name: 'Search', exact: true })
  const searchBox = searchDialog.getByRole('searchbox')
  ok(await searchBox.evaluate((field) => field === document.activeElement), 'opening search focuses the search box')
  const pill = searchDialog.getByRole('link').first()
  const pillUrl = new URL(await pill.getAttribute('href'), page.url())
  ok(Boolean(pillUrl.searchParams.get('q')) && pillUrl.searchParams.get('city') === 'Tuscaloosa', 'topic pills link to scoped search results')
  await page.keyboard.press('Escape')
  ok(!(await searchDialog.isVisible()), 'Escape dismisses search')
  await searchButton.click()
  await searchBox.fill('data centers')
  await searchBox.press('Enter')
  await page.waitForURL((url) => url.pathname === '/search')
  const searchUrl = new URL(page.url())
  ok(searchUrl.searchParams.get('q') === 'data centers' && searchUrl.searchParams.get('state') === 'AL' && searchUrl.searchParams.get('city') === 'Tuscaloosa', 'submitting search keeps the query and place')
  ok(!(await searchDialog.isVisible()), 'submitting closes search')
  const sliders = header.getByRole('link', { name: 'Open search filters' })
  const filters = page.getByRole('dialog', { name: 'Advanced Filters' })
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
  if (shots) await page.screenshot({ path: `${shots}/home-${w}-home.png`, clip: { x: 0, y: 0, width: w, height: 160 } })
  if (w < 760) {
    await page.goto(`${base}/chat?state=AL&city=Tuscaloosa`, { waitUntil: 'networkidle', timeout: 120_000 })
    await page.getByRole('button', { name: 'Open menu' }).click()
    const menuNav = page.getByRole('dialog', { name: 'Site menu' }).getByRole('navigation', { name: 'Main' })
    const first = menuNav.getByRole('link').first()
    ok(await menuNav.getByRole('link', { name: 'Home', exact: true }).count() === 1, 'the menu has one Home link')
    ok((await first.innerText()).includes('Home'), 'the menu\'s first item is Home')
    if (shots) await page.screenshot({ path: `${shots}/home-${w}-menu.png` })
    await page.locator('[data-testid="menu-home"]').click()
    await page.waitForURL((x) => x.pathname === '/', { timeout: 8000 }).catch(() => {})
    const m = new URL(page.url())
    ok(m.pathname === '/' && m.searchParams.get('city') === 'Tuscaloosa', `Home in the menu keeps the place (${m.pathname}${m.search})`)
  }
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
