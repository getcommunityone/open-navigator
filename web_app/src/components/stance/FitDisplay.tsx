import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { stanceGroupColor } from '../home/storyColors'
import type { ReactNode } from 'react'
import { cappedLead, type DotsSpec } from '../../utils/stanceGame'
import { barShare, countsSentence, specDisplay, topCategories, type CategoryCount } from '../../utils/displayFit'
import SourceLine from './SourceLine'
import { excerptAroundMark, hasQuoteText, highlightSnippet } from '../../lib/highlight'

const fmt = (n: number) => n.toLocaleString('en-US')
/** "data center project" → "data center projects" (the spec's units are all regular). */
const plural = (unit: string, n: number) => (n === 1 ? unit : `${unit}s`)
const whereIn = (scope: string) => (scope === 'National' ? 'nationally' : `in ${scope}`)

/** The records behind a spec, one row each: name (a link when it has a source, except a record dot: its source is a line under it, #1700), status, place and date. */
export function RecordList({ spec, showStatus }: { spec: DotsSpec; showStatus: boolean }) {
  return (
    <ul className="stance-fit-list">
      {spec.groups.flatMap((g) =>
        g.dots.map((d, i) => {
          const meta = [showStatus ? g.label : null, d.place, d.date].filter(Boolean).join(' · ')
          return (
            <li key={`${g.key}-${d.id}-${i}`}>
              {d.url && !d.source ? (
                <a href={d.url} target="_blank" rel="noopener noreferrer">
                  {d.title}
                </a>
              ) : (
                <span>{d.title}</span>
              )}
              {meta && <span className="stance-fit-meta">{meta}</span>}
              {/* #1700: a record dot names its source and links out on its own line; the title never leaves the page. */}
              {d.source && <SourceLine as="span" className="stance-fit-meta" name={d.source.name} url={d.source.url} />}
              {/* #1676: the passage's own words, matched term marked, so the row says what the reader will hear. */}
              {hasQuoteText(d.quote) && (
                <blockquote className="stance-fit-quote">
                  “{highlightSnippet(excerptAroundMark(d.quote))}”
                  {(d.speakerName || d.role) && <span className="stance-fit-meta">{[d.speakerName, d.role].filter(Boolean).join(' · ')}</span>}
                </blockquote>
              )}
              {d.detail?.map((line) => (
                <span key={line} className="stance-fit-meta">
                  {line}
                </span>
              ))}
            </li>
          )
        }),
      )}
    </ul>
  )
}

/** Sorted horizontal bars, each with its count and its share of the bars drawn (#1770); 8 or more categories fold into the top 7 + "Other". */
export function CountBars({ rows, label }: { rows: CategoryCount[]; label: string }) {
  const top = topCategories(rows)
  const max = Math.max(1, ...top.map((r) => r.count))
  const sum = top.reduce((a, r) => a + r.count, 0)
  const lead = top[0]
  // The title leads with the biggest bar; the key says what a bar is and what grey means (#1409).
  const title = lead && top.length > 1 && sum >= 5 ? `${label}: ${lead.label} leads with ${fmt(lead.count)} of ${fmt(sum)}` : label
  // A chart of stances keys each stance's own colour (#1674); any other chart keys the one bar colour.
  const stanceRows = top.filter((r) => stanceGroupColor(r.label))
  const legend: LegendItem[] = [
    ...(stanceRows.length
      ? stanceRows.map((r) => ({ key: r.label, label: r.label, color: stanceGroupColor(r.label)! }))
      : [{ key: 'bar', label: 'Bar length = how many; count and share at the right', color: 'var(--series, #36489F)' }]),
    ...(top.some((r) => r.other) ? [{ key: 'other', label: 'Other: the smaller groups together', color: 'var(--ink-2)' }] : []),
  ]
  return (
    <ChartFrame title={title} legend={legend}>
    <ol className="stance-fit-bars" aria-label={label}>
      {top.map((r) => (
        <li key={r.label} data-group={r.label} data-other={r.other ? '' : undefined}>
          <span className="stance-fit-bar-label">{r.label}</span>
          <span className="stance-fit-bar-track" aria-hidden="true">
            {/* A stance keeps its own colour whatever its rank (#1674); any other group is the default teal. */}
            {/* One bar is one real count, so it is a box a particle flight can land on (#3188); never drawn for a zero. */}
            <span className="stance-fit-bar" style={{ width: `${(100 * r.count) / max}%`, ...(stanceGroupColor(r.label) ? { background: stanceGroupColor(r.label)! } : {}) }} data-box="" data-group={r.label} />
          </span>
          <span className="stance-fit-bar-n">
            {fmt(r.count)}
            {sum > 0 && <span className="stance-fit-bar-pct"> · {barShare(r.count, sum)}</span>}
          </span>
        </li>
      ))}
    </ol>
    </ChartFrame>
  )
}

interface Props {
  spec: DotsSpec
  /** "Alabama", "Tuscaloosa, Alabama" or "National". */
  scopeLabel: string
  /** The dot or unit chart, drawn only when the rule picks it (about 20–200 individual items). */
  units: ReactNode
  /** Under the bars (a data table toggle); not shown with a list or a sentence, which already are the data. */
  barsExtra?: ReactNode
}

/**
 * One panel's figure, in the form the shared rule (utils/displayFit) picks from its count (#1289): a list for a handful of
 * records, a sentence for a few counts, sorted count bars for more, the unit chart only for about 20–200 records. No panel
 * picks its own form.
 */
export default function FitDisplay({ spec, scopeLabel, units, barsExtra }: Props) {
  const { display, rows, items } = specDisplay(spec)
  const where = whereIn(scopeLabel)
  // Without a whole-scope total the list may be capped (the source note says so): never state it as the total.
  // A capped list names itself: "Showing the newest 500 of 6,323 meeting passages", never the cap as the count (#1705).
  const capped = cappedLead(items, spec.onRecord, `${spec.unit}s`)
  const lead = capped
    ? `${capped.charAt(0).toUpperCase()}${capped.slice(1)} ${where}`
    : `${spec.grandTotal == null ? 'At least ' : ''}${fmt(items)} ${plural(spec.unit, items)} on record ${where}`
  const live = rows.filter((r) => r.count > 0)
  const records = !spec.countsOnly && spec.groups.some((g) => g.dots.length > 0)
  switch (display.kind) {
    case 'empty':
      return null
    case 'list':
      return (
        <div className="stance-fit" data-display="list">
          {records ? (
            <>
              <p className="stance-fit-lead">
                {lead}
                {live.length > 1 ? `. ${countsSentence(rows)}` : ':'}
              </p>
              <RecordList spec={spec} showStatus />
            </>
          ) : (
            <p className="stance-fit-lead">
              {lead}. {live.length > 1 ? countsSentence(rows) : ''}
            </p>
          )}
        </div>
      )
    case 'sentence':
    case 'line':
      return (
        <div className="stance-fit" data-display="sentence">
          <p className="stance-fit-lead">
            {lead}. {countsSentence(rows)}
          </p>
          {records && (
            <details className="stance-fit-more">
              <summary>Show the {fmt(spec.drawn)} {plural(spec.unit, spec.drawn)}</summary>
              <RecordList spec={spec} showStatus />
            </details>
          )}
        </div>
      )
    case 'bars':
    case 'top-bars': {
      return (
        <div className="stance-fit" data-display={display.kind}>
          <p className="stance-fit-lead">{lead}.</p>
          {/* Sorted bars, each with its count and share (#1770): the grid of 100 squares made the reader count squares. */}
          <CountBars rows={rows} label={`${spec.title}, ${scopeLabel}`} />
          {barsExtra}
        </div>
      )
    }
    case 'units':
      return (
        <div className="stance-fit" data-display="units">
          {units}
        </div>
      )
  }
}
