// Share gives this page's own address (#5569): the phone's share sheet where there is one, else the address is copied.
import { useState } from 'react'
import { Share2 } from 'lucide-react'

/** The address of our own page for a record, without the reader's `?t=` or `#`. */
// eslint-disable-next-line react-refresh/only-export-components
export function recordAddress(path: string, origin: string): string {
  const url = new URL(path, origin)
  return `${url.origin}${url.pathname}`
}

export default function ShareRecord({ path, title }: { path: string; title: string }) {
  const [said, setSaid] = useState('')
  const share = async () => {
    const url = recordAddress(path, window.location.origin)
    try {
      if (navigator.share) await navigator.share({ title, url })
      else {
        await navigator.clipboard.writeText(url)
        setSaid('Link copied')
      }
    } catch (err) {
      // Closing the share sheet is the reader's choice. A browser that refuses to copy is given the address to copy by hand.
      if ((err as { name?: string } | null)?.name !== 'AbortError') setSaid(url)
    }
  }
  return (
    <>
      <button
        type="button"
        onClick={() => void share()}
        aria-label={`Share: ${title}`}
        data-testid="record-share"
        className="inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-full border border-stone-400 bg-white px-3 text-sm font-semibold text-stone-900 hover:bg-stone-50"
      >
        <Share2 size={16} aria-hidden="true" />
        Share
      </button>
      <span role="status" className="min-w-0 break-all text-sm text-stone-700 empty:hidden">{said}</span>
    </>
  )
}
