// Small shared parts of the openai concepts: match evidence, the address search, the scope chip, topic pills.
import { useId, useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { geocode, type FoundPlace } from './data'
import { TOPIC_PILLS, type PillDef } from './figures'
import { broader, scopeName, type Scope } from './scope'

/** A passage with the API's `<mark>` matches as React elements: every segment is escaped text, never raw HTML. */
export function Marked({ text }: { text: string }) {
  return (
    <>
      {text.split(/<\/?mark>/).map((seg, i) =>
        i % 2 === 1 ? (
          <mark key={i} className="lo-hit">
            {seg}
          </mark>
        ) : (
          <span key={i}>{seg}</span>
        ),
      )}
    </>
  )
}

interface SearchProps {
  onFound: (p: FoundPlace) => void
  label?: string
  placeholder?: string
  size?: 'lg' | 'md'
  /** Shown under the box; the privacy line always follows. */
  hint?: ReactNode
}

/** Address or city search. The text goes to the geocoder once to find the area; it is not stored. */
export function AddressSearch({ onFound, label = 'Your address or city', placeholder = 'Street address, city, or ZIP code', size = 'md', hint }: SearchProps) {
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const id = useId()
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const text = q.trim()
    if (!text) return
    setBusy(true)
    setMsg(null)
    try {
      const hit = await geocode(text)
      if (!hit) setMsg('We couldn’t find that place in the United States. Try a city and state, like “Tuscaloosa, AL”.')
      else {
        onFound(hit)
        setQ('')
        setMsg(null)
      }
    } catch {
      setMsg('The place search isn’t answering right now. Please try again.')
    } finally {
      setBusy(false)
    }
  }
  return (
    <form onSubmit={submit} role="search" aria-label="Find your area">
      <label htmlFor={id} className={size === 'lg' ? 'mb-2 block text-base font-semibold' : 'mb-1 block text-sm font-semibold'}>
        {label}
      </label>
      <div className="lo-search" style={size === 'lg' ? { padding: '8px 8px 8px 22px' } : undefined}>
        <span aria-hidden="true" className="text-stone-500">
          ⌕
        </span>
        <input id={id} value={q} onChange={(e) => setQ(e.target.value)} placeholder={placeholder} autoComplete="street-address" aria-describedby={`${id}-privacy`} />
        <button type="submit" className="lo-btn lo-btn-primary" disabled={busy}>
          {busy ? 'Finding…' : 'Find my area'}
        </button>
      </div>
      <p id={`${id}-privacy`} className="mt-2 text-sm text-stone-600">
        {hint ? <>{hint} </> : null}We use your address once to find your area. It isn’t stored.
      </p>
      <p role="status" aria-live="polite" className="mt-1 text-sm text-red-800">
        {msg}
      </p>
    </form>
  )
}

/** The scope in effect, and one click to broaden it: city → state → National. */
export function ScopeChip({ scope, onChange, prefix = 'Showing' }: { scope: Scope; onChange: (stateCode: string | null, city: string | null) => void; prefix?: string }) {
  const up = scope.level === 'national' ? null : broader(scope)
  return (
    <div className="lo-scope" role="group" aria-label="Place in view">
      <span className="text-sm text-stone-600">{prefix}</span>
      <span className="lo-scope-current">
        <span aria-hidden="true">◉</span>
        {scope.level === 'national' ? 'National' : scopeName(scope)}
      </span>
      {up && (
        <button type="button" className="lo-scope-up" onClick={() => onChange(up.stateCode, up.city)}>
          {up.level === 'state' ? `All of ${up.stateName}` : 'National'}
        </button>
      )}
      {scope.level === 'city' && (
        <button type="button" className="lo-scope-up" onClick={() => onChange(null, null)}>
          National
        </button>
      )}
    </div>
  )
}

/** One compact row of topics. As buttons (`onPick`) they filter in place; as links (`hrefFor`) they go to the topic. */
export function TopicPills({ active, onPick, hrefFor, label = 'Topics', pills = TOPIC_PILLS }: { active?: string | null; onPick?: (key: string) => void; hrefFor?: (key: string) => string; label?: string; pills?: PillDef[] }) {
  return (
    <div className="lo-pills" role="group" aria-label={label}>
      {pills.map((p) =>
        hrefFor ? (
          <Link key={p.key} to={hrefFor(p.key)} className="lo-pill" aria-current={active === p.key ? 'true' : undefined}>
            {p.label}
          </Link>
        ) : (
          <button key={p.key} type="button" className="lo-pill" aria-pressed={active === p.key} onClick={() => onPick?.(p.key)}>
            {p.label}
          </button>
        ),
      )}
    </div>
  )
}

/** A section heading row: eyebrow, title, and the scope the section was counted for. */
export function SectionHead({ eyebrow, title, id, aside }: { eyebrow?: string; title: string; id?: string; aside?: ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
      <div>
        {eyebrow && <p className="lo-eyebrow m-0">{eyebrow}</p>}
        <h2 id={id} className="lo-display m-0 mt-1 text-2xl font-bold md:text-3xl">
          {title}
        </h2>
      </div>
      {aside}
    </div>
  )
}

export function Skeleton({ h = 16, w = '100%', className = '' }: { h?: number; w?: number | string; className?: string }) {
  return <span aria-hidden="true" className={`lo-skel block ${className}`} style={{ height: h, width: w }} />
}
