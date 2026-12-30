import {
  createContext,
  lazy,
  Suspense,
  useCallback,
  useContext,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import { XMarkIcon } from '@heroicons/react/24/outline'
import LazyRouteBoundary from './LazyRouteBoundary'

// The PDF code is large: a page that only offers files loads it when a reader opens one.
const DocumentViewer = lazy(() => import('./DocumentViewer'))

/**
 * DocumentViewerContext — the document analogue of MeetingVideoContext.
 *
 * An "Agenda" / "Minutes" button calls openDocument(...) to show the file in ONE
 * dialog on our page (react-pdf inside). The dialog keeps the keyboard inside it,
 * closes on Escape, gives the focus back to the button that opened it, and holds
 * the page behind it still (Radix Dialog). Closing it unmounts the viewer so the
 * PDF.js worker + bytes are released.
 */

export interface DocTarget {
  /** Real external document URL (proxied same-origin by the viewer). */
  url: string
  /** Heading label, e.g. "Agenda" or "Minutes". */
  label: string
  /** Optional caption (e.g. the document date). */
  caption?: string
  /** Optional in-app route back to the meeting this document belongs to. */
  backHref?: string
  /** Label for the back link (defaults to "Back to meeting"). */
  backLabel?: string
}

interface DocumentViewerCtx {
  /** `opener` is the button pressed, which gets the focus back. Without it, whatever has the focus now does. */
  openDocument: (target: DocTarget, opener?: HTMLElement | null) => void
}

const Ctx = createContext<DocumentViewerCtx | null>(null)

/** Hook for triggers (chips). Returns null when no provider is mounted. */
// eslint-disable-next-line react-refresh/only-export-components
export function useDocumentViewer(): DocumentViewerCtx | null {
  return useContext(Ctx)
}

export function DocumentViewerProvider({ children }: { children: ReactNode }) {
  const [target, setTarget] = useState<DocTarget | null>(null)
  const openerRef = useRef<HTMLElement | null>(null)
  const openDocument = useCallback((t: DocTarget, opener?: HTMLElement | null) => {
    openerRef.current = opener ?? (document.activeElement as HTMLElement | null)
    setTarget(t)
  }, [])
  const ctx = useMemo<DocumentViewerCtx>(() => ({ openDocument }), [openDocument])

  return (
    <Ctx.Provider value={ctx}>
      {children}

      <Dialog.Root open={target !== null} onOpenChange={(open) => !open && setTarget(null)}>
        <Dialog.Portal>
          {/* Above the recording's small window (z-50). */}
          <Dialog.Overlay className="fixed inset-0 z-[60] bg-black/50" />
          <Dialog.Content
            aria-describedby={undefined}
            onCloseAutoFocus={(e) => {
              e.preventDefault()
              openerRef.current?.focus()
            }}
            className="fixed inset-1 z-[60] mx-auto flex max-w-4xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl sm:inset-6"
          >
            {target && (
              <>
                <Dialog.Title className="sr-only">
                  {[target.label, target.caption].filter(Boolean).join(', ')}
                </Dialog.Title>
                <Dialog.Close
                  aria-label="Close document"
                  className="absolute right-2 top-2 z-10 inline-flex h-11 w-11 items-center justify-center rounded-full bg-white text-stone-600 shadow ring-1 ring-stone-200 hover:text-stone-900"
                >
                  <XMarkIcon aria-hidden="true" className="h-5 w-5" />
                </Dialog.Close>
                <div className="min-h-0 flex-1 overflow-y-auto">
                  <LazyRouteBoundary name="The document viewer">
                    <Suspense fallback={<p className="px-4 py-12 text-center text-sm text-stone-600" role="status">Loading the file…</p>}>
                      <DocumentViewer
                        key={target.url}
                        url={target.url}
                        label={target.label}
                        caption={target.caption}
                        backHref={target.backHref}
                        backLabel={target.backLabel}
                        onNavigateBack={() => setTarget(null)}
                        fill
                      />
                    </Suspense>
                  </LazyRouteBoundary>
                </div>
              </>
            )}
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </Ctx.Provider>
  )
}
