import { useMemo, useState, type ReactNode } from 'react'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { summaryStats } from '../../utils/storySummary'
import { HEALTH_SLUG, JOBS_SLUG, SHELTERS_SLUG, TRAFFIC_SLUG, ENTERTAINMENT_SLUG, stationKindOf } from './mapLayer'
import { useQuery } from '@tanstack/react-query'
import type { StoryData, StoryScope, StoryScreen, ScreenText, StoryStatus } from '../../utils/dataStory'
import { chartScopeLabel, contextSourceFor, positionsLoaded, statsScopeNote, storyScopeLabel, storyStats } from '../../utils/dataStory'
import type { DataCenterMeetingMentionsResponse, DataCenterPositionsResponse, DataCenterProjectsResponse, JobClaimsResponse } from '../../api/dataCenters'
import ChartPanel from './ChartPanel'
import PayrollJobsPanel from './PayrollJobsPanel'
import PositionsBlock from './PositionsBlock'
import StoryScreenFrame from './StoryScreenFrame'
import { recordFor } from '../../utils/recordNames'
import StatRow from './StatRow'
import DumbbellChart from './DumbbellChart'
import TopicCountyMap from './TopicCountyMap'
import StoryStatesMap from '../home/StoryStatesMap'
import ReadingScope from './ReadingScope'
import type { TopicReading } from '../../hooks/useTopicReading'
import SurveyMap from './SurveyMap'
import { fetchTopicStates } from '../../api/topics'
import { topicStateQuotes } from '../../utils/topicStateQuotes'
import { questionPositions, topicPositions } from '../../utils/topicPositions'
import MapSkeleton, { NATIONAL_MAP_ASPECT, useStateAspect } from './MapSkeleton'
import { COUNTIES_ALBERS_TOPO, STATES_ALBERS_TOPO, fetchTopo } from '../../lib/dotMatrix'
import MapDrillBar from './MapDrillBar'
import { useMapDrill } from '../../hooks/useMapDrill'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import MapDrill from './MapDrill'
import StoryStatement from './StoryStatement'
import type { ScreenStatement } from './useStoryStatements'
import { speakerCounts, statusLabel, tally } from '../../utils/stanceGame'
import ScreenBoxes from './ScreenBoxes'
import { useChartData } from './ChartPanel'
import { cappedLead, chartSpec, type ChartData, type ChartKey } from '../../utils/stanceGame'
import { specDisplay } from '../../utils/displayFit'
import { groupColors } from '../../utils/groupColor'
import { jobClaimsBoxes, positionsBoxes, statusBoxes, type BoxesSpec } from '../../utils/screenBoxes'
import { storyHref } from '../../utils/storyPath'

interface Props {
  screen: StoryScreen
  index: number
  text: ScreenText
  data: StoryData
  status: StoryStatus
  scope: StoryScope
  active?: boolean
  nextLabel: string | null
  onPrev?: () => void
  onNext: () => void
  /** Broaden the place: to the state (null when none is chosen) or to the whole country. */
  onBroaden: (stateCode: string | null, city: string | null) => void
  /** When the story's title may say "hates" / "loves" (#1711, `strongVerbNote(storyId)`): shown under the Overview map. */
  strongVerbNote?: string | null
  onRetry: () => void
  /** #1694: the story's one notice is offering "Try again" for every failed part, so this screen's button steps back and
   * its failed line stays quiet. */
  quietFailure?: boolean
  /** The statement this screen asks (#981): Agree / Disagree / Not sure, then where the reader sits. */
  stance?: ScreenStatement
  /** Overview only (#1134): the story's question worded for the place, and the reader's answer before reading, which the
   * retired Where screen used to show. */
  question?: string | null
  said?: string | null
  /** Overview only (#1282): the opening's subhead, basis and points, under the headline in the left column. */
  lead?: ReactNode
  /** Overview only (#1834): a block set after the figure (the "In the news" list). */
  after?: ReactNode
  /**
   * Overview only (#1708): the place the address asks for while the story is still settling on it. The map area is a skeleton
   * for it and no figure of the place the story last showed stays under the new place's address.
   */
  pending?: { label: string; stateCode: string | null } | null
  /** Overview only (#2042): the v4 readings the maps draw, with the Compare menu (`useTopicReading`), and the story's topic. */
  reading?: TopicReading
  topicId?: number
  topicSlug?: string
  /** Carries the compare choice onto a link to another place's story. */
  carryReading?: (n: URLSearchParams) => URLSearchParams
  /**
   * Overview only (#2077): the meetings the map and the headline count (the caption facts' count for this scope). The lead
   * count in the row is this, so the headline, the row and the map title are one number; null/absent keeps the older count.
   */
  readMeetings?: number | null
  /** #1292: the topic whose meetings the meetings tile opens (`meetingsDrillTopic`); null keeps the tile plain. */
  meetingsTopic?: string | null
}

/**
 * The box strip of a chart screen whose own figure is a list, a sentence or bars for a few records (#1289): the same cached
 * dataset, one box per record by its group. A screen with large bars has no strip since the grid of 100 squares went (#1770).
 */
function ChartScreenBoxes({ chartKey, scope }: { chartKey: string; scope: StoryScope }) {
  const q = useChartData(chartKey, true, scope.stateCode, scope.city)
  const spec = q.data ? chartSpec(chartKey, q.data, scope.stateName, undefined) : null
  if (!spec) return null
  const kind = specDisplay(spec).display.kind
  // Only small counts get the strip, as before the grid of 100 squares went (#1770): on a phone the strip above large bars
  // pushed the Sites and Meetings screens past the bottom bar.
  const small = specDisplay(spec).rows.reduce((n, r) => n + r.count, 0) < 20
  if (kind !== 'list' && kind !== 'sentence' && kind !== 'line' && !((kind === 'bars' || kind === 'top-bars') && small)) return null
  const place = storyScopeLabel(scope)
  const colors = groupColors(spec.groups)
  const groups = spec.groups.map((g, i) => ({ key: g.key, label: g.label, count: g.total ?? g.shown, color: colors[i]! }))
  const total = groups.reduce((n, g) => n + g.count, 0)
  // A capped list is not the count on record: "showing the newest 500 of 6,323" (#1705). The boxes draw the loaded rows only.
  const capped = cappedLead(total, spec.onRecord, `${spec.unit}s`)
  return (
    <ScreenBoxes
      spec={{ title: total > 0 ? `${place}: ${capped ?? `${total.toLocaleString('en-US')} ${total === 1 ? spec.unit : `${spec.unit}s`} on record`}` : `No ${spec.unit}s on record in ${place}`, unit: `${spec.unit}s`, groups }}
    />
  )
}

/** One screen of the record: the short word, the headline, one line of context and the chart (or counts) beside it. */
export default function StoryScreenView(p: Props) {
  const { screen, text, scope } = p
  const phone = useMediaQuery('(max-width: 767px)')
  const [mapOpen, setMapOpen] = useState(false)
  /** The page's copy of a chart's dataset (#1756): the headline reads it, so the panel draws it too. Absent when the page doesn't load that chart. */
  const pageChart = (key: string) => {
    const status = p.status[key as ChartKey]
    return status ? { data: (p.data[key as ChartKey] ?? undefined) as ChartData | undefined, status } : undefined
  }

  const broaden = (
    <div className="stance-broaden">
      {text.failed && !p.quietFailure && (
        <button type="button" className="folio-btn" onClick={p.onRetry}>
          Try again
        </button>
      )}
      {text.empty && scope.city && scope.stateName && (
        <button type="button" className="folio-btn" onClick={() => p.onBroaden(scope.stateCode ?? null, null)}>
          Show all of {scope.stateName}
        </button>
      )}
      {text.empty && scope.stateName && (
        <button type="button" className="folio-btn" onClick={() => p.onBroaden(null, null)}>
          Show national data
        </button>
      )}
    </div>
  )

  const pending = screen.kind === 'overview' ? (p.pending ?? null) : null
  const stats = screen.kind === 'overview' && !pending ? storyStats(p.data, scope, p.status, p.readMeetings) : []
  // The Overview map (#970) needs the per-state counts; an older API without them keeps the dot chart.
  const mentions = p.data['meeting-mentions'] as DataCenterMeetingMentionsResponse | null | undefined
  const byState = mentions?.counts?.by_state
  const byPlace = mentions?.counts?.by_place
  // The national map (#2042): the v4 readings of the story's topic, as on every topic story. Its per-state counts and hover quotes
  // come from the same topic routes (`/api/topics/{id}/states`), so the map's title, boxes and cards read one source. A story
  // without a `reading` (none today) keeps no map.
  const topicId = p.topicId ?? 0
  const topicSubject = p.topicSlug ? (p.topicSlug.replace(/-/g, ' ')) : 'data centers'
  // #2960: the per-state counts come first and alone (no passages), so the map draws without waiting for the quotes.
  const nationalCounts = useQuery({
    queryKey: ['topic-story', topicId, 'states', 0],
    queryFn: () => fetchTopicStates(topicId, { quotes_per_state: 0 }),
    enabled: screen.kind === 'overview' && topicId > 0,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const national = useQuery({
    queryKey: ['topic-story', topicId, 'states', 3],
    queryFn: () => fetchTopicStates(topicId, { quotes_per_state: 3 }),
    enabled: screen.kind === 'overview' && topicId > 0,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const quotes = useMemo(() => topicStateQuotes(national.data?.newest, p.topicSlug ?? '', topicSubject), [national.data, p.topicSlug, topicSubject])
  const reading = p.reading
  // The Overview's map and the counts beside it wait for this scope's place counts (#1328): until then one quiet box of
  // the map's size, so no other scope's map, no stray stats, and nothing jumps when the map arrives.
  const stateAspect = useStateAspect(screen.kind === 'overview' ? (pending ? pending.stateCode : scope.stateCode) : null)
  const mentionsState = p.status['meeting-mentions'] ?? 'loading'
  // The map's shapes too (the same cached queries the maps use), so the counts below never show before the map does.
  const isOverview = screen.kind === 'overview'
  const shapes = useQuery({
    queryKey: scope.stateCode ? ['us-atlas-counties-albers'] : ['us-atlas-states-albers'],
    queryFn: () => fetchTopo(scope.stateCode ? COUNTIES_ALBERS_TOPO : STATES_ALBERS_TOPO),
    enabled: isOverview,
    staleTime: 1000 * 60 * 60,
  })
  const overviewMapLoading =
    Boolean(pending) ||
    mentionsState === 'loading' ||
    (mentionsState === 'ready' && (scope.stateCode ? byPlace == null : byState == null)) ||
    (isOverview && shapes.isPending) ||
    // The map's colors come from the v4 readings (#2042). Until that request has answered or failed, the map is not drawn: with
    // no readings yet it would be drawn in grey and then recolored (#1801).
    (isOverview && (nationalCounts.isPending || reading?.loading === true))
  const jobsData = p.data['job-claims'] as JobClaimsResponse | null | undefined
  // Phones (#1337): the Overview opens as a one-glance summary (real facts, a map thumbnail); the full map is one tap on.
  const summary = phone && screen.kind === 'overview' && !text.empty && !text.failed && stats.length > 0 && !mapOpen
  const facts = summary ? summaryStats(stats, p.data.positions as DataCenterPositionsResponse | null | undefined, scope) : []
  const noClaims = (jobsData?.totals?.construction ?? 0) + (jobsData?.totals?.operations ?? 0) === 0

  // The screen's own box strip (#1415), from the data its chart already loaded; the other chart screens draw theirs in the chart.
  const place = storyScopeLabel(scope)
  let boxSpec: BoxesSpec | null = null
  if (screen.chart === 'positions') {
    const pos = p.data.positions as DataCenterPositionsResponse | null | undefined
    boxSpec = pos?.available ? positionsBoxes(pos.totals, place) : null
  } else if (screen.chart === 'projects') {
    const pr = p.data.projects as DataCenterProjectsResponse | null | undefined
    boxSpec = pr ? statusBoxes(tally(pr.items ?? [], (x) => statusLabel(x.status)), 'projects', place) : null
  } else if (screen.chart === 'job-claims') {
    boxSpec = jobClaimsBoxes(jobsData?.totals, place)
  }

  // The map drills on its own (#2304): `map_state` is the state the map shows; the story keeps its scope, and that state's
  // story is a separate link (MapDrillBar).
  const mapDrill = useMapDrill()
  const mapState = mapDrill.state ?? scope.stateCode ?? null
  const mapOnly = mapDrill.state != null && mapDrill.state !== scope.stateCode
  const stateStoryHref = (code: string) => storyHref(p.topicSlug ?? 'data-centers', null, p.carryReading ? p.carryReading(new URLSearchParams({ state: code, screen: 'overview' })) : new URLSearchParams({ state: code, screen: 'overview' }))
  const statesMap = () => (
    <StoryStatesMap
      onMapState={mapDrill.open}
      siteLayer={(p.topicSlug ?? 'data-centers') === 'data-centers'}
      shelterLayer={p.topicSlug === SHELTERS_SLUG}
      jobLayer={p.topicSlug === JOBS_SLUG}
      healthLayer={p.topicSlug === HEALTH_SLUG}
      crashLayer={p.topicSlug === TRAFFIC_SLUG}
      venueLayer={p.topicSlug === ENTERTAINMENT_SLUG}
      stationKind={stationKindOf(p.topicSlug)}
      byState={nationalCounts.data?.states ?? national.data?.states}
      quotes={quotes}
      highlight={scope.stateCode ?? null}
      zoom={scope.stateCode ? { stateCode: scope.stateCode } : null}
      officialsTotal={null}
      href={stateStoryHref}
      subject={topicSubject.replace(/s$/, '').replace(/^/, 'a ')}
      stance={reading?.stance}
      positionReading={reading?.positionReading ?? null}
      compareControl={reading?.compareControl ?? null}
      survey={reading?.survey ?? null}
      readingNotes={reading?.readingNotes ?? null}
      stanceLoading={reading?.loading ?? false}
      stanceUnit="meetings"
      positions={reading?.chosenQuestion ? questionPositions(topicPositions(p.topicSlug), reading.chosenQuestion) : topicPositions(p.topicSlug)}
      strongVerbNote={null}
    />
  )

  return (
    <StoryScreenFrame
      boxes={boxSpec ? <ScreenBoxes spec={boxSpec} /> : screen.kind === 'chart' && screen.chart && !['positions', 'projects', 'job-claims'].includes(screen.chart) ? <ChartScreenBoxes chartKey={String(screen.chart)} scope={scope} /> : null}
      id={screen.id}
      index={p.index}
      active={p.active}
      eyebrow={screen.eyebrow}
      record={recordFor(screen.id, scope)}
      kicker={screen.kicker ? `${screen.kicker} · source: ${contextSourceFor(screen.chart)}` : undefined}
      headline={text.headline}
      headlineLoading={text.loading === true}
      context={summary ? '' : text.context}
      glance={summary}
      nextLabel={p.nextLabel}
      onNext={p.onNext}
      onPrev={p.onPrev}
      right={
        <>
          {screen.chart === 'positions' ? (
            // While the table is not loaded the screen's own line says so; the figure is left out, not repeated.
            (p.status.positions ?? 'loading') !== 'loading' && !positionsLoaded(p.data.positions as DataCenterPositionsResponse | null | undefined) ? null : (
            <PositionsBlock
              data={p.data.positions as DataCenterPositionsResponse | null | undefined}
              status={p.status.positions ?? 'loading'}
              scope={scope}
              labelledBy={`story-h-${screen.id}`}
              quotes
            />
            )
          ) : screen.kind === 'overview' ? (
            // Narrowing to a state, its boxes re-form into the county map; broadening plays it back (#1195). The wrapper stays
            // mounted while the new scope's counts load, so the transition can wait for the county map.
            <div
              className={summary ? 'story-summary-thumb' : undefined}
              data-testid={summary ? 'story-summary-map' : undefined}
              onClick={summary ? (e) => { if ((e.target as HTMLElement).closest('.stance-map-title')) setMapOpen(true) } : undefined}
            >
            {phone && mapOpen && (
              <button type="button" className="folio-link-btn story-summary-back" onClick={() => setMapOpen(false)}>
                ← Summary
              </button>
            )}
            <div className={summary ? 'story-summary-thumb-map' : undefined}>
            <MapDrill stateCode={scope.stateCode ?? null}>
              {(drill) =>
                overviewMapLoading ? (
                  <MapSkeleton
                    fit={Boolean(pending ? pending.stateCode : scope.stateCode)}
                    aspect={(pending ? pending.stateCode : scope.stateCode) ? stateAspect : NATIONAL_MAP_ASPECT}
                    stateCode={(pending ? pending.stateCode : scope.stateCode) ?? null}
                    label={pending || scope.stateCode ? `Loading the map of ${pending ? pending.label : storyScopeLabel(scope)}` : undefined}
                  />
                ) : stats.length > 0 ? (
                  // The map, its caption and the counts arrive together, in one short fade (#1328).
                  <div className="map-fade-in">
                    {reading?.v4 && <ReadingScope status={reading.statusLine} />}
                    {stats.some((s) => s.key === 'meetings') && topicId > 0 && reading && !nationalCounts.isError ? (
                      mapState ? (
                        // At state scope, the state's counties (#1039) from the v4 place readings (#2042); the state outline when
                        // none of its meetings can be placed. #2304: also when only the map was drilled, with the story a link.
                        <>
                        {mapOnly && <MapDrillBar stateCode={mapState} onCountry={() => mapDrill.open(null)} storyHref={stateStoryHref(mapState)} />}
                        {reading.survey ? (
                          <SurveyMap data={reading.survey} stateCode={mapState} controls={reading.compareControl} labelledBy={`story-h-${screen.id}`} />
                        ) : (
                        <TopicCountyMap
                          topicId={topicId}
                          topicSlug={p.topicSlug}
                          side={reading.side}
                          compare={reading.compare}
                          neutral={reading.choice.neutral}
                          compareControl={reading.compareControl}
                          readingNotes={reading.readingNotes}
                          proposition={reading.propositionParam}
                          question={reading.propositionLabel}
                          stateCode={mapState}
                          scopeCity={mapOnly ? null : (scope.city ?? null)}
                          scopeLabel={mapOnly ? (STATE_CODE_TO_NAME[mapState] ?? mapState) : storyScopeLabel(scope)}
                          subject={topicSubject}
                          positions={reading?.chosenQuestion ? questionPositions(topicPositions(p.topicSlug), reading.chosenQuestion) : topicPositions(p.topicSlug)}
                          passages={mapOnly ? undefined : mentions?.items}
                          labelledBy={`story-h-${screen.id}`}
                          // #2332: choosing a state moves the map, never the story. "United States" on a scoped story widens it, as on the home cards.
                          onPickState={(code) => (code || mapOnly ? mapDrill.open(code) : drill(code, () => p.onBroaden(code, null)))}
                          onTown={mapOnly ? undefined : (city) => p.onBroaden(scope.stateCode ?? null, city)}
                          fallback={statesMap()}
                        />
                        )}
                        </>
                      ) : (
                        statesMap()
                      )
                    ) : stats.some((s) => s.key === 'meetings') && (
                      <ChartPanel
                        chartKey="meeting-mentions"
                        view="meetings"
                        round={p.index}
                        enabled
                        stateCode={scope.stateCode}
                        stateName={scope.stateName}
                        city={scope.city}
                        scopeLabel={storyScopeLabel(scope)}
                        pageData={pageChart('meeting-mentions')}
                      />
                    )}
                    {/* The rule behind the title's verb, stated where the map is read (#1711). */}
                    {!summary && p.strongVerbNote && (
                      <p className="stance-note" data-testid="strong-verb-note">
                        {p.strongVerbNote}
                      </p>
                    )}
                    {!summary && (<>
                    {/* The period dumbbell (#1192, owner: "earlier in every story"): last year against this year, by state, or
                        by town at state scope, right under the map. It compares places, so at city scope it says where to see it. */}
                    {scope.city ? (
                      <p className="stance-note">
                        The year-over-year comparison is drawn by state, or by town within a state; choose All of {scope.stateName} to see it.
                      </p>
                    ) : (
                      <DumbbellChart topic="data-centers" stateCode={scope.stateCode} scopeLabel={storyScopeLabel(scope)} subject="data centers" idBase={`story-${screen.id}`} />
                    )}
                    <StatRow stats={stats} label={`What the records cover: ${storyScopeLabel(scope)}`} roll={p.active} screenId={screen.id} scope={scope} meetingsTopic={p.meetingsTopic ?? null} />
                    <p className="stance-note">{statsScopeNote(stats, scope, p.readMeetings)}</p>
                    </>)}
                  </div>
                ) : (
                  <p className="stance-nodata" role="status">
                    {text.failed ? 'The counts could not be loaded right now.' : 'No counts available for this place.'}
                  </p>
                )
              }
            </MapDrill>
            </div>
            </div>
          ) : screen.chart === 'job-claims' && jobsData && noClaims ? (
            // No claims on record: the screen shows actual payroll jobs and where jobs are tracked instead (#1019).
            <PayrollJobsPanel data={jobsData} />
          ) : (
            <>
              <ChartPanel
                chartKey={String(screen.chart)}
                round={p.index}
                enabled
                stateCode={scope.stateCode}
                stateName={scope.stateName}
                city={scope.city}
                scopeLabel={chartScopeLabel(String(screen.chart), scope)}
                pageData={pageChart(String(screen.chart))}
              />
              {screen.chart === 'job-claims' && jobsData && <PayrollJobsPanel data={jobsData} />}
            </>
          )}
          {!summary && p.after}
        </>
      }
    >
      {summary && facts.length > 0 && (
        <ul className="story-summary" data-testid="story-summary" aria-label={`At a glance: ${storyScopeLabel(scope)}`}>
          {facts.map((f) => (
            <li key={f.label}>
              <b>{f.value}</b>
              <span>{f.label}</span>
            </li>
          ))}
        </ul>
      )}
      {!summary && p.lead}
      {!summary && (p.question || p.said) && (
        <div className="stance-qblock">
          {p.question && (
            <p className="stance-statement" data-testid="scope-question">
              {p.question}
            </p>
          )}
          {p.said && (
            <p className="stance-yours">
              You said <b>{p.said}</b>.
            </p>
          )}
        </div>
      )}
      {(text.empty || text.failed) && broaden}
      {/* Asked only when the screen has a record to react to: no statement under "No data available". */}
      {p.stance && !text.empty && !text.failed && (
        <StoryStatement
          s={p.stance}
          scope={scope}
          speakers={speakerCounts(p.data.positions as DataCenterPositionsResponse | null | undefined)}
          id={`story-q-${screen.id}`}
        />
      )}
    </StoryScreenFrame>
  )
}
