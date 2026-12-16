import { useId, useState } from 'react'
import { barDrill, type BarDrill, type ReadingBar } from '../../api/storyDrill'
import { DrillValue, KpiDrillSheet } from './KpiDrill'
import { BOX_COLORS } from '../home/storyColors'
import { barShare, countsSentence, pickDisplay } from '../../utils/displayFit'
import { GENERIC_POSITIONS, SPLIT_NOTE, type PositionCounts, type TopicPositions } from '../../utils/topicPositions'
import { whoWords, type Who } from '../../utils/storyCaption'

const ALL_SIDES_SPLIT_NOTE =
  'Both sides spoke: at those meetings the public or officials took both sides, or disagreed with each other. This is not neutral.'
/** #2161: under Compare: Officials the counts are voting officials' positions, so the note names them, not the public. */
const COUNCIL_SPLIT_NOTE = 'Both sides: at those meetings voting officials took both sides, or disagreed with each other. This is not neutral.'
const SPLIT_NOTE_FOR: Record<Who, string> = { public: SPLIT_NOTE, all: ALL_SIDES_SPLIT_NOTE, council: COUNCIL_SPLIT_NOTE }
const SILENT_FOR: Record<Exclude<Who, 'public'>, string> = { all: 'Neither took a side', council: 'No official took a side' }

const fmt = (n: number) => n.toLocaleString('en-US')
const pct = (n: number, of: number) => (of > 0 ? Math.round((n / of) * 100) : 0)

interface Props {
  counts: PositionCounts
  words: TopicPositions
  /** Exactly the scope the counts are for ("National", "California"). */
  scopeLabel: string
  labelledBy?: string
  /** Whose positions `counts` are (#2161): the public, the public and officials (v4 `side=all`), or voting officials
   *  (`side=council`). The words name that group. */
  who?: Who
  /** Older form of `who="all"` (#2085). */
  allSides?: boolean
  /** #1292: when given, each bar's number opens the meetings behind it (`/topics/{topic}/meetings-by-reading`). `side`
   *  and `proposition` must be the reading `counts` came from, so the list adds up to the bar. */
  drill?: BarDrill
}

/**
 * "Who spoke" on a topic story (#1224): the public's position in the meetings the AI read, in the topic's own words
 * (utils/topicPositions, #1200). One bar per position, sized by its share of the meetings read; every count is a meeting
 * the AI (Jev) read, never a counted speaker. Meetings on record outside the four (not read yet, or a label outside the question, #1201) are said in a line, not drawn.
 */
export default function TopicPositionsBreakdown({ counts, words, scopeLabel, labelledBy, who: whoProp, allSides = false, drill }: Props) {
  const who: Who = whoProp ?? (allSides ? 'all' : 'public')
  const sheetId = useId()
  const [openBar, setOpenBar] = useState<ReadingBar | null>(null)
  const genericAll = who !== 'public' && words === GENERIC_POSITIONS
  const rows: { key: ReadingBar; label: string; n: number; color: string }[] = [
    { key: 'against', label: genericAll ? 'Mostly opposed' : words.against, n: counts.against, color: BOX_COLORS.against },
    { key: 'for', label: genericAll ? 'Mostly supported' : words.for, n: counts.for, color: BOX_COLORS.for },
    { key: 'split', label: words.split, n: counts.split, color: BOX_COLORS.neutral },
    { key: 'silent', label: who === 'public' ? words.silent : SILENT_FOR[who], n: counts.silent, color: BOX_COLORS.meetings },
  ]
  // The shared display rule (#1289, applied here by #1290): no zero rows and no percentages; a few meetings read are a
  // sentence, 20 or more sorted count bars.
  const display = pickDisplay({ items: counts.read, categories: rows.map((r) => r.n) })
  const kept = rows.filter((r) => r.n > 0)
  const shown = [...kept].sort((a, b) => b.n - a.n)
  const max = Math.max(1, ...shown.map((r) => r.n))
  const total = shown.reduce((a, r) => a + r.n, 0)
  const asSentence = display.kind === 'list' || display.kind === 'sentence'
  const unread = counts.meetings != null ? Math.max(0, counts.meetings - counts.read) : null
  return (
    <figure className="topic-positions" aria-labelledby={labelledBy}>
      {display.kind === 'empty' ? (
        <p className="stance-nodata" role="status">
          No recorded positions yet: no meeting {scopeLabel === 'National' ? 'nationally' : `in ${scopeLabel}`} has a reading of {whoWords(who).poss} position in these counts.
        </p>
      ) : asSentence ? (
        <p className="stance-fit-lead" data-display="sentence">
          {fmt(counts.read)} {counts.read === 1 ? 'meeting' : 'meetings'} read. {countsSentence(kept.map((r) => ({ label: r.label, count: r.n })))}
        </p>
      ) : (
      <>
        <ul className="topic-positions-rows" data-display={display.kind}>
          {shown.map((r) => (
            <li key={r.key} className="topic-positions-row">
              <span className="topic-positions-label">{r.label}</span>
              <span className="topic-positions-bar" aria-hidden="true">
                <span style={{ width: `${pct(r.n, max)}%`, background: r.color }} />
              </span>
              <span className="topic-positions-n">
                <DrillValue
                  label={`${r.label}, meetings`}
                  open={openBar === r.key}
                  controls={sheetId}
                  onToggle={() => setOpenBar(openBar === r.key ? null : r.key)}
                  drillable={!!drill && r.n > 0}
                >
                  {fmt(r.n)}
                </DrillValue>
                {total > 0 && <span className="topic-positions-pct"> · {barShare(r.n, total)}</span>}
              </span>
            </li>
          ))}
        </ul>
        {/* The list shows only while its bar is drawn: a scope or Compare change that drops the bar closes it. */}
        {drill && openBar && shown.some((r) => r.key === openBar) && (
          <KpiDrillSheet
            key={openBar}
            id={sheetId}
            drill={barDrill(drill, openBar)}
            title={rows.find((r) => r.key === openBar)?.label ?? 'Meetings'}
            scope={drill.scope}
            scopeLabel={scopeLabel}
            onClose={() => setOpenBar(null)}
          />
        )}
      </>
      )}
      <figcaption className="stance-note">
        {scopeLabel}: {fmt(counts.read)} {counts.read === 1 ? 'meeting' : 'meetings'} read by an AI (each meeting's transcript, never a count of
        speakers){unread ? `; ${fmt(unread)} more on record aren't shown here (not read yet, or read in a label this page can't show)` : ''}. {words.forMeans ? `${words.forMeans}. ` : ''}
        {SPLIT_NOTE_FOR[who]}
      </figcaption>
    </figure>
  )
}
