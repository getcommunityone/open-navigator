import { BOX_COLORS } from '../home/storyColors'
import { barShare, countsSentence, pickDisplay } from '../../utils/displayFit'
import { GENERIC_POSITIONS, SPLIT_NOTE, type PositionCounts, type TopicPositions } from '../../utils/topicPositions'

const ALL_SIDES_SPLIT_NOTE =
  'Both sides spoke: at those meetings the public or officials took both sides, or disagreed with each other. This is not neutral.'

const fmt = (n: number) => n.toLocaleString('en-US')
const pct = (n: number, of: number) => (of > 0 ? Math.round((n / of) * 100) : 0)

interface Props {
  counts: PositionCounts
  words: TopicPositions
  /** Exactly the scope the counts are for ("National", "California"). */
  scopeLabel: string
  labelledBy?: string
  /** True when `counts` combine the public's and officials' readings (v4 `side=all`, #2085). */
  allSides?: boolean
}

/**
 * "Who spoke" on a topic story (#1224): the public's position in the meetings the AI read, in the topic's own words
 * (utils/topicPositions, #1200). One bar per position, sized by its share of the meetings read; every count is a meeting
 * the AI (Jev) read, never a counted speaker. Meetings on record outside the four (not read yet, or a label outside the question, #1201) are said in a line, not drawn.
 */
export default function TopicPositionsBreakdown({ counts, words, scopeLabel, labelledBy, allSides = false }: Props) {
  const genericAll = allSides && words === GENERIC_POSITIONS
  const rows = [
    { key: 'against', label: genericAll ? 'Mostly opposed' : words.against, n: counts.against, color: BOX_COLORS.against },
    { key: 'for', label: genericAll ? 'Mostly supported' : words.for, n: counts.for, color: BOX_COLORS.for },
    { key: 'split', label: words.split, n: counts.split, color: BOX_COLORS.neutral },
    { key: 'silent', label: allSides ? 'Neither took a side' : words.silent, n: counts.silent, color: BOX_COLORS.meetings },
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
          No recorded positions yet: no meeting {scopeLabel === 'National' ? 'nationally' : `in ${scopeLabel}`} has a reading of {allSides ? "the public's or officials'" : "the public's"} position in these counts.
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
                {fmt(r.n)}
                {total > 0 && <span className="topic-positions-pct"> · {barShare(r.n, total)}</span>}
              </span>
            </li>
          ))}
        </ul>
      </>
      )}
      <figcaption className="stance-note">
        {scopeLabel}: {fmt(counts.read)} {counts.read === 1 ? 'meeting' : 'meetings'} read by an AI (each meeting's transcript, never a count of
        speakers){unread ? `; ${fmt(unread)} more on record aren't shown here (not read yet, or read in a label this page can't show)` : ''}. {words.forMeans ? `${words.forMeans}. ` : ''}
        {allSides ? ALL_SIDES_SPLIT_NOTE : SPLIT_NOTE}
      </figcaption>
    </figure>
  )
}
