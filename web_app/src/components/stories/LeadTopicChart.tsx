import { useId, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import type { TopicCaptionFacts } from '../../api/topics'
import type { TopicTimelineResponse } from '../../api/topicTimeline'
import type { YoyResponse } from '../../api/topicsYoy'
import { pickYearTicks } from '../../utils/axisTicks'
import { storyPlaceDisplay, storyScopeLabel, type StoryScope } from '../../utils/dataStory'
import { SERIES_COLOR } from '../../utils/houseTheme'
import {
  buildTopicFinding,
  canonicalTopicMeetings,
  clearLabelY,
  extractComparableTrend,
  factsMatchScope,
  formatAxisPct,
  formatFreshnessDate,
  formatJurisdictionSpread,
  formatSharePct,
  SHARE_MIN_RECORDED,
  SHARE_MIN_TOPIC,
  timelineMatchesScope,
  type ComparableYear,
} from '../../utils/storiesChart'
import type { StoryIndexCard } from '../../utils/storyIndex'
import { storyStartHref } from '../../utils/storyNav'
import { niceMax } from '../../utils/storyTimeline'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { useChartWidth } from '../stance/useChartWidth'

const fmt = (n: number) => n.toLocaleString('en-US')

interface Props {
  card: StoryIndexCard
  scope: StoryScope
  scopeQuery: string
  timeline: TopicTimelineResponse | undefined
  timelinePending: boolean
  timelineError: boolean
  onRetryTimeline: () => void
  facts: TopicCaptionFacts | undefined
  yoy: YoyResponse | undefined
  isMostDiscussed: boolean
}

/**
 * Full-width USAFacts-style lead chart in `ChartFrame` for the chosen (or most-discussed) topic.
 * Draws yearly share of recorded meetings ONLY for years that pass the 20-recorded / 3-topic floor;
 * when a topic/place is under the threshold, shows the plain count and honest note instead of a chart.
 */
export default function LeadTopicChart({
  card,
  scope,
  scopeQuery,
  timeline,
  timelinePending,
  timelineError,
  onRetryTimeline,
  facts,
  yoy,
  isMostDiscussed,
}: Props) {
  const gradId = useId()
  const { ref: widthRef, width, screenWidth } = useChartWidth<HTMLDivElement>(860)
  const [activeYear, setActiveYear] = useState<string | null>(null)

  const scopedTimeline = timelineMatchesScope(timeline, scope) ? timeline : undefined
  const scopedFacts = factsMatchScope(facts, scope) ? facts : undefined
  const trend = useMemo(() => extractComparableTrend(scopedTimeline), [scopedTimeline])
  const totalMeetings = canonicalTopicMeetings(scopedFacts, scopedTimeline, scope)
  const slug = card.story ?? card.captionKey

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

  const placeLabel = storyScopeLabel(scope)
  const placeDisplay = storyPlaceDisplay(scope)
  const freshness = formatFreshnessDate(yoy, scopedTimeline)
  const stateSpread = !scope.stateCode ? formatJurisdictionSpread(scopedFacts?.states) : null

  const yearSpan =
    trend.first && trend.latest
      ? trend.first.year === trend.latest.year
        ? trend.latest.year
        : `${trend.first.year}–${trend.latest.year}`
      : null

  const dekParts: string[] = []
  if (trend.hasComparableTrend && yearSpan) {
    dekParts.push(`Share of recorded meetings mentioning ${card.title.toLowerCase()} in ${placeDisplay}, ${yearSpan}.`)
  } else if (totalMeetings != null && totalMeetings > 0) {
    dekParts.push(
      `${fmt(totalMeetings)} recorded ${totalMeetings === 1 ? 'meeting' : 'meetings'} in ${placeDisplay} on ${card.title.toLowerCase()}.`,
    )
  } else if (!timelinePending) {
    dekParts.push(`Recorded city and county meetings on ${card.title.toLowerCase()} in ${placeDisplay}.`)
  }
  if (trend.hasComparableTrend && totalMeetings != null && totalMeetings > 0) {
    dekParts.push(
      stateSpread
        ? `${fmt(totalMeetings)} meetings on record across ${stateSpread.replace(/\.$/, '')}.`
        : `${fmt(totalMeetings)} meetings on record.`,
    )
  }

  // A gap is a break in the line, not a colour, so it is said in words.
  if (trend.hasComparableTrend && trend.excludedInteriorYears.length > 0) {
    dekParts.push(`The line breaks at ${trend.excludedInteriorYears.join(', ')}: too few meetings to compare.`)
  }

  const legend: LegendItem[] = trend.hasComparableTrend
    ? [
        { key: 'share', label: `Share of recorded meetings on ${card.title.toLowerCase()} (%)`, color: SERIES_COLOR, shape: 'line' },
        { key: 'point', label: 'Comparable year (≥ 20 recorded & ≥ 3 topic meetings)', color: SERIES_COLOR, shape: 'dot' },
        ...(trend.hasThin ? [{ key: 'thin', label: 'Thin recording coverage that year', color: SERIES_COLOR, shape: 'ring' as const }] : []),
      ]
    : totalMeetings != null
      ? [{ key: 'count', label: `Plain count of recorded meetings mentioning ${card.title.toLowerCase()}`, color: SERIES_COLOR, shape: 'square' }]
      : []

  const sourceLine = (
    <>
      {freshness ? <span>{freshness}</span> : null}
      {freshness ? ' · ' : null}
      <span>Source: Public city and county meeting transcripts (CommunityOne Navigator)</span>
    </>
  )

  const storyUrl = card.story ? storyStartHref(card.story, scopeQuery) : null
  const controls = storyUrl ? (
    <Link className="sb-lead-cta" to={storyUrl}>
      Explore {card.title} <span aria-hidden="true">→</span>
    </Link>
  ) : null

  const activePoint: ComparableYear | null =
    (activeYear ? trend.comparableYears.find((p) => p.year === activeYear) : null) ?? trend.latest

  // Responsive SVG geometry
  const isPhone = screenWidth < 600
  const svgW = Math.max(300, width)
  const svgH = isPhone ? 185 : 220
  const padL = isPhone ? 42 : 48
  const padR = isPhone ? 22 : 28
  const padT = 26
  const padB = 30
  const plotW = Math.max(120, svgW - padL - padR)
  const plotH = Math.max(80, svgH - padT - padB)

  const minYear = trend.first?.yearNum ?? 0
  const maxYear = trend.latest?.yearNum ?? 1
  const yearSpanNum = Math.max(1, maxYear - minYear)
  const xOf = (yearNum: number) => padL + ((yearNum - minYear) / yearSpanNum) * plotW

  const rawMaxPct = Math.max(0.1, ...trend.comparableYears.map((p) => p.share * 100))
  const vmaxPct = niceMax(rawMaxPct * 1.12)
  const yOf = (share: number) => padT + plotH - ((share * 100) / vmaxPct) * plotH
  const yTicks = [0, vmaxPct / 2, vmaxPct]

  const allSpanYears = useMemo(() => {
    if (!trend.hasComparableTrend) return []
    const out: number[] = []
    for (let y = minYear; y <= maxYear; y++) out.push(y)
    return out
  }, [trend.hasComparableTrend, minYear, maxYear])

  const xTicks = useMemo(() => pickYearTicks(allSpanYears, plotW, 11), [allSpanYears, plotW])

  // The latest year's label is right-aligned over the end of the line, so it goes above the line's highest point under it.
  const LABEL_W = 46
  const latestX = trend.latest ? Math.min(svgW - padR, xOf(trend.latest.yearNum)) : 0
  const latestY =
    clearLabelY(trend.comparableYears.map((p) => ({ x: xOf(p.yearNum), y: yOf(p.share) })), latestX - LABEL_W, latestX, 10) ?? 14

  const showPeakLabel =
    trend.peak &&
    trend.latest &&
    trend.peak.year !== trend.latest.year &&
    Math.abs(xOf(trend.peak.yearNum) - xOf(trend.latest.yearNum)) > 58

  return (
    <section className="sb-lead-section" aria-label={`Lead chart: ${card.title} in ${placeLabel}`}>
      <div className="sb-lead-meta-row">
        <span className="sb-lead-kicker">
          {isMostDiscussed ? 'Most-discussed topic' : 'Selected topic'} · {card.title}
        </span>
        <span className="sb-lead-scope-pill">{placeLabel}</span>
      </div>

      <ChartFrame
        title={finding.headline}
        titleAs="h2"
        titleClassName="sb-lead-title"
        titleSupport={finding.method}
        caption={dekParts.join(' ')}
        controls={controls}
        legend={legend}
        source={sourceLine}
        className="sb-lead-frame"
      >
        <div ref={widthRef} className="sb-lead-body">
          {timelinePending && !scopedTimeline ? (
            <div className="sb-lead-skeleton" role="status" aria-label={`Loading ${card.title} chart`}>
              <span className="sb-lead-skeleton-text">Loading yearly meeting shares for {card.title}…</span>
            </div>
          ) : timelineError && !scopedTimeline ? (
            <div className="sb-lead-empty" role="status">
              <p className="sb-lead-empty-note">The yearly chart for {card.title} could not be loaded right now.</p>
              <button type="button" className="sb-secondary-btn" onClick={onRetryTimeline}>
                Try again
              </button>
            </div>
          ) : !trend.hasComparableTrend ? (
            <div className="sb-lead-under" data-testid="lead-under-threshold">
              <div className="sb-lead-under-count">
                {totalMeetings != null ? fmt(totalMeetings) : '—'}{' '}
                <span>{totalMeetings === 1 ? 'meeting' : 'meetings'} on record</span>
              </div>
              <p className="sb-lead-under-note">
                Not enough meetings to compare yet — share trends require at least {SHARE_MIN_RECORDED} recorded meetings
                and {SHARE_MIN_TOPIC} meetings on {card.title.toLowerCase()} in two or more years.
              </p>
            </div>
          ) : (
            <>
              {activePoint && (
                <div className="sb-lead-readout" aria-live="polite">
                  <span className="sb-readout-year">{activePoint.year}</span>
                  <strong className="sb-readout-pct">{formatSharePct(activePoint.share)}</strong>
                  <span className="sb-readout-detail">
                    of recorded meetings ({fmt(activePoint.meetings)} of {fmt(activePoint.recorded)})
                    {activePoint.thin ? ' · thin coverage' : ''}
                  </span>
                </div>
              )}

              <svg
                className="sb-lead-svg"
                viewBox={`0 0 ${svgW} ${svgH}`}
                role="img"
                aria-label={`Line chart of ${card.title} share of recorded meetings in ${placeLabel} from ${trend.first!.year} to ${trend.latest!.year}`}
                onMouseLeave={() => setActiveYear(null)}
              >
                <defs>
                  <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={SERIES_COLOR} stopOpacity={0.16} />
                    <stop offset="100%" stopColor={SERIES_COLOR} stopOpacity={0.01} />
                  </linearGradient>
                </defs>

                {/* Horizontal gridlines */}
                {yTicks.map((t) => {
                  const y = yOf(t / 100)
                  return (
                    <g key={t}>
                      <line
                        x1={padL}
                        x2={svgW - padR}
                        y1={y}
                        y2={y}
                        stroke={t === 0 ? 'var(--ink)' : 'var(--rule)'}
                        strokeWidth={t === 0 ? 1.25 : 1}
                        strokeDasharray={t === 0 ? undefined : '2 3'}
                      />
                      <text className="sb-axis-text" x={padL - 8} y={y + 3.5} textAnchor="end">
                        {formatAxisPct(t)}
                      </text>
                    </g>
                  )
                })}

                {/* X-axis year ticks */}
                {xTicks.map((yr) => (
                  <text key={yr} className="sb-axis-text" x={xOf(yr)} y={svgH - 8} textAnchor="middle">
                    {yr}
                  </text>
                ))}

                {/* Area fills and lines per contiguous run (never bridging excluded gap years) */}
                {trend.runs.map((run, ri) => {
                  if (run.length === 1) return null
                  const lineD = run
                    .map((p, i) => `${i === 0 ? 'M' : 'L'}${xOf(p.yearNum).toFixed(1)},${yOf(p.share).toFixed(1)}`)
                    .join(' ')
                  const baseY = yOf(0).toFixed(1)
                  const firstX = xOf(run[0]!.yearNum).toFixed(1)
                  const lastX = xOf(run[run.length - 1]!.yearNum).toFixed(1)
                  const areaD = `${lineD} L${lastX},${baseY} L${firstX},${baseY} Z`
                  return (
                    <g key={ri}>
                      <path d={areaD} fill={`url(#${gradId})`} />
                      <path
                        d={lineD}
                        fill="none"
                        stroke={SERIES_COLOR}
                        strokeWidth={2.5}
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    </g>
                  )
                })}

                {/* Direct data labels for latest and peak */}
                {trend.latest && (
                  <text
                    className="sb-point-label"
                    x={latestX}
                    y={Math.max(14, latestY)}
                    textAnchor="end"
                  >
                    {formatSharePct(trend.latest.share)}
                  </text>
                )}
                {showPeakLabel && trend.peak && (
                  <text
                    className="sb-point-label is-peak"
                    x={xOf(trend.peak.yearNum)}
                    y={Math.max(14, yOf(trend.peak.share) - 10)}
                    textAnchor="middle"
                  >
                    {formatSharePct(trend.peak.share)}
                  </text>
                )}

                {/* Interactive points */}
                {trend.comparableYears.map((p) => {
                  const cx = xOf(p.yearNum)
                  const cy = yOf(p.share)
                  const isActive = activePoint?.year === p.year
                  return (
                    <g
                      key={p.year}
                      className="sb-lead-pt"
                      tabIndex={0}
                      role="button"
                      aria-label={`${p.year}: ${formatSharePct(p.share)} of recorded meetings (${fmt(p.meetings)} of ${fmt(p.recorded)})`}
                      onMouseEnter={() => setActiveYear(p.year)}
                      onFocus={() => setActiveYear(p.year)}
                      onClick={() => setActiveYear(p.year)}
                    >
                      <circle cx={cx} cy={cy} r={14} fill="transparent" />
                      {isActive && (
                        <line
                          x1={cx}
                          x2={cx}
                          y1={cy}
                          y2={yOf(0)}
                          stroke={SERIES_COLOR}
                          strokeOpacity={0.28}
                          strokeDasharray="2 2"
                        />
                      )}
                      <circle
                        cx={cx}
                        cy={cy}
                        r={isActive ? 5.5 : 4}
                        fill={p.thin ? 'var(--paper-raised)' : SERIES_COLOR}
                        stroke={p.thin ? SERIES_COLOR : 'var(--paper-raised)'}
                        strokeWidth={p.thin ? 2 : 1.75}
                      />
                    </g>
                  )
                })}
              </svg>
            </>
          )}
        </div>
      </ChartFrame>
    </section>
  )
}
