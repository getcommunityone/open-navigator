import { useCallback, useEffect } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { closeDestination, previousEntry } from '../lib/pageClose'

/**
 * The one exit of every full-screen sub-page (#1405), the same look as the story's Close (#1342): a 44px x with a small
 * "Close" caption at the top right of the content header, below the site header so it never touches the place toggle.
 * Goes back when the previous entry is ours, else home with the scope kept (see `lib/pageClose.ts`). Escape closes too,
 * unless a dialog or a field has focus.
 */
export function usePageClose(): { close: () => void; label: string } {
  const navigate = useNavigate()
  const { pathname, search } = useLocation()
  const label = closeDestination({ pathname, search }, previousEntry()).label
  const close = useCallback(() => {
    const d = closeDestination({ pathname, search }, previousEntry())
    if (d.kind === 'back') navigate(-1)
    else navigate(d.to)
  }, [navigate, pathname, search])
  return { close, label }
}

/** The × with its "Close" caption; shared by the page row and the Settings dialog. */
export function CloseButton({ onClick, label, aria = 'Close page', caption = 'Close' }: { onClick: () => void; label: string; aria?: string; caption?: string }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={aria}
      title={`${caption} · back to ${label}`}
      data-testid="page-close"
      className="inline-flex h-11 w-11 flex-col items-center justify-center rounded-full border-0 bg-transparent p-0 text-stone-900 hover:bg-stone-900/10 focus-visible:outline focus-visible:outline-[3px] focus-visible:outline-offset-2 focus-visible:outline-teal-700"
    >
      <span aria-hidden="true" className={caption === 'Back' ? 'text-[22px] leading-none' : 'text-[28px] leading-none'}>{caption === 'Back' ? '←' : '×'}</span>
      <span aria-hidden="true" className="-mt-0.5 text-[10px] font-bold leading-none tracking-wide">{caption}</span>
    </button>
  )
}

export default function PageClose() {
  const { close, label } = usePageClose()

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || e.defaultPrevented) return
      if (document.querySelector('[role="dialog"][aria-modal="true"], dialog[open], [data-sheet-open]')) return
      const ae = document.activeElement as HTMLElement | null
      if (ae && (ae.tagName === 'INPUT' || ae.tagName === 'SELECT' || ae.tagName === 'TEXTAREA' || ae.isContentEditable)) return
      if (ae?.closest?.('[data-map-keys][data-map-active], [data-keeps-escape]')) return
      close()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [close])

  return (
    // At the lower right, floating, so it takes no row at the top of the page (owner, 2026-12-04: "a terrible waste of
    // whitespace at top of screen, put close in lower section").
    <div className="hidden md:block fixed bottom-[calc(1rem+var(--phone-nav-height,0px))] right-4 z-40 rounded-full bg-white/95 shadow-md ring-1 ring-stone-900/10" data-testid="page-close-row">
      <CloseButton onClick={close} label={label} aria={`Back to ${label}`} caption="Back" />
    </div>
  )
}
