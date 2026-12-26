import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { Search } from 'lucide-react'

/** What the reader can look for, and the search page's own filter for each. */
export const LOOKING_FOR = [
  { id: 'meetings', label: 'Meetings', params: { types: 'meetings' } },
  { id: 'decisions', label: 'Decisions', params: { types: 'decisions' } },
  // Government officials only ('leaders', contact_official); never 'persons'.
  { id: 'officials', label: 'Officials', params: { types: 'leaders' } },
  { id: 'towns', label: 'Towns', params: { types: 'jurisdictions' } },
  { id: 'topics', label: 'Topics', params: { types: 'topics' } },
  { id: 'nonprofits', label: 'Nonprofits', params: { types: 'organizations', org_type: 'nonprofit' } },
] as const

export type LookingFor = (typeof LOOKING_FOR)[number]['id']

/** The search page's address. `placeQuery` is the header's place ("?state=AL&city=Tuscaloosa"); looking for towns leaves it out. */
export function lookingForHref(kind: LookingFor, term: string, placeQuery: string): string {
  const params = new URLSearchParams(kind === 'towns' ? '' : placeQuery)
  const q = term.trim()
  if (q) params.set('q', q)
  const choice = LOOKING_FOR.find((o) => o.id === kind)!
  for (const [key, value] of Object.entries(choice.params)) params.set(key, value)
  return `/search?${params}`
}

/** The header's search (owner, 2026-12-26): "I'm looking for" a kind of thing, then the words. */
export default function HeaderSearch({ placeQuery }: { placeQuery: string }) {
  const navigate = useNavigate()
  const [kind, setKind] = useState<LookingFor>('meetings')
  const [term, setTerm] = useState('')
  const submit = (event: FormEvent) => {
    event.preventDefault()
    navigate(lookingForHref(kind, term, placeQuery))
  }
  return (
    <form className="sh-search" role="search" aria-label="Site search" onSubmit={submit}>
      <label className="sh-search-kind">
        <span>I'm looking for</span>
        <select value={kind} onChange={(e) => setKind(e.target.value as LookingFor)}>
          {LOOKING_FOR.map((o) => (
            <option key={o.id} value={o.id}>
              {o.label}
            </option>
          ))}
        </select>
      </label>
      <input type="search" value={term} onChange={(e) => setTerm(e.target.value)} aria-label="Search words" placeholder="Search" />
      <button type="submit" aria-label="Run search">
        <Search size={16} aria-hidden="true" />
      </button>
    </form>
  )
}
