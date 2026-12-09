import type { ReactNode } from 'react'

/**
 * A heading written as a sentence with blanks that are the controls: "What did [Alabama] say about [data centers]?".
 * The props mirror the shared component another branch is building (`components/story/SentenceHeading`), so the two can be
 * merged into one afterwards: a template of text parts and blanks, each blank `{ id, label, value, display, options, onChange,
 * searchable? }`, and an optional "Try" row. Local addition: a blank may bring its own `control` (the place blank uses the
 * place popover, which also takes a community), shown instead of the select built from `options`.
 */
export interface BlankOption {
  value: string
  label: string
  group?: string
  hint?: string
}
export interface Blank {
  id: string
  /** The accessible name ("Place", "Topic"). */
  label: string
  value: string
  /** The text the blank shows for the current value. */
  display: string
  options: BlankOption[]
  onChange: (value: string) => void
  searchable?: boolean
  /** Replaces the select built from `options`. */
  control?: ReactNode
}
export type TemplatePart = string | { blank: string }
export interface Suggestion {
  label: string
  onPick: () => void
}
interface Props {
  template: TemplatePart[]
  blanks: Blank[]
  as?: 'h1' | 'h2'
  className?: string
  suggestions?: Suggestion[]
  /** Drawn at the end of the sentence, after its last word (the headline's "i", #2597). */
  after?: ReactNode
}

/** A template part that is only closing punctuation ("?", "."), which must stay on the line of the word before it. */
export function isClosingMark(part: string): boolean {
  return /^\s*[?!.,;:]+\s*$/.test(part)
}

function BlankSelect({ b }: { b: Blank }) {
  const groups = [...new Set(b.options.map((o) => o.group ?? ''))]
  return (
    <span className="stance-blank-wrap">
      <select className="stance-blank" aria-label={b.label} value={b.value} onChange={(e) => b.onChange(e.target.value)}>
        {groups.map((g) => {
          const opts = b.options
            .filter((o) => (o.group ?? '') === g)
            .map((o) => (
              <option key={o.value} value={o.value} title={o.hint}>
                {o.label}
              </option>
            ))
          return g ? (
            <optgroup key={g} label={g}>
              {opts}
            </optgroup>
          ) : (
            opts
          )
        })}
      </select>
      <span aria-hidden="true" className="stance-blank-caret">
        ▾
      </span>
    </span>
  )
}

/** The sentence as plain words, each blank read as its current choice: "America is divided on short-term rentals." */
export function sentenceText(template: TemplatePart[], blanks: Blank[]): string {
  return template
    .map((part) => (typeof part === 'string' ? part : (blanks.find((x) => x.id === part.blank)?.display ?? '')))
    .join('')
    .replace(/\s+/g, ' ')
    .trim()
}

/** The index of the template part drawn last: a closing mark after a blank is drawn with that blank. -1 when empty. */
function lastDrawnIndex(template: TemplatePart[]): number {
  const n = template.length - 1
  if (n < 0) return -1
  const last = template[n]
  if (typeof last === 'string' && isClosingMark(last) && n > 0 && typeof template[n - 1] !== 'string') return n - 1
  return n
}

export default function SentenceHeading({ template, blanks, as: Tag = 'h1', className, suggestions, after }: Props) {
  // The heading is the plain sentence (visually hidden); the controls sit in a div beside it. Inside a heading, a
  // select's options become the heading's text, so crawlers and screen readers read "America ▾ is divided on Data
  // centers Gun control Pickleball…" as the page's h1 (#2206).
  const lastDrawn = lastDrawnIndex(template)
  return (
    <>
      <Tag className="sr-only">{sentenceText(template, blanks)}</Tag>
      <div className={`stance-sentence${className ? ` ${className}` : ''}`} data-sentence-controls>
        {template.map((part, i) => {
          // #2832: the last element drawn carries `after` (the ⓘ) in a span that doesn't wrap, so the ⓘ never sits on a
          // line by itself (a word joiner alone doesn't stop the browser breaking before an inline-block).
          const isLast = i === lastDrawn
          if (typeof part === 'string') {
            // Closing punctuation is drawn with the blank before it (below), so "?" never wraps onto a line alone.
            if (isClosingMark(part) && i > 0 && typeof template[i - 1] !== 'string') return null
            if (isLast && after) {
              const m = /(\S+)(\s*)$/.exec(part)
              if (m) {
                return (
                  <span key={i}>
                    {part.slice(0, m.index)}
                    <span className="stance-nowrap">
                      {m[1]}
                      {after}
                    </span>
                    {m[2]}
                  </span>
                )
              }
            }
            return <span key={i}>{part}</span>
          }
          const b = blanks.find((x) => x.id === part.blank)
          if (!b) return null
          const next = template[i + 1]
          const mark = typeof next === 'string' && isClosingMark(next) ? next.trim() : ''
          const info = isLast ? after : undefined
          return (
            <span key={i} className={mark || info ? 'stance-nowrap' : undefined}>
              {b.control ?? <BlankSelect b={b} />}
              {mark}
              {info}
            </span>
          )
        })}
        {lastDrawn < 0 && after}
      </div>
      {suggestions && suggestions.length > 0 && (
        <p className="stance-try">
          Try:{' '}
          {suggestions.map((s) => (
            <button key={s.label} type="button" className="folio-link-btn" onClick={s.onPick}>
              {s.label}
            </button>
          ))}
        </p>
      )}
    </>
  )
}
