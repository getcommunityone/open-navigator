import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { TONE_COLOR } from '../chart/toneColors'
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent, type MouseEvent } from 'react'
import { createPortal } from 'react-dom'
import { isRecordDot, type DotsSpec } from '../../utils/stanceGame'
import { HOUSE_STYLE } from '../../utils/houseTheme'
import { groupColor } from '../../utils/groupColor'
import { GROUP_COLORS } from '../../utils/houseTheme'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { availableGroupings, groupRecords, layoutMatrix, matrixHeightAt, overlayContentFor, sideLabelsFor, type GroupingKey, type MatrixRecord, type OverlayPick } from '../../utils/unitMatrix'
import { DataTable } from '../matrix/SectionShell'
import { Tooltip, useTooltip } from '../matrix/Tooltip'
import { youtubeThumbnail } from '../../lib/youtubeThumbnail'
import { staggerDelayMs } from '../../utils/folioMotion'
import { pointerInViewBox, tapOutcome } from '../../utils/siteTimeline'
import { pickCardCorner } from './countyCardCorner'
import RecordOverlay, { type OverlayContent } from './RecordOverlay'
import { useChartReveal } from './useChartReveal'
import MeetingVideoModal, { type MeetingVideo } from './MeetingVideoModal'
import { useChartWidth } from './useChartWidth'
import { shouldSlide } from './chartSettle'
import { registerFitHeight } from './chartFitHeight'
import './storyCharts.css'
import { topicPositions } from '../../utils/topicPositions'

/** What a chart's own grouping is called on its toggle. */
const NATIVE_NAMES: Record<string, string> = {
  'job-claims': 'By phase',
  'agenda-items': 'Upcoming or past',
  decisions: 'On a data center or not',
  sites: 'By status',
  projects: 'By status',
  'community-events': 'By kind',
  positions: 'By stance',
}

/** How long a regrouping's slide runs, with its stagger (the transform duration in storyCharts.css plus the longest delay). */
const GLIDE_MS = 1200

const fmt = (n: number) => n.toLocaleString('en-US')

/** A tap counts every square whose centre is within this many screen pixels (a 24px target, #1699, #1700). */
const HIT_RADIUS_PX = 12

/** A finger or a pen: its tap is placed by proximity, because a square is smaller than a fingertip. */
const isFinger = (t: string | null | undefined): boolean => t === 'touch' || t === 'pen'

interface Props {
  spec: DotsSpec
  chartKey: string
  /** National scope groups places by state; a state scope groups them by town. */
  placeGrain: 'state' | 'town'
  /** Used for ids (data table). */
  idBase: string
  scopeLabel: string
}

/**
 * Unit matrix (#1140, the reference's §4.1): one square per real record, regrouped by a toggle into labelled blocks
 * "Name · N (x%)". Squares keep their identity across groupings and slide to their new place (no motion with
 * prefers-reduced-motion). Arrow keys move between squares; a meeting square plays its recording, any other opens its source.
 */
const DC_SIDE_LABELS = sideLabelsFor(topicPositions('data-centers'))

export default function UnitMatrixChart({ spec, chartKey, placeGrain, idBase, scopeLabel }: Props) {
  const { ref, width, sync } = useChartWidth<HTMLDivElement>()
  const svgRef = useRef<SVGSVGElement | null>(null)
  const { bind, tip, hide } = useTooltip()
  const [rove, setRove] = useState(0)
  // Squares fade in on a diagonal wave once the chart scrolls into view (#1228, the reference's §4.1); a new scope replays it.
  const { ref: revealRef, revealed, reduced } = useChartReveal<SVGSVGElement>(`${chartKey}|${scopeLabel}`)
  const [tableOpen, setTableOpen] = useState(false)
  const [playing, setPlaying] = useState<MeetingVideo | null>(null)
  const [hoveredGroup, setHoveredGroup] = useState<string | null>(null)
  const [pinnedGroup, setPinnedGroup] = useState<string | null>(null)
  const playingFrom = useRef<number | null>(null)
  /** The record or the chooser open over the chart (#1700): one square's index, or the indexes a tap landed on. */
  const [shown, setShown] = useState<OverlayPick | null>(null)
  /** Where the tapped square is, in SVG units, so the overlay sits in the corner farthest from it. */
  const [anchor, setAnchor] = useState<{ x: number; y: number } | null>(null)
  const openerIdx = useRef<number | null>(null)
  const overlayHead = useRef<HTMLElement>(null)

  const records = useMemo(
    () => spec.groups.flatMap((g) => g.dots.map((d) => ({ d, nativeKey: g.key, group: g.label, facets: d.facets }))),
    [spec],
  )
  // A narrower scope can leave fewer squares than the roving index: keep one square tabbable.
  useEffect(() => setRove((r) => Math.min(r, Math.max(0, records.length - 1))), [records.length])
  const native = useMemo(() => spec.groups.map((g) => ({ key: g.key, label: g.label })), [spec])
  const nativeName = NATIVE_NAMES[chartKey]
  const options = useMemo(
    () => availableGroupings(records as MatrixRecord[], Boolean(nativeName) && spec.groups.length > 1, placeGrain),
    [records, nativeName, spec.groups.length, placeGrain],
  )
  const [grouping, setGrouping] = useState<GroupingKey>(() => (options.includes('native') ? 'native' : options.includes('year') ? 'year' : 'all'))
  const active = options.includes(grouping) ? grouping : 'all'

  const groups = useMemo(
    () =>
      groupRecords(records as MatrixRecord[], active, {
        placeGrain,
        native,
        placeLabel: placeGrain === 'state' ? (k) => STATE_CODE_TO_NAME[k] ?? k : undefined,
        // The matrix is the data center story's (#1140): its sides in that topic's words (#1200).
        sideLabels: DC_SIDE_LABELS,
      }),
    [records, active, placeGrain, native],
  )
  const layout = useMemo(() => layoutMatrix(records.length, groups, width, active), [records.length, groups, width, active])
  // The phone fit asks how tall this chart will be at a width it has not been drawn at yet (#1731): the drawing is a frame
  // behind its box, so the fit would otherwise choose its zoom from the old drawing and correct itself afterwards.
  useLayoutEffect(
    () => registerFitHeight(svgRef.current, svgRef.current?.parentElement ?? null, (w) => matrixHeightAt(records.length, groups, active, w), sync),
    [records.length, groups, active, sync],
  )
  // The squares glide only for a change of grouping (#1731). The grouping and width of the last committed draw are kept in
  // refs written after commit (so a strict-mode double render reads the same values). A glide that has started is kept by
  // any re-render inside its length (a hover), so it is not cut short. There is no timer: the `is-gliding` class stays on
  // until the next render after that, which is harmless, because a render for a change of width computes no glide and
  // takes the class off in the same pass. A change of width places at once.
  const drawn = useRef<{ grouping: string | null; width: number | null; glideUntil: number }>({ grouping: null, width: null, glideUntil: 0 })
  const regroup = shouldSlide({ prevGrouping: drawn.current.grouping, grouping: active, prevWidth: drawn.current.width, width: layout.width })
  const glide = regroup || (drawn.current.grouping === active && drawn.current.width === layout.width && Date.now() < drawn.current.glideUntil)
  useLayoutEffect(() => {
    drawn.current = { grouping: active, width: layout.width, glideUntil: regroup ? Date.now() + GLIDE_MS : glide ? drawn.current.glideUntil : 0 }
  })
  const groupOf = useMemo(() => {
    const m = new Array<number>(records.length)
    groups.forEach((g, gi) => g.members.forEach((i) => (m[i] = gi)))
    return m
  }, [groups, records.length])

  const svgRefs = useCallback(
    (node: SVGSVGElement | null) => {
      svgRef.current = node
      revealRef(node)
    },
    [revealRef],
  )

  // A new scope, data or grouping moves the squares: the open record would point at the wrong one.
  useEffect(() => setShown(null), [spec, active])
  // The record or chooser takes focus when it opens.
  useEffect(() => {
    if (shown) overlayHead.current?.focus({ preventScroll: true })
  }, [shown])
  const centre = useCallback((i: number) => {
    const sq = layout.squares[i]!
    return { x: sq.x + sq.size / 2, y: sq.y + sq.size / 2 }
  }, [layout])
  const openRecord = (i: number, from: number | null = i) => {
    setAnchor(centre(i))
    openerIdx.current = from
    setShown({ kind: 'one', i })
  }
  /**
   * The pointer that pressed last (#1700). A tap is told from a mouse click by its press, not by its click: Safari's
   * engine reports a finger's click as a mouse click, while every engine reports the press as `touch`.
   */
  const downType = useRef<string | null>(null)
  const isTouchLike = (e: { nativeEvent: Event }): boolean => isFinger(downType.current ?? (e.nativeEvent as PointerEvent).pointerType)
  /** Close the record or chooser. From the record itself (Close, Escape) focus returns to the square that opened it, never scrolling. */
  const closeOverlay = (returnFocus = true) => {
    setShown(null)
    const from = openerIdx.current
    if (returnFocus && from != null) svgRef.current?.querySelector<SVGElement>(`[data-sq="${from}"]`)?.focus({ preventScroll: true })
  }
  /**
   * A tap by finger or pen anywhere on the chart (#1700): `tapOutcome` over the squares' centres decides, as on the Over
   * time map. It listens on the whole svg, not the squares, which are smaller than a fingertip. A mouse click keeps exact
   * targeting (the square's own onClick); a click on empty chart only closes an open record.
   */
  const onSvgClick = (e: MouseEvent<SVGSVGElement>) => {
    // This handler runs after the square's own (the click bubbles here), so the press is forgotten here, once.
    const finger = isTouchLike(e)
    downType.current = null
    if (!recordChart) return
    const target = (e.target as Element).closest?.('[data-sq]')?.getAttribute('data-sq') ?? null
    if (!finger) {
      if (target == null && shown) closeOverlay(false)
      return
    }
    hide()
    const at = pointerInViewBox(e.clientX, e.clientY, e.currentTarget.getBoundingClientRect(), [0, 0, layout.width, layout.height])
    const points = records.map((_, i) => ({ i, ...centre(i) }))
    // `detail` is the click count: 0 means no pointer made this click (a screen reader's "activate").
    const out = tapOutcome(points, at, HIT_RADIUS_PX, at?.scale ?? 0, (p) => String(p.i), target, e.detail === 0)
    if (out.kind === 'none') {
      if (shown) closeOverlay(false)
    } else if (out.kind === 'one') openRecord(out.site.i)
    else {
      openerIdx.current = out.sites[0]!.i
      setAnchor(at ? { x: at.x, y: at.y } : null)
      setShown({ kind: 'many', ids: out.sites.map((p) => p.i) })
    }
  }

  const closeVideo = useCallback(() => {
    const from = playingFrom.current
    playingFrom.current = null
    setPlaying(null)
    if (from != null) requestAnimationFrame(() => svgRef.current?.querySelector<SVGElement>(`[data-sq="${from}"]`)?.focus())
  }, [])

  // Arrow keys walk the squares in the current grouping's reading order.
  const order = useMemo(() => groups.flatMap((g) => g.members), [groups])
  const onKey = (e: KeyboardEvent) => {
    const pos = order.indexOf(rove)
    const step = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0
    const to = e.key === 'Home' ? 0 : e.key === 'End' ? order.length - 1 : step ? Math.min(order.length - 1, Math.max(0, pos + step)) : null
    if (to == null || to < 0) return
    e.preventDefault()
    e.stopPropagation()
    const idx = order[to]!
    setRove(idx)
    svgRef.current?.querySelector<SVGElement>(`[data-sq="${idx}"]`)?.focus()
  }

  // Places are told apart by their block labels, so one colour; the chart's own groups keep the house palette. Years get
  // one colour each (#1709) while there are few enough for the palette, so 2025 and 2026 do not read as one group.
  const yearsApart = active === 'year' && groups.length <= GROUP_COLORS.length
  const colour = (gi: number, tone?: string, key?: string, label?: string) =>
    tone ? undefined : active === 'all' ? 'var(--ink-3)' : active === 'native' ? groupColor(key, gi, label) : yearsApart ? GROUP_COLORS[gi]! : 'var(--series, #36489F)'
  const groupingName = (k: GroupingKey) =>
    k === 'all' ? 'All' : k === 'native' ? nativeName : k === 'year' ? 'By year' : k === 'place' ? (placeGrain === 'town' ? 'By town' : 'By state') : k === 'outcome' ? 'By outcome (AI reading)' : 'By who spoke (AI reading)'
  const aiGrouping = active === 'outcome' || active === 'side'
  const spotlightRaw = hoveredGroup ?? pinnedGroup
  const spotlight = spotlightRaw && groups.some((g) => g.key === spotlightRaw) ? spotlightRaw : null
  const capped = spec.grandTotal != null ? spec.drawn < spec.grandTotal : /Showing/.test(spec.note ?? '')
  const hasVideo = records.some((r) => r.d.video)
  /** Every square is a record dot: the touch path (one handler on the svg) applies, and the hint says a record opens. */
  const recordChart = records.length > 0 && records.every((r) => isRecordDot(r.d))

  // Title and key (#1409): the largest group as the takeaway when it is clear, every group's colour in the key.
  const top = [...groups].sort((a, b) => b.count - a.count)[0]
  const unitWord = `${spec.unit}${records.length === 1 ? '' : 's'}`
  const frameTitle =
    active !== 'all' && top && records.length >= 5 && top.pct >= 40 && groups.length > 1
      ? `${spec.title}: ${top.label} is the largest group, ${Math.round(top.pct)}% of ${fmt(records.length)} ${unitWord}`
      : `${spec.title}: ${fmt(records.length)} ${unitWord}, ${scopeLabel}`
  const legend: LegendItem[] =
    active === 'all'
      ? [{ key: 'all', label: `One square per ${spec.unit}`, color: 'var(--ink-3)' }]
      : groups.map((g, gi) => ({
          key: g.key,
          label: `${g.label} (${fmt(g.count)})`,
          color: g.tone ? TONE_COLOR[g.tone] : g.key === 'none' ? 'var(--paper-raised)' : colour(gi, g.tone, g.key, g.label),
        }))

  // What the open overlay says (null while it points at a square that is no longer drawn).
  const overlay: OverlayContent | null = overlayContentFor(shown, records, spec.unit)

  return (
    <div className="sc-block">
      {options.length > 1 && (
        <div className="sc-controls">
          <div className="folio-seg" role="group" aria-label="Group the squares">
            {options.map((k) => (
              <button key={k} type="button" aria-pressed={k === active} onClick={() => setGrouping(k)}>
                {groupingName(k)}
              </button>
            ))}
          </div>
        </div>
      )}
      <ChartFrame title={frameTitle} legend={legend} caption={`One square per ${spec.unit}, grouped ${groupingName(active).toLowerCase()}.`}>
      <div className="sc-record-box">
      <div ref={ref} data-keys-own onKeyDown={onKey}>
        <svg
          ref={svgRefs}
          className={`sc-svg sc-matrix${revealed ? ' is-revealed' : ''}${glide ? ' is-gliding' : ''}`}
          viewBox={`0 0 ${layout.width} ${layout.height}`}
          role="group"
          onClick={onSvgClick}
          onPointerDown={(e) => {
            downType.current = e.pointerType
          }}
          onPointerCancel={() => {
            downType.current = null
          }}
          aria-label={`${spec.title}, ${scopeLabel}: one square per ${spec.unit}, ${groupingName(active)}`}
        >
          {layout.labels.map((l) => (
            <text
              key={l.key}
              className="sc-label sc-label-btn"
              x={l.x}
              y={l.y}
              role="button"
              tabIndex={0}
              aria-pressed={pinnedGroup === l.key}
              style={spotlight && spotlight !== l.key ? { opacity: 0.45 } : undefined}
              onMouseEnter={() => setHoveredGroup(l.key)}
              onMouseLeave={() => setHoveredGroup((c) => (c === l.key ? null : c))}
              onFocus={() => setHoveredGroup(l.key)}
              onBlur={() => setHoveredGroup((c) => (c === l.key ? null : c))}
              onClick={() => setPinnedGroup((c) => (c === l.key ? null : l.key))}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  setPinnedGroup((c) => (c === l.key ? null : l.key))
                }
              }}
            >
              {l.text}
            </text>
          ))}
          {records.map((r, i) => {
            const s = layout.squares[i]!
            const gi = groupOf[i] ?? 0
            const g = groups[gi]
            const dimmed = Boolean(spotlight && g?.key !== spotlight)
            const sub = [r.d.place, r.d.date].filter(Boolean).join(' · ') || undefined
            const b = bind({
              cat: g ? g.label : r.group,
              val: r.d.title,
              // Who supported and opposed a decision, and its vote (#1320), after where and when.
              sub: [sub, ...(r.d.detail ?? [])].filter(Boolean).join(' · ') || undefined,
              thumb: r.d.video ? youtubeThumbnail(r.d.video.videoId, 'mqdefault') ?? undefined : undefined,
            })
            const label = `${r.d.title}${sub ? `, ${sub}` : ''}${g && active !== 'all' ? `, ${g.label}` : ''}${r.d.video ? ' (plays the recording)' : isRecordDot(r.d) ? ' (opens its record)' : r.d.url ? ' (opens the source)' : ''}`
            const open = (e: MouseEvent | KeyboardEvent) => {
              if (r.d.video) {
                if ('metaKey' in e && (e.metaKey || e.ctrlKey)) return
                e.preventDefault()
                hide()
                playingFrom.current = i
                setPlaying({ ...r.d.video, title: r.d.title, sub, url: r.d.url, quote: r.d.quote ?? null, place: r.d.place, date: r.d.date, speakerName: r.d.speakerName ?? null, role: r.d.role ?? null, stanceNote: r.d.stanceNote ?? null })
              } else if (recordChart && isRecordDot(r.d)) {
                // A finger's tap is placed by proximity on the svg's own handler (it bubbles there); this is the mouse, the keys and a screen reader.
                if ('nativeEvent' in e && isTouchLike(e) && e.detail !== 0) return
                e.preventDefault()
                hide()
                openRecord(i)
              } else if (r.d.url) {
                window.open(r.d.url, '_blank', 'noopener,noreferrer')
              }
            }
            // .sc-sq transitions transform, fill, opacity. A regrouping flies the squares in reading order (up to ~0.5 s);
            // the entrance fades them in on the diagonal wave, top-left first, like the reference's first draw.
            const fly = reduced ? 0 : Math.min(500, Math.round((i / Math.max(1, records.length)) * 480))
            const wave = reduced ? 0 : Math.round(staggerDelayMs(s.x, s.y, layout.width + layout.height))
            return (
              <rect
                key={r.d.id + i}
                data-box=""
                data-group={g?.key ?? ''}
                data-sq={i}
                className={`sc-sq${g?.tone ? ` sc-tone-${g.tone}` : g?.key === 'none' && active !== 'all' ? ' sc-tone-none' : ''}`}
                width={s.size}
                height={s.size}
                // Placed by a percentage of the square's own box, never a CSS pixel length (#1727): under the phone layout's
                // CSS zoom Safari's engine shrinks a pixel offset twice and the squares land on each other. A percentage is
                // not a length, so no engine zooms it, and `transform` still transitions, so a regrouping slides the squares.
                style={{
                  transformBox: 'fill-box',
                  // A square the layout has no room for has no size: it stays at the origin, drawn as nothing.
                  transform: s.size > 0 ? `translate(${(s.x / s.size) * 100}%, ${(s.y / s.size) * 100}%)` : undefined,
                  // Delays order: transform, fill, opacity. Only a gliding regroup waits its turn; a change of width places at once.
                  transitionDelay: glide ? `${fly}ms, ${fly}ms, ${wave}ms` : `0ms, 0ms, ${wave}ms`,
                  fill: dimmed ? 'var(--neutral-data)' : g?.key === 'none' && active !== 'all' ? undefined : g?.tone ? TONE_COLOR[g.tone] : colour(gi, g?.tone, g?.key, g?.label),
                  opacity: dimmed ? 0.3 : undefined,
                }}
                tabIndex={i === rove ? 0 : -1}
                role="img"
                aria-label={label}
                {...b}
                onFocus={(e) => {
                  setRove(i)
                  b.onFocus(e)
                }}
                onClick={open}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') open(e)
                }}
              />
            )
          })}
        </svg>
      </div>
      {shown && overlay && (
        <RecordOverlay
          content={overlay}
          corner={pickCardCorner(anchor ? anchor.x / layout.width : 0.5, anchor ? anchor.y / layout.height : 0.5)}
          headRef={overlayHead}
          onClose={() => closeOverlay()}
          onChoose={(id) => openRecord(Number(id), openerIdx.current)}
        />
      )}
      </div>
      </ChartFrame>
      {active !== 'all' && (
      <p className="sc-note">
        {`Percentages are of the ${fmt(records.length)} ${capped ? 'shown' : 'on record in this scope'}. `}
        {aiGrouping &&
          (chartKey === 'decisions'
            ? 'Outcome as written in the meeting analysis, an AI reading of the transcript, not an official record.'
            : 'An AI reading (Jev) of each meeting transcript, not an official record; "Not screened" means the meeting has no reading.')}
      </p>
      )}
      <p className="stance-note stance-hint-keys">Use the arrow keys to move between squares.</p>
      {(recordChart || records.some((r) => r.d.url)) && (
        <p className="stance-note stance-hint-touch">{recordChart ? 'Tap a square to see its record.' : hasVideo ? 'Tap a square to play the meeting.' : 'Tap a square to open it.'}</p>
      )}
      <button type="button" className="folio-btn" aria-expanded={tableOpen} aria-controls={`${idBase}-matrix-table`} onClick={() => setTableOpen((o) => !o)}>
        {tableOpen ? 'Hide data table' : 'Show data table'} {tableOpen ? '↑' : '↓'}
      </button>
      {tableOpen && (
        <DataTable
          id={`${idBase}-matrix-table`}
          caption={`Data table: ${spec.title}, ${scopeLabel}, ${groupingName(active)}`}
          spec={{
            columns: [{ label: 'Group' }, { label: 'Squares', numeric: true }, { label: 'Share', numeric: true }],
            rows: groups.map((g) => [g.label, fmt(g.count), `${g.pct.toFixed(1)}%`]),
          }}
        />
      )}
      {typeof document !== 'undefined' && createPortal(<div className="folio" style={HOUSE_STYLE}><Tooltip tip={tip} /></div>, document.body)}
      <MeetingVideoModal video={playing} onClose={closeVideo} />
    </div>
  )
}
