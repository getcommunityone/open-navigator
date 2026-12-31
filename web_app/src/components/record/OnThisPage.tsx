// The parts of a long meeting page, one tap away (#5569): links to anchors on the page. Nothing opens or hides.
import { Link, useLocation } from 'react-router-dom'

export interface PagePart {
  id: string
  label: string
}

/** Brings a part to the top of the screen, and the keyboard with it, so Tab goes on from there. */
export function goTo(id: string) {
  const part = document.getElementById(id)
  if (!part) return
  part.scrollIntoView({ block: 'start' })
  part.tabIndex = -1
  part.focus({ preventScroll: true })
}

export default function OnThisPage({ parts }: { parts: readonly PagePart[] }) {
  const { search } = useLocation()
  if (parts.length < 2) return null
  return (
    <nav aria-label="On this page" className="mb-6 border-b border-stone-300" data-testid="on-this-page">
      <ul className="m-0 flex list-none flex-wrap gap-x-6 p-0">
        {parts.map((p) => (
          <li key={p.id}>
            {/* `replace`: a jump on the page is no step in the reader's history, so Back still leaves the page. */}
            <Link
              to={{ search, hash: p.id }}
              replace
              onClick={() => goTo(p.id)}
              className="inline-flex min-h-[44px] items-center text-base font-semibold text-teal-800 hover:text-teal-950 hover:underline"
            >
              {p.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
