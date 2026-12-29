import { readFileSync } from 'node:fs'
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  accountTownBody,
  afterPick,
  forgetTownAsked,
  hasAccountTown,
  isPlace,
  keepsWithAccount,
  markTownAsked,
  placeFromAccount,
  saveAccountTown,
  TOWN_ASKED_KEY,
  townAsked,
  townLabel,
  townStep,
} from './accountTown'

const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8')

const tuscaloosa = { state: 'AL', county: 'Tuscaloosa County', city: 'Tuscaloosa' }
const noTown = { state: null, county: null, city: null }

describe('which step a person gets after a sign-in (#5514)', () => {
  it('asks nothing of a signed-out visitor, with or without a town', () => {
    expect(townStep({ signedIn: false, user: null, saved: null, asked: false })).toBe('none')
    expect(townStep({ signedIn: false, user: null, saved: tuscaloosa, asked: false })).toBe('none')
  })

  it('asks nothing of an account that already has a town, and does not replace it', () => {
    const user = { state: 'Alabama', county: 'Lee County', city: 'Auburn' }
    expect(townStep({ signedIn: true, user, saved: null, asked: false })).toBe('none')
    expect(townStep({ signedIn: true, user, saved: tuscaloosa, asked: false })).toBe('none')
  })

  it('asks once whether to keep a town picked before the sign-in', () => {
    expect(townStep({ signedIn: true, user: noTown, saved: tuscaloosa, asked: false })).toBe('keep')
    expect(townStep({ signedIn: true, user: noTown, saved: tuscaloosa, asked: true })).toBe('none')
  })

  it('asks once when neither the account nor the browser has a town', () => {
    expect(townStep({ signedIn: true, user: noTown, saved: null, asked: false })).toBe('ask')
    expect(townStep({ signedIn: true, user: noTown, saved: null, asked: true })).toBe('none')
  })

  it('waits for the account before deciding', () => {
    expect(townStep({ signedIn: true, user: null, saved: null, asked: false })).toBe('none')
  })

  it('does not count a half-filled place as a town', () => {
    expect(townStep({ signedIn: true, user: noTown, saved: { state: 'AL', county: '', city: '' }, asked: false })).toBe('ask')
  })
})

describe('the account’s town (#5514)', () => {
  it('counts a county or a state picked on its own as a place', () => {
    expect(isPlace(tuscaloosa)).toBe(true)
    expect(isPlace({ state: 'AL', county: 'Lee County', city: '', granularity: 'county' })).toBe(true)
    expect(isPlace({ state: 'AL', county: '', city: '', granularity: 'state' })).toBe(true)
    expect(isPlace({ state: 'AL', county: '', city: '' })).toBe(false)
    expect(isPlace({ state: '', county: 'Lee County', city: 'Auburn' })).toBe(false)
    expect(isPlace(null)).toBe(false)
  })

  it('names the town it asks to keep', () => {
    expect(townLabel(tuscaloosa)).toBe('Tuscaloosa, AL')
    expect(townLabel({ state: 'AL', county: 'Lee County', city: '', granularity: 'county' })).toBe('Lee County, AL')
    expect(townLabel({ state: 'AL', county: '', city: '', granularity: 'state' })).toBe('AL')
    expect(townLabel({ state: 'AL', county: '', city: '' })).toBeNull()
    expect(townLabel(null)).toBeNull()
  })

  it('knows an account with no town', () => {
    expect(hasAccountTown(noTown)).toBe(false)
    expect(hasAccountTown({ state: '  ' })).toBe(false)
    expect(hasAccountTown(null)).toBe(false)
    expect(hasAccountTown({ state: 'AL', city: 'Auburn' })).toBe(true)
  })

  it('opens on the account’s town, with the state as its two letters', () => {
    expect(placeFromAccount({ state: 'Alabama', county: 'Lee County', city: 'Auburn', school_board: 'Auburn City Schools' })).toEqual({
      state: 'AL',
      county: 'Lee County',
      city: 'Auburn',
      school_board: 'Auburn City Schools',
    })
    expect(placeFromAccount(noTown)).toBeNull()
  })

  it('opens on a county or a state saved without a city', () => {
    expect(placeFromAccount({ state: 'AL', county: 'Lee County', city: '' })).toEqual({ state: 'AL', county: 'Lee County', city: '', granularity: 'county' })
    expect(placeFromAccount({ state: 'AL', county: null, city: null })).toEqual({ state: 'AL', county: '', city: '', granularity: 'state' })
  })

  it('comes back as the place that was saved', () => {
    for (const place of [tuscaloosa, { state: 'AL', county: 'Lee County', city: '', granularity: 'county' as const }, { state: 'AL', county: '', city: '', granularity: 'state' as const }]) {
      expect(isPlace(placeFromAccount(accountTownBody(place)))).toBe(true)
      expect(hasAccountTown(accountTownBody(place))).toBe(true)
    }
  })

  it('sends the town and nothing else about where a person is', () => {
    const body = accountTownBody({
      ...tuscaloosa,
      address: '1 Example Street',
      latitude: 33.2,
      longitude: -87.5,
      jurisdiction_id: 'c-AL-0177256',
    })
    expect(body).toEqual({ state: 'AL', county: 'Tuscaloosa County', city: 'Tuscaloosa', school_board: '', profile_completed: true })
    expect(JSON.stringify(body)).not.toMatch(/Example Street|33\.2|-87\.5|c-AL-0177256/)
  })
})

describe('saving the town to the account (#5514)', () => {
  it('sends one PATCH with the sign-in token', async () => {
    const calls: { url: string; init: RequestInit }[] = []
    const send = async (url: string, init: RequestInit) => {
      calls.push({ url, init })
      return { ok: true } as Response
    }
    expect(await saveAccountTown(tuscaloosa, send, 'token-1')).toBe(true)
    expect(calls).toHaveLength(1)
    expect(calls[0].url).toBe('/api/auth/profile')
    expect(calls[0].init.method).toBe('PATCH')
    expect(calls[0].init.headers).toEqual({ 'Content-Type': 'application/json', Authorization: 'Bearer token-1' })
    expect(JSON.parse(String(calls[0].init.body))).toEqual(accountTownBody(tuscaloosa))
  })

  it('sends nothing when signed out', async () => {
    let called = 0
    const send = async () => {
      called += 1
      return { ok: true } as Response
    }
    expect(await saveAccountTown(tuscaloosa, send, null)).toBe(false)
    expect(called).toBe(0)
  })

  it('answers false, without throwing, when the save is refused or the network is down', async () => {
    expect(await saveAccountTown(tuscaloosa, async () => ({ ok: false }) as Response, 't')).toBe(false)
    expect(await saveAccountTown(tuscaloosa, async () => Promise.reject(new Error('offline')), 't')).toBe(false)
  })
})

describe('which picks become the account’s town (#5514)', () => {
  it('keeps a town looked up in the picker', () => {
    expect(keepsWithAccount('lookup', false)).toBe(true)
    expect(keepsWithAccount('lookup', true)).toBe(true)
  })

  it('leaves the account alone when a saved place is opened from the plain picker', () => {
    expect(keepsWithAccount('saved', false)).toBe(false)
  })

  it('keeps any pick that answers the welcome, a saved place included', () => {
    expect(keepsWithAccount('saved', true)).toBe(true)
  })
})

describe('after a pick or Keep (#5514)', () => {
  /** A browser store that holds what it is given. */
  const store = () => {
    const kept = new Map<string, string>()
    vi.stubGlobal('localStorage', {
      getItem: (k: string) => kept.get(k) ?? null,
      setItem: (k: string, v: string) => void kept.set(k, v),
      removeItem: (k: string) => void kept.delete(k),
    })
    return kept
  }
  afterEach(() => vi.unstubAllGlobals())

  it('closes when the account kept the town', async () => {
    store()
    markTownAsked()
    expect(await afterPick(Promise.resolve(true))).toBe('close')
    expect(townAsked()).toBe(true)
  })

  it('closes when nothing was asked of the account (signed out, or a browser-only pick)', async () => {
    store()
    expect(await afterPick(undefined)).toBe('close')
  })

  it('stays open when the account didn’t keep it, and the next visit asks again', async () => {
    store()
    markTownAsked()
    expect(townAsked()).toBe(true)
    expect(await afterPick(Promise.resolve(false))).toBe('trouble')
    expect(townAsked()).toBe(false)
  })

  it('a refused save is that trouble: nothing is closed over a failed request', async () => {
    store()
    markTownAsked()
    const refused = saveAccountTown(tuscaloosa, async () => ({ ok: false }) as Response, 't')
    expect(await afterPick(refused)).toBe('trouble')
    const offline = saveAccountTown(tuscaloosa, async () => Promise.reject(new Error('offline')), 't')
    expect(await afterPick(offline)).toBe('trouble')
  })

  it('forgets only its own key', () => {
    const kept = store()
    kept.set('user_location', '{}')
    markTownAsked()
    forgetTownAsked()
    expect(kept.has(TOWN_ASKED_KEY)).toBe(false)
    expect(kept.get('user_location')).toBe('{}')
  })

  it('a browser that refuses storage is never asked on every page, and forgetting doesn’t throw', () => {
    vi.stubGlobal('localStorage', {
      getItem: () => {
        throw new Error('refused')
      },
      setItem: () => {
        throw new Error('refused')
      },
      removeItem: () => {
        throw new Error('refused')
      },
    })
    expect(townAsked()).toBe(true)
    expect(() => forgetTownAsked()).not.toThrow()
    expect(() => markTownAsked()).not.toThrow()
  })
})

describe('where the rule is wired (#5514)', () => {
  const context = read('./LocationContext.tsx')
  const pick = read('../hooks/usePlacePick.ts')
  const game = read('../components/MoneyGameModal.tsx')
  const header = read('../components/SiteHeader.tsx')
  const dialog = read('../components/LocationPickerDialog.tsx')
  const zipBox = read('../components/AddressLookup.tsx')

  it('saves to the account only when the caller asks, and only for a signed-in person', () => {
    const setLocation = context.slice(context.indexOf('const setLocation = '), context.indexOf('const clearLocation = '))
    expect(setLocation).toContain('if (!(opts?.withAccount && isAuthenticated)) return true')
    expect(context.match(/saveAccountTown\(/g)).toHaveLength(1)
    // The browser has the place before anything is asked of the account.
    expect(setLocation.indexOf("localStorage.setItem('user_location'")).toBeLessThan(setLocation.indexOf('saveAccountTown('))
  })

  it('saves with this tab’s own token, and answers whether the account kept it', () => {
    const setLocation = context.slice(context.indexOf('const setLocation = '), context.indexOf('const clearLocation = '))
    expect(setLocation).toContain('await saveAccountTown(newLocation, tracedFetch, token)')
    expect(setLocation).not.toContain("localStorage.getItem('auth_token')")
    expect(setLocation).toContain('return saved')
  })

  it('sends nothing to the account by itself at sign-in', () => {
    expect(context).not.toContain('townStep(')
  })

  it('opens on the account’s town through one rule', () => {
    expect(context).toContain('placeFromAccount(user)')
    expect(context).toContain('const hasLocation = isPlace(location)')
  })

  it('a pick keeps the town with the account only when its caller asks: not the Home box, not the money game', () => {
    expect(pick).toContain('const kept = setLocation(loc, opts)')
    expect(pick).not.toContain('withAccount: true')
    expect(read('../components/home/FindMyTown.tsx')).toContain('pickPlace(loc)\n')
    expect(game).toContain('setLocation(loc)')
    expect(game).not.toContain('withAccount')
  })

  it('the header’s picker is the one caller that asks, through one rule', () => {
    expect(header).toContain('onPicked={(loc, how) => pickPlace(loc, { withAccount: keepsWithAccount(how, welcomePicker) })}')
    expect(dialog).toContain("onPick={(loc) => void settle(onPicked(loc, 'saved'))}")
    expect(dialog).toContain("onLocationFound={(loc) => void settle(onPicked(loc, 'lookup'))}")
  })

  it('the picker waits for the account before it closes, and says so when the save fails', () => {
    const settle = dialog.slice(dialog.indexOf('const settle = async'), dialog.indexOf('// Escape closes'))
    expect(settle).toContain('const next = await afterPick(work)')
    expect(settle).toContain("if (next === 'close') onClose()")
    expect(settle).toContain('else setTrouble(true)')
    expect(dialog).toContain("'We could not keep your town with your account. It is set on this browser. Please try again.'")
    expect(dialog).toMatch(/\{trouble && \(\s*<p role="alert" data-testid="town-step-trouble"/)
    expect(dialog).toContain('onClick={() => void settle(onKeep())}')
    expect(dialog).toContain('disabled={keeping}')
  })

  it('starts the keyboard on Keep or the ZIP box in the welcome, never on Close', () => {
    expect(dialog).toContain(`welcome ? '[data-testid="town-step-keep"], input' : `)
  })

  it('opens the picker by itself on the ask and keep steps, and marks it asked first', () => {
    const effect = header.slice(header.indexOf('const [welcomePicker, setWelcomePicker]'), header.indexOf('}, [authLoading, isAuthenticated, user, savedLocation])'))
    expect(effect).toContain("asked: townAsked() }) === 'none') return")
    expect(effect.indexOf('markTownAsked()')).toBeGreaterThan(-1)
    expect(effect.indexOf('markTownAsked()')).toBeLessThan(effect.indexOf('setPickerOpen(true)'))
    expect(header).toContain('welcome={welcomePicker}')
  })

  it('names the browser’s own town in the welcome, not the page’s place', () => {
    expect(header).toContain('current={welcomePicker ? townLabel(savedLocation) : placeLabel}')
  })

  it('saves the browser’s town only when Keep is pressed', () => {
    expect(header).toContain('const keepTown = () => (savedLocation ? saveTown(savedLocation, { withAccount: true }) : Promise.resolve(true))')
    expect(header.match(/withAccount: true/g)).toHaveLength(1)
    expect(header).toContain('onKeep={keepTown}')
  })

  it('closing the picker ends the welcome, so the header’s own button opens the plain picker', () => {
    const close = header.slice(header.indexOf('const closePicker = useCallback('), header.indexOf('useEffect(', header.indexOf('const closePicker = useCallback(')))
    expect(close).toContain('setWelcomePicker(false)')
  })

  it('says why it asks, that no email is turned on, and offers Not now', () => {
    expect(dialog).toContain("'You are signed in. Pick your town and your account opens on it, on any phone or computer. This turns on no email.'")
    expect(dialog).toContain('`You are signed in. Keep ${town} and your account opens on it, on any phone or computer. This turns on no email.`')
    expect(dialog).toContain("welcome ? (current ? `Keep ${current}?` : 'Pick your town')")
    expect(dialog).toMatch(/\{welcome && current && onKeep && \([\s\S]*data-testid="town-step-keep"[\s\S]*Keep \{current\}/)
    expect(dialog).toMatch(/\{welcome && \([\s\S]*data-testid="town-step-not-now"[\s\S]*Not now/)
  })

  it('leaves the weekly link and the Save button out of the welcome: one question', () => {
    expect(dialog).toContain('{!welcome && current && thisWeekHref && (')
    expect(dialog).toContain('{!welcome && currentPlace?.city && (')
  })

  it('tells a signed-in person the town is kept, and everyone else that nothing is stored', () => {
    expect(dialog).toContain("export const KEPT_NOTE = 'Your town is kept with your account. Your ZIP is not.'")
    expect(dialog).toContain('storedNote={isAuthenticated ? KEPT_NOTE : undefined}')
    expect(zipBox).toContain("{storedNote ?? 'Nothing stored.'}")
  })

  it('never grows taller than the screen: it scrolls inside itself on a short phone', () => {
    expect(dialog).toContain('max-h-[calc(100dvh-2rem)] overflow-y-auto overscroll-contain')
  })

  it('remembers that it asked under one key', () => {
    expect(TOWN_ASKED_KEY).toBe('town_asked_after_sign_in')
  })
})
