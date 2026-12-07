/**
 * "Add to your phone" (#2305): the browser's install prompt for the site, kept from the moment it fires (often before the
 * reader reaches the button) until the reader asks for it. Browsers without one (Safari) get instructions instead.
 */
interface InstallPromptEvent extends Event {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

let saved: InstallPromptEvent | null = null
const listeners = new Set<() => void>()
const notify = () => listeners.forEach((f) => f())

export function listenForInstallPrompt(): void {
  if (typeof window === 'undefined') return
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault()
    saved = e as InstallPromptEvent
    notify()
  })
  window.addEventListener('appinstalled', () => {
    saved = null
    notify()
  })
}

export const canPromptInstall = () => saved !== null

export function onInstallPromptChange(f: () => void): () => void {
  listeners.add(f)
  return () => listeners.delete(f)
}

/** Show the browser's prompt; true when the reader accepted. The `appinstalled` event reports the conversion. */
export async function promptInstall(): Promise<boolean> {
  const e = saved
  if (!e) return false
  saved = null
  notify()
  await e.prompt()
  return (await e.userChoice).outcome === 'accepted'
}

/** Already running as the installed app. */
export function isInstalled(): boolean {
  if (typeof window === 'undefined') return false
  if (window.matchMedia?.('(display-mode: standalone)').matches) return true
  // A server render or a test can have a window and no navigator.
  return typeof navigator !== 'undefined' && (navigator as unknown as { standalone?: boolean } | undefined)?.standalone === true
}

/** An iPhone or iPad, where "Add to Home Screen" is in the Share menu. */
export function isIOS(ua = typeof navigator === 'undefined' ? '' : navigator.userAgent): boolean {
  return /iPhone|iPad|iPod/.test(ua)
}
