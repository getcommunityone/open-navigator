/**
 * What the account button in the header opens (#6100). Owner, 2027-01-02: Google sign-in is the first thing in it, the menu never
 * scrolls, and it doesn't repeat what the header and the phone's bar already show (Home, Reels, My Town, Maps, Search).
 * `AccountMenu.test.tsx` holds all three: don't change them without the owner's yes.
 */
import type { ReactNode } from 'react'
import { DATABRICKS_APP_URL, DATABRICKS_WORKSPACE_URL } from '../utils/adminPaths'
import { DOCS_INTRO } from '../utils/docsLinks'
import { SUBSCRIPTIONS_PATH } from '../utils/headerPlace'
import { SAVED_PATH } from '../lib/savedDecisions'
import { ALERTS_PATH } from '../lib/siteAlerts'

/** Google leads; the order of the rest is the order they are drawn in. */
export const SIGN_IN_ORDER = ['google', 'facebook', 'github', 'huggingface'] as const
export type SignInWith = (typeof SIGN_IN_ORDER)[number]
const NAMES: Record<SignInWith, string> = { google: 'Google', facebook: 'Facebook', github: 'GitHub', huggingface: 'Hugging Face' }

export const ACCOUNT_MENU_CSS = `
.site-header .sh-dd-menu { position: absolute; right: 0; top: 100%; z-index: 60; box-sizing: border-box; width: 300px; max-width: calc(100vw - 16px); margin-top: 8px; padding: 8px; border: 1px solid #e7e5e4; border-radius: 12px; background: #fff; box-shadow: 0 16px 32px rgba(28,25,23,0.12); }
/* Everything fits on a laptop and a phone (#6100). This is only for a page zoomed in, where the last items would be out of reach (#5512). */
.site-header .sh-dd-menu { max-height: calc(100dvh - 68px - var(--phone-nav-height, 0px)); overflow-y: auto; overscroll-behavior: contain; }
.site-header .sh-dd-item { display: flex; align-items: center; box-sizing: border-box; width: 100%; min-height: 36px; padding: 4px 10px; border: 0; border-radius: 8px; background: none; color: #44403c; font: inherit; font-size: 15px; line-height: 1.25; text-align: left; text-decoration: none; cursor: pointer; }
.site-header .sh-dd-item:hover { background: #f5f5f4; }
.site-header .sh-dd-two { display: grid; grid-template-columns: 1fr 1fr; }
.site-header .sh-dd-sep { display: block; height: 1px; margin: 6px; background: #e7e5e4; }
.site-header .sh-dd-google { display: flex; align-items: center; justify-content: center; gap: 10px; box-sizing: border-box; width: 100%; min-height: 46px; border: 1.5px solid #0f766e; border-radius: 10px; background: #fff; color: #1c1917; font: inherit; font-size: 16px; font-weight: 700; cursor: pointer; }
.site-header .sh-dd-google:hover { background: #f0fdfa; }
.site-header .sh-dd-others { display: flex; gap: 6px; margin-top: 6px; }
.site-header .sh-dd-other { flex: 1 1 auto; min-height: 36px; padding: 0 8px; border: 1px solid #d6d3d1; border-radius: 8px; background: #fff; color: #44403c; font: inherit; font-size: 14px; font-weight: 600; white-space: nowrap; cursor: pointer; }
.site-header .sh-dd-other:hover { background: #f5f5f4; }
@media (pointer: coarse) { .site-header .sh-dd-item, .site-header .sh-dd-other { min-height: 44px; } }
`

const GoogleMark = () => (
  <svg width="20" height="20" viewBox="0 0 48 48" aria-hidden="true" focusable="false">
    <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
    <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
    <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
    <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
  </svg>
)

export interface AccountMenuProps {
  /** Null for a reader who is not signed in. */
  user: { is_admin?: boolean } | null
  /** The ways to sign in that are set up on this site (#4086). */
  providers: readonly SignInWith[]
  onSignIn: (provider: SignInWith) => void
  onSignOut: () => void
  /** Closes the menu and opens an address. */
  go: (to: string) => void
  /** Closes the menu. */
  done: () => void
  /** The reader's own town, or null when none is chosen. */
  town: string | null
  onTown: () => void
  savedCount: number
  newslettersHref: string
  talkHref: string
  /** Only on a story (#1017). */
  sound?: { on: boolean; onToggle: () => void }
}

export default function AccountMenu({ user, providers, onSignIn, onSignOut, go, done, town, onTown, savedCount, newslettersHref, talkHref, sound }: AccountMenuProps) {
  const item = (label: ReactNode, to: string) => <button type="button" className="sh-dd-item" onClick={() => go(to)}>{label}</button>
  const out = (label: string, href: string) => <a href={href} target="_blank" rel="noopener noreferrer" className="sh-dd-item" onClick={done}>{label} ↗</a>
  const sep = <div className="sh-dd-sep" aria-hidden="true" />
  const others = providers.filter((p) => p !== 'google')
  return (
    <div className="sh-dd-menu" data-testid="account-menu">
      {user ? (
        <div className="sh-dd-two">
          {item('My Profile', '/profile')}
          {item('Settings', '/settings?section=account&tab=profile')}
        </div>
      ) : providers.length > 0 && (
        <div role="group" aria-label="Sign in or register">
          {providers.includes('google') && (
            <button type="button" className="sh-dd-google" onClick={() => onSignIn('google')}>
              <GoogleMark />
              Continue with Google
            </button>
          )}
          {others.length > 0 && (
            <div className="sh-dd-others">
              {others.map((p) => (
                <button key={p} type="button" className="sh-dd-other" aria-label={`Continue with ${NAMES[p]}`} onClick={() => onSignIn(p)}>{NAMES[p]}</button>
              ))}
            </div>
          )}
        </div>
      )}
      {(user || providers.length > 0) && sep}
      {/* Owner, 2026-12-29 (#5628): the town is changed here, not from a button in the header. */}
      <button type="button" className="sh-dd-item" onClick={onTown}>{town ? `Change town (${town})` : 'Choose your town'}</button>
      <div className="sh-dd-two">
        {item('Your alerts', ALERTS_PATH)}
        {item(`Saved${savedCount > 0 ? ` (${savedCount})` : ''}`, SAVED_PATH)}
      </div>
      {item('Newsletter and alerts', SUBSCRIPTIONS_PATH)}
      {item('Past newsletters', newslettersHref)}
      {sep}
      {item('What people are talking about', talkHref)}
      <div className="sh-dd-two">
        {item('Our mission', '/about')}
        {item('Chat & Contact', '/chat')}
      </div>
      {user && out('Documentation', DOCS_INTRO)}
      {user?.is_admin && (
        <div className="sh-dd-two" role="group" aria-label="Databricks">
          {out('Databricks', DATABRICKS_WORKSPACE_URL)}
          {out('Databricks app', DATABRICKS_APP_URL)}
        </div>
      )}
      {sound && (
        <button type="button" role="switch" aria-checked={sound.on} className="sh-dd-item" onClick={sound.onToggle}>
          Story sound: {sound.on ? 'On' : 'Off'}
        </button>
      )}
      {user && (
        <>
          {sep}
          <button type="button" className="sh-dd-item" style={{ color: '#b91c1c', fontWeight: 600 }} onClick={onSignOut}>Sign out</button>
        </>
      )}
    </div>
  )
}
