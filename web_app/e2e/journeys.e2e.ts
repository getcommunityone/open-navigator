import { test, expect, type Page, type TestInfo } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import fs from 'node:fs'

/**
 * The 16 visitor journeys of the usability brief (#4392), walked in a real browser against a running site and API:
 *
 *   JOURNEY_BASE_URL=http://localhost:5195 npx playwright test journeys
 *
 * Each journey runs at 390 px (a phone) and 1280 px (a laptop). JOURNEY_REPORT=<file> writes one row per journey and
 * width: passed, failed (with the step) or skipped (with the reason). Nothing is sent: no email, no donation, no form to
 * an outside service. Where a journey needs a signed-in reader or would send something, the request is answered here
 * (page.route) and the row says so. Results and the coverage matrix:
 * web_docs/docs/development/conversion-coverage.md.
 *
 * Places: Tuscaloosa, AL (well covered), Roseville, CA (meetings coming up), Banks, AL (little coverage). A journey
 * that finds no record to test says which record was missing; it never invents one.
 */

const BASE = process.env.JOURNEY_BASE_URL ?? 'http://localhost:5173'
const TOWN = '/jurisdiction/tuscaloosa_0177256'
const UPCOMING_TOWN = '/jurisdiction/roseville_0662938'
const SMALL_TOWN = '/jurisdiction/banks_0103940'
const WIDTHS = [390, 1280]

type Row = { journey: string; width: number; status: 'passed' | 'failed' | 'skipped'; note: string; ms: number }
const rows: Row[] = []

function save() {
  const file = process.env.JOURNEY_REPORT
  if (!file) return
  const prior: Row[] = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : []
  const keep = prior.filter((p) => !rows.some((r) => r.journey === p.journey && r.width === p.width))
  fs.writeFileSync(file, JSON.stringify([...keep, ...rows], null, 2))
}

test.use({ baseURL: BASE })

async function settle(page: Page) {
  await page.waitForLoadState('domcontentloaded')
  await page.waitForLoadState('networkidle', { timeout: 20_000 }).catch(() => {})
  await page.waitForTimeout(800)
}

/** Fails the test if the page scrolls sideways, which hides content on a phone. */
async function noSidewaysScroll(page: Page) {
  const [sw, w] = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth])
  expect(sw, `page is ${sw}px wide in a ${w}px window`).toBeLessThanOrEqual(w + 1)
}

/** Every request the page makes to send an email, a text or money is stopped here and recorded. */
async function blockSends(page: Page): Promise<string[]> {
  const sent: string[] = []
  await page.route(/\/api\/(newsletter|email|text|sms|donat|give|contact)/i, async (route) => {
    if (route.request().method() === 'GET') return route.continue()
    sent.push(`${route.request().method()} ${new URL(route.request().url()).pathname} ${route.request().postData() ?? ''}`)
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true, status: 'pending' }) })
  })
  return sent
}

/**
 * Analytics on in this browser only: the site's own tag is switched on, its calls to Google are stopped here, and the
 * events the page queued are read back. Nothing reaches Google Analytics from a test.
 */
async function captureAnalytics(page: Page) {
  await page.route(/google-analytics\.com|googletagmanager\.com|analytics\.google\.com/, (r) => r.abort())
  await page.addInitScript(() => Object.defineProperty(window, '__gaOn', { get: () => true, set: () => {}, configurable: true }))
}

async function eventsFired(page: Page): Promise<string[]> {
  return page
    .evaluate(() =>
      ((window as unknown as { dataLayer?: IArguments[] }).dataLayer ?? [])
        .map((a) => Array.from(a))
        .filter((a) => a[0] === 'event')
        .map((a) => String(a[1])),
    )
    .catch(() => [])
}

function journey(name: string, body: (page: Page, width: number, info: TestInfo) => Promise<void | string>) {
  for (const width of WIDTHS) {
    test(`${name} · ${width}px`, async ({ page }, info) => {
      await page.setViewportSize({ width, height: width < 600 ? 800 : 900 })
      await page.emulateMedia({ reducedMotion: 'reduce' })
      await captureAnalytics(page)
      const t = Date.now()
      try {
        const note = await body(page, width, info)
        const ev = [...new Set(await eventsFired(page))].filter((e) => e !== 'page_view')
        rows.push({ journey: name, width, status: 'passed', note: [note, ev.length ? `events: ${ev.join(', ')}` : ''].filter(Boolean).join(' · '), ms: Date.now() - t })
      } catch (e) {
        const msg = (e as Error).message.split('\n').slice(0, 3).join(' ').slice(0, 400)
        const skipped = info.expectedStatus === 'skipped' || /Test is skipped/.test(msg)
        rows.push({ journey: name, width, status: skipped ? 'skipped' : 'failed', note: msg, ms: Date.now() - t })
        throw e
      } finally {
        save()
      }
    })
  }
}

// 1. A first-time visitor finds their town.
journey('01 first-time visitor finds their town', async (page) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('What is your local government deciding?')
  // #5484: the one box at the top of home takes a ZIP and looks it up as "Find your town" does.
  await page.getByTestId('home-hero-search').getByRole('combobox').fill('35401')
  await page.getByTestId('home-hero-search').getByRole('button', { name: 'Search' }).click()
  await page.waitForURL(/\/jurisdiction\/tuscaloosa_/, { timeout: 60_000 })
  await expect(page.getByRole('heading', { level: 1, name: 'Tuscaloosa' })).toBeVisible({ timeout: 60_000 })
  await noSidewaysScroll(page)
})

// 2. A resident discovers the next city council meeting.
journey('02 resident discovers the next council meeting', async (page) => {
  await page.goto(`${UPCOMING_TOWN}/meetings`)
  await settle(page)
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Roseville')
  // The town's own meetings page should say what is coming up, or say that nothing is on record.
  await expect(page.getByRole('heading', { name: /coming up|next meeting|upcoming/i }).first()).toBeVisible({ timeout: 15_000 })
})

// 3. A resident adds a meeting to their calendar.
journey('03 resident adds a meeting to their calendar', async (page) => {
  await page.goto(`${UPCOMING_TOWN}/meetings`)
  await settle(page)
  const add = page.getByRole('button', { name: /add to (my )?calendar/i }).or(page.getByRole('link', { name: /add to (my )?calendar/i }))
  await expect(add.first()).toBeVisible({ timeout: 15_000 })
  await add.first().click()
  // The button opens the choice: Google Calendar, or a calendar file for Apple or Outlook.
  const download = page.waitForEvent('download', { timeout: 15_000 })
  await page.getByRole('button', { name: /Apple or Outlook/ }).first().click()
  expect((await download).suggestedFilename()).toMatch(/\.ics$/)
  const events = await eventsFired(page)
  expect(events, 'the calendar counts as an action').toContain('take_action')
  expect(events).toContain('add_to_calendar')
})

// 4. A resident finds and contacts their representative.
journey('04 resident finds and contacts their representative', async (page) => {
  const sent = await blockSends(page)
  await page.goto(`${TOWN}/government`)
  await settle(page)
  await expect(page.getByRole('heading', { name: 'Contact your officials' })).toBeVisible()
  const email = page.getByRole('button', { name: /Email/ }).first()
  await email.scrollIntoViewIfNeeded()
  await email.click()
  // Email opens a panel; "Write the email" opens the reader's own mail program. Nothing is sent by us, and the test
  // stops the mail program from opening.
  const write = page.getByRole('link', { name: 'Write the email' }).first()
  await expect(write).toBeVisible({ timeout: 10_000 })
  expect(await write.getAttribute('href')).toMatch(/^mailto:/)
  await write.evaluate((a) => a.addEventListener('click', (e) => e.preventDefault()))
  await write.click()
  const events = await eventsFired(page)
  expect(events, 'the email counts as an action').toContain('take_action')
  expect(events).toContain('email_official')
  expect(sent, 'the site itself sent a message').toEqual([])
  await noSidewaysScroll(page)
})

// 5. A visitor discovers a local data center proposal.
journey('05 visitor discovers a local data center proposal', async (page) => {
  await page.goto('/')
  await page.getByRole('link', { name: /Start the data center story/ }).first().click()
  await page.waitForURL(/\/stories\/data-centers/)
  await settle(page)
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  const proposal = page.getByRole('link', { name: /data center|proposal|hearing|rezoning/i }).nth(1)
  await expect(proposal).toBeVisible({ timeout: 20_000 })
  await noSidewaysScroll(page)
})

// 6. A visitor follows an issue (signed out: the follow button asks them to sign in, and says why).
journey('06 visitor follows an issue', async (page) => {
  await page.goto(TOWN)
  await settle(page)
  await page.getByTestId('make-my-town').or(page.getByTestId('change-town')).first().click()
  await page.getByTestId('change-town').click()
  await page.getByRole('dialog').getByRole('button', { name: /^Save Tuscaloosa/ }).click()
  await expect(page.getByRole('button', { name: /Google|Sign in|Continue with/i }).or(page.getByRole('link', { name: /Google|Sign in|Continue with/i })).first()).toBeVisible({
    timeout: 10_000,
  })
  return 'signed out: the sign-in choice appears; the follow itself needs a real sign-in and is covered by API tests'
})

// 7. A visitor subscribes to Our Town Weekly without an account.
journey('07 visitor subscribes to Our Town Weekly without an account', async (page) => {
  const sent = await blockSends(page)
  const local = !process.env.JOURNEY_EMAIL_LIVE
  // A local server has no email settings, so the box falls back to Follow. Say email is on, for this page only.
  if (local) await page.route(/\/api\/newsletter\/status/, (r) => r.fulfill({ status: 200, contentType: 'application/json', body: '{"available":true}' }))
  await page.goto(TOWN)
  await settle(page)
  await page.getByRole('link', { name: 'Get weekly updates' }).first().click()
  await settle(page)
  const box = page.getByRole('textbox', { name: /email/i }).first()
  await expect(box).toBeVisible({ timeout: 15_000 })
  await box.fill('journey-test@example.invalid')
  await page.getByTestId('newsletter-signup').getByRole('button', { name: /^Get Our Town Weekly/ }).click()
  await expect(page.getByText(/check your (email|inbox)|confirm|almost|sent you|on its way/i).first()).toBeVisible({ timeout: 15_000 })
  // The answer shows where the reader is, not off screen.
  await expect(page.getByText(/check your (email|inbox)|confirm|almost|sent you|on its way/i).first()).toBeInViewport()
  expect(sent.length, 'the sign-up request was made').toBeGreaterThan(0)
  return `request answered here, nothing sent: ${sent[0]?.slice(0, 120)}`
})

// 8. A subscriber manages or unsubscribes from their newsletter (an unknown link must say so plainly).
journey('08 subscriber manages or unsubscribes', async (page) => {
  await page.goto('/unsubscribe?token=not-a-real-token')
  await settle(page)
  await expect(page.getByText(/link|expired|not valid|couldn|unsubscribe/i).first()).toBeVisible({ timeout: 20_000 })
  await noSidewaysScroll(page)
  return 'checked with an invalid link only: a real one needs a real email, and a local server has no signing key'
})

// 9. A visitor discovers where their tax dollars go.
journey('09 visitor discovers where their tax dollars go', async (page) => {
  await page.goto(TOWN)
  await settle(page)
  await page.getByRole('link', { name: 'Where your taxes go' }).first().click()
  await page.waitForURL(/\/money/)
  await settle(page)
  await expect(page.getByRole('heading', { level: 1, name: 'Where your taxes go' })).toBeVisible()
  await expect(page.getByRole('heading', { name: /Government spending/ })).toBeVisible()
  await noSidewaysScroll(page)
})

// 10. A visitor finds a nonprofit and reaches its donation flow.
journey('10 visitor finds a nonprofit and reaches its giving flow', async (page) => {
  // A local server has giving switched off (no donation settings). Say it is on, for this page only; nothing is given.
  if (!process.env.JOURNEY_GIVING_LIVE)
    await page.route(/\/api\/donations\/config/, (r) => r.fulfill({ status: 200, contentType: 'application/json', body: '{"enabled":true,"communityone_slug":"communityone-navigator","webhook_token":null}' }))
  await page.goto('/nonprofits')
  await settle(page)
  await page.getByRole('textbox', { name: 'City and state' }).fill('Tuscaloosa, AL')
  await page.getByRole('button', { name: 'Search' }).click()
  const org = page.locator('main a[href^="/organizations/"]').first()
  await expect(org, 'a nonprofit in Tuscaloosa').toBeVisible({ timeout: 60_000 })
  await org.click()
  await page.waitForURL(/\/organizations\//)
  await settle(page)
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  const give = page.getByRole('link', { name: /Give|Donate/i }).or(page.getByRole('button', { name: /Give|Donate/i }))
  if ((await give.count()) === 0) {
    await expect(page.getByText(/not on the current IRS list|no give link|can’t take gifts|giving/i).first()).toBeVisible()
    return 'this nonprofit has no give link, and the page says why'
  }
  await expect(give.first()).toBeVisible()
  return `giving shown here with giving switched on for the test; nothing pressed (${new URL(page.url()).pathname})`
})

// 11. A visitor finds nearby community assistance.
journey('11 visitor finds nearby community assistance', async (page) => {
  await page.goto('/near-home')
  await settle(page)
  await page.getByRole('textbox', { name: /ZIP/i }).fill('35401')
  await page.getByRole('button', { name: /Look up/ }).click()
  await expect(page.getByRole('heading', { name: 'In your ZIP code' })).toBeVisible({ timeout: 30_000 })
  await expect(page.getByRole('heading', { name: /food|shelter|health/i }).first()).toBeVisible()
  await noSidewaysScroll(page)
})

// 12. A visitor shares a county-level story.
journey('12 visitor shares a county-level story', async (page, width) => {
  await page.context().grantPermissions(['clipboard-read', 'clipboard-write']).catch(() => {})
  await page.goto('/stories/data-centers/alabama?county=01125')
  await settle(page)
  const share = page.getByRole('button', { name: /share|copy link/i }).first()
  await expect(share).toBeVisible({ timeout: 20_000 })
  await share.click()
  await page.waitForTimeout(500)
  const copied = await page.evaluate(() => navigator.clipboard.readText().catch(() => ''))
  expect(page.url()).toContain('county=01125')
  if (copied) expect(copied, 'the shared link keeps the county').toContain('county=01125')
  return copied ? `copied ${copied.replace(BASE, '')}` : `share opened at ${width}px`
})

// 13. A visitor searches for a decision and takes an appropriate action.
journey('13 visitor searches for a decision and acts', async (page) => {
  await page.goto('/search?q=rezoning%20Tuscaloosa')
  await expect(page.getByText(/results for/)).toBeVisible({ timeout: 90_000 })
  await page.getByRole('button', { name: /^Decisions/ }).filter({ visible: true }).first().click()
  // A decision result is a card with the link role (StoryCard), opened by click or Enter.
  const decision = page.locator('main [role="link"]').filter({ hasText: /Rezoning/i }).first()
  await expect(decision, 'a decision in the results').toBeVisible({ timeout: 30_000 })
  await decision.click()
  await page.waitForURL(/\/decisions\//)
  await settle(page)
  await expect(page.getByRole('heading', { name: /Contact your officials|What you can do|Take action/i }).first()).toBeVisible({ timeout: 20_000 })
  await noSidewaysScroll(page)
})

// 14. A returning visitor sees the correct selected community.
journey('14 returning visitor sees their town', async (page) => {
  await page.goto('/')
  // #5484: the one box at the top of home takes a ZIP and looks it up as "Find your town" does.
  await page.getByTestId('home-hero-search').getByRole('combobox').fill('35401')
  await page.getByTestId('home-hero-search').getByRole('button', { name: 'Search' }).click()
  await page.waitForURL(/\/jurisdiction\/tuscaloosa_/, { timeout: 60_000 })
  await settle(page)
  // A new visit in the same browser.
  const again = await page.context().newPage()
  await again.goto('/')
  await settle(again)
  await expect(again.getByRole('button', { name: /Tuscaloosa, AL/ }).first()).toBeVisible({ timeout: 20_000 })
  await again.close()
})

// 15. A visitor encounters a community with limited coverage.
journey('15 visitor sees a town with little coverage', async (page) => {
  await page.goto(SMALL_TOWN)
  await settle(page)
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Banks')
  await page.goto(`${SMALL_TOWN}/meetings`)
  await settle(page)
  await expect(page.getByTestId('no-recorded-meetings')).toBeVisible({ timeout: 20_000 })
  // Still a next step: the weekly email or following the town.
  await expect(page.getByRole('link', { name: /Our Town Weekly/ }).first()).toBeVisible()
  await noSidewaysScroll(page)
})

// 16. A mobile visitor completes the principal conversion journeys: find the town, then the weekly email, follow and give.
journey('16 phone visitor reaches each main action from the town page', async (page, width) => {
  test.skip(width > 600, 'phone only')
  await page.goto(TOWN)
  await settle(page)
  for (const name of ['Get weekly updates', 'Set up alerts']) {
    const l = page.getByRole('link', { name }).first()
    await expect(l).toBeVisible()
    const box = await l.boundingBox()
    expect(box!.height, `${name} is big enough to tap`).toBeGreaterThanOrEqual(24)
  }
  await expect(page.getByTestId('make-my-town').or(page.getByTestId('change-town'))).toBeVisible()
  await page.goto(`${TOWN}/money`)
  await settle(page)
  await expect(page.getByRole('link', { name: /Give \$1 a year/ })).toBeVisible()
})

// Width: no page of a journey scrolls sideways at the brief's six widths.
const PAGES = ['/', TOWN, `${TOWN}/government`, `${TOWN}/money`, '/near-home', '/stories/data-centers', '/search?q=budget']
for (const path of PAGES) {
  test(`width · ${path}`, async ({ page }) => {
    const bad: string[] = []
    for (const w of [320, 375, 390, 768, 1024, 1440]) {
      await page.setViewportSize({ width: w, height: 900 })
      await page.goto(path)
      await settle(page)
      const sw = await page.evaluate(() => document.documentElement.scrollWidth)
      if (sw > w + 1) bad.push(`${w}px wide page is ${sw}px`)
    }
    rows.push({ journey: `width ${path}`, width: 0, status: bad.length ? 'failed' : 'passed', note: bad.join('; '), ms: 0 })
    save()
    expect(bad).toEqual([])
  })
}

// Accessibility: axe (WCAG 2.2 AA) on each journey's landing page at phone width.
for (const path of PAGES) {
  test(`axe 390px · ${path}`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 800 })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto(path)
    await settle(page)
    const res = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze()
    const serious = res.violations.filter((v) => v.impact === 'serious' || v.impact === 'critical')
    const note = serious.map((v) => `${v.impact} ${v.id} ×${v.nodes.length}: ${v.nodes[0]?.target.join(' ')}`).join('; ')
    rows.push({ journey: `axe ${path}`, width: 390, status: serious.length ? 'failed' : 'passed', note, ms: 0 })
    save()
    expect(serious.map((v) => v.id)).toEqual([])
  })
}

