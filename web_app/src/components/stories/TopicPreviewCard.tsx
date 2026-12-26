import { useId, useMemo, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { TopicCaptionFacts } from '../../api/topics'
import type { TopicTimelineResponse } from '../../api/topicTimeline'
import type { YoyResponse } from '../../api/topicsYoy'
import { storyScopeLabel, type StoryScope } from '../../utils/dataStory'
import { SERIES_COLOR } from '../../utils/houseTheme'
import {
  buildTopicFinding,
  canonicalTopicMeetings,
  extractComparableTrend,
  factsMatchScope,
  formatAxisPct,
  formatFreshnessDate,
  formatJurisdictionSpread,
  formatSharePct,
  timelineMatchesScope,
  type TopicTrendSummary,
} from '../../utils/storiesChart'
import type { StoryIndexCard } from '../../utils/storyIndex'
import { storyStartHref } from '../../utils/storyNav'
import { niceMax } from '../../utils/storyTimeline'
import HowCalculated from '../stance/HowCalculated'

const fmt = (n: number) => n.toLocaleString('en-US')

interface Props {
  card: StoryIndexCard
  scope: StoryScope
  scopeQuery: string
  timeline: TopicTimelineResponse | undefined
  timelinePending: boolean
  timelineError: boolean
  facts: TopicCaptionFacts | undefined
  yoy: YoyResponse | undefined
  isLead: boolean
  onSelectLead: (slug: string) => void
  /** Extra detail under the card (the data center record counts). */
  children?: ReactNode
}

function ShareSparkline({ trend, title }: { trend: TopicTrendSummary; title: string }) {
  const gradId = useId()
  const W = 280
  const H = 72
  const padL = 6
  const padR = 8
  const padT = 13
  const padB = 18
  const plotW = W - padL - padR
  const plotH = H - padT - padB

  const first = trend.first!
  const latest = trend.latest!
  const span = Math.max(1, latest.yearNum - first.yearNum)
  const xOf = (yr: number) => padL + ((yr - first.yearNum) / span) * plotW
  const vmaxPct = niceMax(Math.max(0.1, ...trend.comparableYears.map((p) => p.share * 100)) * 1.1)
  const yOf = (share: number) => padT + plotH - ((share * 100) / vmaxPct) * plotH
  const baseY = yOf(0)

  return (
    <svg
      className="sb-spark-svg"
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`${title} share of recorded meetings sparkline from ${first.year} to ${latest.year}, latest ${formatSharePct(latest.share)}`}
    >
      <defs>
        <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={SERIES_COLOR} stopOpacity={0.18} />
          <stop offset="100%" stopColor={SERIES_COLOR} stopOpacity={0.01} />
        </linearGradient>
      </defs>

      {/* Top reference and baseline */}
      <line x1={padL} x2={W - padR} y1={padT} y2={padT} stroke="var(--rule)" strokeWidth={0.75} strokeDasharray="2 3" />
      <line x1={padL} x2={W - padR} y1={baseY} y2={baseY} stroke="var(--rule)" strokeWidth={1} />
      <text className="sb-spark-axis" x={padL} y={padT - 2} textAnchor="start">
        {formatAxisPct(vmaxPct)}
      </text>

      {/* Contiguous runs (gaps never bridged) */}
      {trend.runs.map((run, ri) => {
        if (run.length === 1) {
          const p = run[0]!
          return (
            <circle
              key={ri}
              cx={xOf(p.yearNum)}
              cy={yOf(p.share)}
              r={2.5}
              fill={p.thin ? 'var(--paper-raised)' : SERIES_COLOR}
              stroke={SERIES_COLOR}
              strokeWidth={1.5}
            />
          )
        }
        const lineD = run
          .map((p, i) => `${i === 0 ? 'M' : 'L'}${xOf(p.yearNum).toFixed(1)},${yOf(p.share).toFixed(1)}`)
          .join(' ')
        const firstX = xOf(run[0]!.yearNum).toFixed(1)
        const lastX = xOf(run[run.length - 1]!.yearNum).toFixed(1)
        const areaD = `${lineD} L${lastX},${baseY.toFixed(1)} L${firstX},${baseY.toFixed(1)} Z`
        return (
          <g key={ri}>
            <path d={areaD} fill={`url(#${gradId})`} />
            <path
              d={lineD}
              fill="none"
              stroke={SERIES_COLOR}
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </g>
        )
      })}

      {/* Hollow marker on any thin year */}
      {trend.comparableYears
        .filter((p) => p.thin && p.year !== latest.year)
        .map((p) => (
          <circle
            key={p.year}
            cx={xOf(p.yearNum)}
            cy={yOf(p.share)}
            r={2.5}
            fill="var(--paper-raised)"
            stroke={SERIES_COLOR}
            strokeWidth={1.5}
          />
        ))}

      {/* Latest point highlight */}
      <circle
        cx={xOf(latest.yearNum)}
        cy={yOf(latest.share)}
        r={3.5}
        fill={latest.thin ? 'var(--paper-raised)' : SERIES_COLOR}
        stroke={latest.thin ? SERIES_COLOR : 'var(--paper-raised)'}
        strokeWidth={1.5}
      />

      {/* Start and end year ticks */}
      <text className="sb-spark-axis" x={padL} y={H - 3} textAnchor="start">
        {first.year}
      </text>
      <text className="sb-spark-axis" x={W - padR} y={H - 3} textAnchor="end">
        {latest.year}
      </text>
    </svg>
  )
}

/**
 * Uniform USAFacts-style chart-preview card:
 * 1) Top meta row (topic label, lead-chart toggle, ⓘ method popover)
 * 2) Consistent visual preview slot (share sparkline when comparable, plain count + "not enough meetings to compare yet" below floor)
 * 3) Neutral finding headline linking to `/stories/<slug>`
 * 4) One consistent fast-fact line
 * 5) Footer with freshness date + source and aligned Read story CTA
 */
export default function TopicPreviewCard({
  card,
  scope,
  scopeQuery,
  timeline,
  timelinePending,
  timelineError,
  facts,
  yoy,
  isLead,
  onSelectLead,
  children,
}: Props) {
  const headingId = `story-card-${card.key}`
  const scopedTimeline = timelineMatchesScope(timeline, scope) ? timeline : undefined
  const scopedFacts = factsMatchScope(facts, scope) ? facts : undefined
  const trend = useMemo(() => extractComparableTrend(scopedTimeline), [scopedTimeline])
  const totalMeetings = canonicalTopicMeetings(scopedFacts, scopedTimeline, scope)
  const slug = card.story ?? card.captionKey
  const placeLabel = storyScopeLabel(scope)

  const finding = useMemo(
    () =>
      buildTopicFinding({
        slug,
        title: card.title,
        scope,
        trend,
        totalMeetings,
      }),
    [slug, card.title, scope, trend, totalMeetings],
  )

  const freshness = formatFreshnessDate(yoy, scopedTimeline)
  const stateSpread = !scope.stateCode ? formatJurisdictionSpread(scopedFacts?.states) : null
  const href = card.story ? storyStartHref(card.story, scopeQuery) : `/stories${scopeQuery}`

  // Strictly ONE fast-fact line with the single canonical meeting count (never 3 conflicting counts).
  let fastFact: string
  if (timelinePending && totalMeetings == null) {
    fastFact = `Loading ${placeLabel} meeting count…`
  } else if (totalMeetings != null && totalMeetings > 0) {
    if (stateSpread) {
      fastFact = `${fmt(totalMeetings)} ${totalMeetings === 1 ? 'meeting' : 'meetings'} on record across ${stateSpread}`
    } else {
      fastFact = `${fmt(totalMeetings)} ${totalMeetings === 1 ? 'meeting' : 'meetings'} on record ${placeLabel === 'National' ? 'nationally' : `in ${placeLabel}`}`
    }
  } else if (totalMeetings == null) {
    fastFact = `Meeting count not available right now`
  } else {
    fastFact = `No meetings on record ${placeLabel === 'National' ? 'nationally' : `in ${placeLabel}`} yet`
  }

  return (
    <li data-story-card={card.key} data-status="live" className="sb-card-item">
      <article className={`sb-card${isLead ? ' is-lead' : ''}`} aria-labelledby={headingId}>
        {/* Top bar: topic eyebrow, chart switcher, ⓘ methodology */}
        <div className="sb-card-top">
          <span className="sb-card-topic">{card.title}</span>
          <div className="sb-card-top-right">
            {isLead ? (
              <span className="sb-card-lead-badge">In lead chart</span>
            ) : card.story ? (
              <button
                type="button"
                className="sb-card-chart-btn"
                onClick={() => onSelectLead(card.story!)}
                aria-label={`Show ${card.title} in the lead chart`}
              >
                Show in chart
              </button>
            ) : null}
            <HowCalculated caption={{ method: finding.method, basis: null }} />
          </div>
        </div>

        {/* Visual preview slot: fixed height for cross-card alignment */}
        <div className="sb-card-preview">
          {timelinePending && !scopedTimeline ? (
            <div className="sb-card-preview-skeleton" aria-hidden="true" />
          ) : trend.hasComparableTrend && trend.latest ? (
            <div className="sb-spark-wrap">
              <div className="sb-spark-chart">
                <ShareSparkline trend={trend} title={card.title} />
              </div>
              <div className="sb-spark-stat">
                <span className="sb-spark-value">{formatSharePct(trend.latest.share)}</span>
                <span className="sb-spark-sub">in {trend.latest.year}</span>
                {finding.deltaCue && <span className="sb-spark-delta">{finding.deltaCue}</span>}
              </div>
            </div>
          ) : (
            <div className="sb-under-box" data-testid="card-under-threshold">
              <span className="sb-under-count">
                {totalMeetings != null ? `${fmt(totalMeetings)} ${totalMeetings === 1 ? 'meeting' : 'meetings'}` : '—'}
              </span>
              <span className="sb-under-label">
                {(timelineError && !scopedTimeline) || totalMeetings == null
                  ? 'the yearly figures could not be loaded'
                  : 'not enough meetings to compare yet'}
              </span>
            </div>
          )}
        </div>

        {/* Finding headline (opens our own story page in the same tab) */}
        <h3 className="sb-card-headline" id={headingId}>
          <Link to={href} className="sb-card-headline-link">
            {finding.headline}
          </Link>
        </h3>

        {/* Single fast-fact line */}
        <p className="sb-card-fact" data-testid="story-card-meetings">
          {fastFact}
        </p>

        {/* Uniform footer: date + source on left, aligned action link on right */}
        <footer className="sb-card-footer">
          <span className="sb-card-source">
            {freshness ? `${freshness} · ` : ''}Public meeting transcripts
          </span>
          <Link to={href} className="sb-card-read">
            Read story <span aria-hidden="true">→</span>
          </Link>
        </footer>
        {children}
      </article>
    </li>
  )
}
