import { useCallback, useEffect, useId, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { useSavedLocation, type LocationData } from '../../contexts/LocationContext'
import { STATE_CODES } from '../../lib/usStates'
import { countyNotice, placeToScope } from '../../utils/placeScope'
import { resolveCoordsToLocation, resolveQueryToChoices, resolveZipToChoices } from '../../utils/resolvePlace'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'

interface Props {
  stateCode: string | undefined
  city: string | null
  open: boolean
  onOpenChange: (open: boolean) => void
  onApply: (stateCode: string | null, city: string | null) => void
  /** `blank`: the toggle is an inline, underlined blank in a sentence ("What did [Alabama] say ...") and "National only" reads "the United States". */
  variant?: 'button' | 'blank'
  /** The blank's current text (the place label). */
  display?: string
  /**
   * Optional (#1206): a class added to the control and to the dialog's scrim, for a page outside `.folio` (the home page)
   * that supplies the house tokens itself. Story pages leave it out and keep their look.
   */
  themeClassName?: string
}

interface Suggestion {
  key: string
  text: string
  loc: LocationData
}

const FOCUSABLE = 'button:not([disabled]), input:not([disabled]), select:not([disabled]), [href], [tabindex]:not([tabindex="-1"])'

/** A readable name for a resolved place: "Tuscaloosa, Alabama" or "Jefferson County, Alabama". */
function suggestionText(loc: LocationData): string {
  const state = STATE_CODE_TO_NAME[loc.state] ?? loc.state
  const place = loc.city || (loc.county ? (/county$/i.test(loc.county) ? loc.county : `${loc.county} County`) : '')
  return [place, state].filter(Boolean).join(', ')
}

/**
 * The button's words and what a click does (#4562). A saved town the page isn't showing is one click away under its own
 * name ("Kingsport, TN"), so the reader is never asked again for a town the site knows; on that town the button reads
 * "Change town", and with none saved "Choose your town". Both of those open the picker.
 */
export function placeButton(
  saved: LocationData | null | undefined,
  stateCode: string | undefined,
  city: string | null,
): { label: string; apply: { stateCode: string; city: string | null } | null } {
  const scope = placeToScope(saved)
  if (!scope) return { label: 'Choose your town', apply: null }
  const sameCity = (scope.city ?? '').toLowerCase() === (city ?? '').toLowerCase()
  if (scope.stateCode === stateCode && sameCity) return { label: 'Change town', apply: null }
  const label = scope.city ? `${scope.city}, ${scope.stateCode}` : (STATE_CODE_TO_NAME[scope.stateCode] ?? scope.stateCode)
  return { label, apply: { stateCode: scope.stateCode, city: scope.city } }
}

/**
 * The place button: a dialog with one search box (city, county or ZIP), then one column of choices: "the United States",
 * the state list (one way to pick a whole state, #2820) and "Use my location". It reads the same geocoder helpers as the home page's location search (utils/resolvePlace) but
 * never touches the saved site-wide location; the page's `?state=&city=` stays the authority via `onApply`.
 */
export default function PlaceControl({ stateCode, city, open, onOpenChange, onApply, variant = 'button', display, themeClassName }: Props) {
  const blank = variant === 'blank'
  const saved = useSavedLocation()
  const button = placeButton(saved, stateCode, city)
  // A click on a saved town the page isn't showing applies it; every other click opens the picker.
  const opensDialog = blank || !button.apply
  const toggleRef = useRef<HTMLButtonElement>(null)
  const dialogRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const wasOpen = useRef(false)
  const requestId = useRef(0)
  const uid = useId()
  const titleId = `${uid}-title`
  const listId = `${uid}-list`
  const hintId = `${uid}-hint`

  const [query, setQuery] = useState('')
  const [suggestions, setSuggestions] = useState<Suggestion[]>([])
  const [active, setActive] = useState(-1)
  const [status, setStatus] = useState<'idle' | 'loading' | 'empty' | 'error'>('idle')
  const [notice, setNotice] = useState<string | null>(null)
  const [locating, setLocating] = useState(false)

  const close = useCallback(() => onOpenChange(false), [onOpenChange])

  // Focus goes into the dialog on open and back to the blank on close.
  useEffect(() => {
    if (open) {
      wasOpen.current = true
      setQuery('')
      setSuggestions([])
      setActive(-1)
      setStatus('idle')
      setNotice(null)
      inputRef.current?.focus()
    } else if (wasOpen.current) {
      wasOpen.current = false
      toggleRef.current?.focus()
    }
  }, [open])

  // Look up as the person types; a ZIP and a name go through the same helpers the home page uses.
  useEffect(() => {
    const q = query.trim()
    const isZip = /^\d{5}$/.test(q)
    if (!open || (q.length < 3 && !isZip)) {
      requestId.current += 1
      setSuggestions([])
      setStatus('idle')
      return
    }
    const id = ++requestId.current
    setStatus('loading')
    const t = setTimeout(async () => {
      try {
        const choices = isZip ? await resolveZipToChoices(q) : await resolveQueryToChoices(q)
        if (id !== requestId.current) return
        const seen = new Set<string>()
        const out: Suggestion[] = []
        for (const c of choices) {
          if (!placeToScope(c.loc)) continue
          const text = suggestionText(c.loc)
          if (seen.has(text)) continue
          seen.add(text)
          out.push({ key: text, text, loc: c.loc })
        }
        setSuggestions(out)
        setActive(out.length ? 0 : -1)
        setStatus(out.length ? 'idle' : 'empty')
      } catch {
        if (id !== requestId.current) return
        setSuggestions([])
        setStatus('error')
      }
    }, 300)
    return () => clearTimeout(t)
  }, [query, open])

  const pick = (loc: LocationData) => {
    const scope = placeToScope(loc)
    if (!scope) return
    onApply(scope.stateCode, scope.city)
    const note = countyNotice(scope)
    if (note) {
      // A county has no city grain here: the state is applied, and the dialog says so.
      setNotice(note)
      setSuggestions([])
      setStatus('idle')
      setQuery('')
    } else {
      close()
    }
  }

  const useMyLocation = () => {
    if (!navigator.geolocation) {
      setStatus('error')
      return
    }
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        try {
          const loc = await resolveCoordsToLocation(pos.coords.latitude, pos.coords.longitude)
          if (loc && placeToScope(loc)) pick(loc)
          else setStatus('empty')
        } catch {
          setStatus('error')
        } finally {
          setLocating(false)
        }
      },
      () => {
        setLocating(false)
        setStatus('error')
      },
      { timeout: 10000 },
    )
  }

  const onDialogKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') {
      e.stopPropagation()
      close()
      return
    }
    if (e.key === 'Tab' && dialogRef.current) {
      const items = Array.from(dialogRef.current.querySelectorAll<HTMLElement>(FOCUSABLE))
      if (!items.length) return
      const first = items[0]
      const last = items[items.length - 1]
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault()
        last.focus()
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault()
        first.focus()
      }
    }
  }

  const onInputKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown' && suggestions.length) {
      e.preventDefault()
      setActive((i) => (i + 1) % suggestions.length)
    } else if (e.key === 'ArrowUp' && suggestions.length) {
      e.preventDefault()
      setActive((i) => (i <= 0 ? suggestions.length - 1 : i - 1))
    } else if (e.key === 'Enter') {
      e.preventDefault()
      const s = suggestions[active >= 0 ? active : 0]
      if (s) pick(s.loc)
    }
  }

  const choose = (code: string | null) => {
    onApply(code, null)
    close()
  }

  // The dialog sits inside the page's `.folio` root so it keeps the house tokens, but outside the heading it was opened from.
  const host = typeof document === 'undefined' ? null : (toggleRef.current?.closest('.folio') as HTMLElement | null) ?? document.body

  const dialog = open && host && (
    <div
      className={`stance-dialog-scrim${themeClassName ? ` ${themeClassName}` : ''}`}
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) close()
      }}
    >
      <div
        ref={dialogRef}
        className="stance-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onKeyDown={onDialogKeyDown}
      >
        <div className="stance-dialog-head">
          <h2 id={titleId} className="stance-dialog-title">
            Choose a place
          </h2>
          <button type="button" className="stance-dialog-close" aria-label="Close" onClick={close}>
            <span aria-hidden="true">×</span>
          </button>
        </div>

        <label className="folio-field" htmlFor={`${uid}-q`}>
          City, county or ZIP
        </label>
        <input
          id={`${uid}-q`}
          ref={inputRef}
          className="folio-select stance-dialog-input"
          type="text"
          role="combobox"
          aria-expanded={suggestions.length > 0}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={active >= 0 && suggestions[active] ? `${uid}-opt-${active}` : undefined}
          autoComplete="off"
          maxLength={120}
          value={query}
          placeholder="Tuscaloosa, Jefferson County or 35401"
          onChange={(e) => {
            setQuery(e.target.value)
            setNotice(null)
          }}
          onKeyDown={onInputKeyDown}
        />
        <ul id={listId} className="stance-dialog-list" role="listbox" aria-label="Matching places" hidden={suggestions.length === 0}>
          {suggestions.map((s, i) => (
            <li
              key={s.key}
              id={`${uid}-opt-${i}`}
              role="option"
              aria-selected={i === active}
              className={`stance-dialog-option${i === active ? ' is-active' : ''}`}
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => pick(s.loc)}
              onMouseEnter={() => setActive(i)}
            >
              {s.text}
            </li>
          ))}
        </ul>
        <p className="stance-note" role="status" aria-live="polite">
          {status === 'loading' && 'Looking up places...'}
          {status === 'empty' && 'No place found for that. Try a city, county or ZIP in the United States.'}
          {status === 'error' && "We couldn't look up places right now. You can still pick a state below."}
          {status === 'idle' && notice}
        </p>

        <PlaceChoices
          stateCode={stateCode}
          city={city}
          blank={blank}
          selectId={`${uid}-state`}
          canLocate={typeof navigator !== 'undefined' && 'geolocation' in navigator}
          locating={locating}
          onChoose={choose}
          onUseMyLocation={useMyLocation}
        />
      </div>
    </div>
  )

  // The blank sits inside a heading (story SentenceHeading h1, home hero h1), where only phrasing content is valid, so
  // its wrapper is a span (#1216). Its name is the place it shows, so the heading reads as the sentence; what it does
  // comes from aria-haspopup and a hidden hint (aria-describedby), which is not part of the heading's name.
  const Wrapper = blank ? 'span' : 'div'
  return (
    <Wrapper className={`stance-place${blank ? ' is-blank' : ''}${themeClassName ? ` ${themeClassName}` : ''}`}>
      <button
        type="button"
        ref={toggleRef}
        className={blank ? 'stance-blank' : 'folio-btn'}
        aria-haspopup={opensDialog ? 'dialog' : undefined}
        aria-expanded={opensDialog ? open : undefined}
        aria-describedby={blank ? hintId : undefined}
        onClick={() => {
          if (!opensDialog && button.apply && !open) onApply(button.apply.stateCode, button.apply.city)
          else onOpenChange(!open)
        }}
      >
        {blank ? (
          <>
            {display} <span aria-hidden="true" className="stance-blank-caret">▾</span>
          </>
        ) : (
          <>{button.label}</>
        )}
      </button>
      {blank && (
        <span id={hintId} hidden>
          Choose a place
        </span>
      )}
      {dialog && createPortal(dialog, host)}
    </Wrapper>
  )
}

type ChoicesProps = {
  stateCode: string | undefined
  city: string | null | undefined
  blank: boolean
  selectId: string
  canLocate: boolean
  locating: boolean
  onChoose: (stateCode: string | null) => void
  onUseMyLocation: () => void
}

/**
 * The dialog's choices under the search box (#2820): "the United States", the state list, and "Use my location", in
 * one column. The state list is the only way to pick a whole state; with a city chosen, its state's entry reads
 * "All of [state]", so one pick widens to the state.
 */
export function PlaceChoices({ stateCode, city, blank, selectId, canLocate, locating, onChoose, onUseMyLocation }: ChoicesProps) {
  const stateName = stateCode ? STATE_CODE_TO_NAME[stateCode] ?? stateCode : undefined
  return (
    <div className="stance-dialog-quick">
      <button type="button" className="folio-btn" onClick={() => onChoose(null)}>
        {blank ? 'The United States' : 'National only'}
      </button>
      <select
        id={selectId}
        aria-label="State"
        className="folio-select stance-dialog-input"
        value={stateCode && !city ? stateCode : ''}
        onChange={(e) => e.target.value && onChoose(e.target.value)}
      >
        <option value="">Pick a state</option>
        {STATE_CODES.map((c) => (
          <option key={c} value={c}>
            {c === stateCode && city ? `All of ${stateName}` : STATE_CODE_TO_NAME[c] ?? c}
          </option>
        ))}
      </select>
      {canLocate && (
        <button type="button" className="folio-btn" disabled={locating} onClick={onUseMyLocation}>
          {locating ? 'Locating...' : 'Use my location'}
        </button>
      )}
    </div>
  )
}
