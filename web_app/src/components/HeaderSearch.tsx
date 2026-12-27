// The header's search box. It searches the part of the site being read: the whole country from National, the reader's
// place from Your Town.
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { MagnifyingGlassIcon } from '@heroicons/react/24/outline'
import { useSearchSuggestions } from '../hooks/useSearchSuggestions'
import { internalMeetingUrl } from '../lib/meetingHref'
import { expandStateName } from '../utils/formatters'
import { addRecent, clearRecent, readRecent } from '../utils/recentSearches'
import type { PanelOption } from '../utils/searchPanel'
import type { SearchPlace } from '../utils/searchSection'
import SearchPanel from './search/SearchPanel'

export default function HeaderSearch({ place }: { place: Partial<SearchPlace> }) {
  const navigate = useNavigate()
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const [recent, setRecent] = useState(readRecent)
  const { stateCode, city, countyFips } = place
  const { panel, loading } = useSearchSuggestions({ query, open, recent, scope: { stateCode, city, countyFips } })
  const options = panel.flatMap((group) => group.options)
  const expanded = open && options.length > 0
  const where = city || (stateCode ? expandStateName(stateCode) || stateCode : '')

  const close = () => {
    setOpen(false)
    setActive(-1)
  }
  const searchFor = (words: string) => {
    const params = new URLSearchParams({ q: words })
    if (stateCode) params.set('state', stateCode)
    if (countyFips) params.set('county_fips', countyFips)
    else if (city) params.set('city', city)
    setRecent(addRecent({ label: words }))
    setQuery('')
    navigate(`/search?${params}`)
  }
  const pick = (option: PanelOption) => {
    close()
    if (option.url) {
      setRecent(addRecent({ label: option.label, url: option.url, kind: option.kind }))
      setQuery('')
      const url = internalMeetingUrl(option.url) || option.url
      if (/^https?:\/\//i.test(url)) window.open(url, '_blank', 'noopener,noreferrer')
      else navigate(url)
    } else if (option.words) searchFor(option.words)
  }

  return (
    <form
      role="search"
      className="sh-search"
      onSubmit={(e) => {
        e.preventDefault()
        const chosen = options[active]
        if (expanded && chosen) return pick(chosen)
        if (!query.trim()) return
        close()
        searchFor(query.trim())
      }}
    >
      <MagnifyingGlassIcon aria-hidden="true" className="sh-search-icon" />
      <input
        type="text"
        role="combobox"
        aria-label={`Search ${where || 'the whole country'}`}
        aria-expanded={expanded}
        aria-autocomplete="list"
        aria-activedescendant={active >= 0 ? `search-preview-opt-${active}` : undefined}
        autoComplete="off"
        placeholder={where ? `I'm looking for… in ${where}` : "I'm looking for… nationwide"}
        value={query}
        onChange={(e) => {
          setQuery(e.target.value)
          setOpen(true)
          setActive(-1)
        }}
        onFocus={() => setOpen(true)}
        onClick={() => setOpen(true)}
        onBlur={close}
        onKeyDown={(e) => {
          if (e.key === 'Escape') return close()
          if (!expanded || (e.key !== 'ArrowDown' && e.key !== 'ArrowUp')) return
          e.preventDefault()
          const step = e.key === 'ArrowDown' ? 1 : -1
          setActive((prev) => (prev < 0 && step < 0 ? options.length - 1 : (prev + step + options.length) % options.length))
        }}
      />
      {expanded && (
        <SearchPanel
          groups={panel}
          active={active}
          loading={loading}
          onPick={pick}
          onClear={() => {
            clearRecent()
            setRecent([])
          }}
        />
      )}
    </form>
  )
}
