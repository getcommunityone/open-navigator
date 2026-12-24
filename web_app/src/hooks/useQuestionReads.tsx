import { useCallback, useEffect, useMemo, type ReactNode } from 'react'
import type { SetURLSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchQuestionReadings, type ReadWindow, type TopicQuestionReadings } from '../api/questionReadings'
import { fetchTopicSurveyMap, type TopicSurveyMap } from '../api/topics'
import QuestionMenu from '../components/stance/QuestionMenu'
import ReadsLayerMenu from '../components/stance/ReadsLayerMenu'
import ReadsSummary from '../components/home/ReadsSummary'
import ReadsMenus from '../components/home/ReadsMenus'
import ReadsWindowSwitch, { parseReadWindow, writeReadWindow } from '../components/home/ReadsWindowSwitch'
import { fetchWidening, widenedNote, windowLabel } from '../utils/homeWindow'
import { sidedQuestions, activeSpoke, spokeWithin, writeSpoke, nationalSidesKpi, withQuestion, parseSpoke, readsBasis, readsHeadline, readsNationalPlace, sideWordsOf, readsStance, drilledStateStance, withDrilledState, spokeQuotes, spokeStateQuotes, withSpokeControl, type SidesKpi, type SpokeSide } from '../components/home/questionReads'
import { layerOptions, layerPaint, layerStance, parseReadsLayer, spokePaint, resolveReadsLayer, writeReadsLayer, type LayerPaint, type ReadsLayer } from '../components/home/compareLayers'
import type { SideWords } from '../components/home/readingKey'
import { BOX_COLORS } from '../components/home/storyColors'
import { restrictsTopic } from '../utils/propositionColor'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'
import type { StateQuote, StateStance } from '../components/home/StoryStatesMap'

/** The URL parameter of the question the map shows: the one the topic stories already use (#2080). */
export const QUESTION_PARAM = 'proposition'

/** What the drilled state's shape map needs from the reads (#3077). */
export interface ShapeReads {
  /** The state's counties (null while loading or for another state). */
  data: TopicQuestionReadings | null
  subject: string
  /** #3346: the question's two sides in plain words (null: For / Against). */
  sideWords: SideWords | null
  /** The Question menu and the Compare menu (#3195), drawn in the map's controls. */
  menu: ReactNode
  /** #3195: the Compare layer the map draws (Public comments, Official votes, Officials vs. public; Survey is drawn apart). */
  layer: ReadsLayer
  /** #3307: the people-who-spoke filter in force (`?spoke=`), null when off or meaningless here; and how to set or clear it. */
  spoke: SpokeSide | null
  onSpoke: (next: SpokeSide | null) => void
}

export interface HomeReads {
  /** The national map's states, coloured from the reads; undefined while loading. */
  stance: StateStance[] | undefined
  loading: boolean
  /**
   * #3408: the drilled map's states: the drilled state's row from its own read (never the national read's), the other
   * states from the national read once it is in. Equal to `stance` nationally.
   */
  shapeStance: StateStance[] | undefined
  /** #3408: the drilled map waits for the state's own read only, never the national read. Equal to `loading` nationally. */
  shapeLoading: boolean
  /** The shared reading props: the question shown (its words name the key's swatches) and that nothing is "not checked". */
  positionReading: { notChecked: false; divergence: null; neutral: 'exclude'; question: string | null; proposition: string | null; colourWords: null; sideWords: SideWords | null }
  /** The national map's controls: the Question menu and the plain-words headline with its ⓘ. */
  control: ReactNode
  shape: ShapeReads
  /** #5286: the read totals for the place shown (the drilled state, else the country); null while loading. */
  totals?: TopicQuestionReadings['totals'] | null
  /** The question shown (`all` or a slug), null while loading. */
  question: string | null
  /**
   * #3179: the national map's sides row for the left column: the national totals, or the hovered state's own row (`code`
   * and its name). Null under All questions and while the reads load.
   */
  sides: (code: string | null, name: string | null) => SidesKpi | null
  /** #3195: the Compare layer drawn, the national map's paint for votes or divergence (null otherwise), and the survey. */
  layer: ReadsLayer
  paint: LayerPaint | null
  survey: TopicSurveyMap | null
  /** The Compare menu alone: the survey map's control (a survey has no question). */
  surveyControl: ReactNode
  /** #3307: the filter in force, its setter, and (under it) each state's own side-matching public quotes for the hover cards. */
  spoke: SpokeSide | null
  onSpoke: (next: SpokeSide | null) => void
  spokeQuotes: Map<string, StateQuote[]> | null
  /** #3524: on Public comments with a question whose sides compare, the national reads (their states' side quotes lead the hover cards); else null. */
  sidesData: TopicQuestionReadings | null
}

const statusOf = (e: unknown): number | undefined => (e as { response?: { status?: number } } | null)?.response?.status

/**
 * #3077: the home topic map's Comments layer and Question menu from the checked Claude meeting reads (never Jev, #3044). The
 * page's scope (the drilled state, else the country) is asked first with the question in the URL (`?proposition=`), or none so
 * the API picks the question the public took sides on most there; the national map is then asked for that same question, so
 * the national colours and the drilled state's always describe one question.
 */
export function useQuestionReads({ topic, subject, mapState, sp, setSp }: { topic: string; subject: string; mapState: string | null; sp: URLSearchParams; setSp: SetURLSearchParams }): HomeReads {
  const asked = sp.get(QUESTION_PARAM) || null
  const askedLayer = parseReadsLayer(sp)
  const askedWindow: ReadWindow = parseReadWindow(sp)
  // #3195 (#3112): the Survey option exists only where the topic has a survey measure; one call answers both.
  const surveyQ = useQuery({
    queryKey: ['topic-survey-reads', topic],
    queryFn: () => fetchTopicSurveyMap(topic),
    staleTime: 10 * 60_000,
    retry: 1,
    enabled: Boolean(topic),
  })
  const scopedW = useQuery({
    queryKey: ['question-readings', topic, mapState ?? '', asked ?? '', askedWindow],
    queryFn: () =>
      fetchWidening(
        askedWindow,
        (w) => fetchQuestionReadings(topic, { state: mapState, question: asked, window: w as ReadWindow }),
        (res) =>
          Boolean(res.available) &&
          res.window !== 'all' &&
          (res.totals?.meetings_read ?? 0) === 0 &&
          (res.areas?.length ?? 0) === 0,
      ),
    staleTime: 5 * 60_000,
    retry: (n, e) => statusOf(e) !== 422 && n < 1,
    enabled: Boolean(topic),
    // Keep the last answer for the same topic, state and window while the next question loads (#2080).
    placeholderData: (prev, q) =>
      q?.queryKey[1] === topic && q?.queryKey[2] === (mapState ?? '') && q?.queryKey[4] === askedWindow ? prev : undefined,
  })
  const scoped = { ...scopedW, data: scopedW.data?.data }
  const shownWindow: ReadWindow = (scoped.data?.window as ReadWindow | undefined) ?? askedWindow
  const periodNote = useMemo(() => {
    if (!scoped.data?.available) return null
    if (scopedW.data?.widened) return widenedNote(askedWindow, shownWindow, true)
    if (askedWindow !== 'all' && shownWindow === 'all') {
      return 'Showing all time (recent period counts are not published here yet).'
    }
    const label = windowLabel(shownWindow)
    return label ? `Showing ${label}.` : null
  }, [scoped.data?.available, scopedW.data?.widened, askedWindow, shownWindow])
  // A question from another topic (the topic pills keep the URL) is not this topic's: drop it, and the API picks again.
  const foreign = scoped.isError && statusOf(scoped.error) === 422 && Boolean(asked)
  useEffect(() => {
    if (!foreign) return
    setSp(
      (prev) => {
        const n = new URLSearchParams(prev)
        n.delete(QUESTION_PARAM)
        return n
      },
      { replace: true },
    )
  }, [foreign, setSp])
  const question = scoped.data && scoped.data.topic_slug === topic ? scoped.data.question : null
  const national = useQuery({
    queryKey: ['question-readings', topic, '', question ?? '', shownWindow],
    queryFn: () => fetchQuestionReadings(topic, { question, window: shownWindow }),
    staleTime: 5 * 60_000,
    retry: 1,
    enabled: Boolean(topic && question),
    placeholderData: (prev, q) => (q?.queryKey[1] === topic && q?.queryKey[4] === shownWindow ? prev : undefined),
  })
  const nationalData = mapState ? national.data : (scoped.data ?? national.data)
  const stateData = mapState && scoped.data?.state_code === mapState ? scoped.data : null

  const onQuestion = useCallback(
    (slug: string) =>
      setSp(
        (prev) => {
          const n = new URLSearchParams(prev)
          n.set(QUESTION_PARAM, slug)
          return n
        },
        { replace: true },
      ),
    [setSp],
  )
  const d = scoped.data
  // #3400: only the questions where residents took a side in this scope (all of them from an API without the field).
  const questions = sidedQuestions(d?.questions ?? [], d?.sided_by_question, d?.default_reason === 'explicit' ? d.question : null)
  // #3195: the Compare layer, from the URL, offered only where the scope has something to draw.
  const surveyAvailable = surveyQ.data?.measure != null
  const surveyPending = askedLayer === 'survey' && surveyQ.isPending
  const scopePlace = mapState ? (STATE_CODE_TO_NAME[mapState] ?? mapState) : readsNationalPlace(d)
  const options = useMemo(() => layerOptions(d, { place: scopePlace, subject, survey: surveyAvailable }), [d, scopePlace, subject, surveyAvailable])
  const layer: ReadsLayer = surveyPending ? 'survey' : resolveReadsLayer(askedLayer, options)
  const onLayer = useCallback(
    (next: ReadsLayer) =>
      setSp(
        (prev) => writeReadsLayer(new URLSearchParams(prev), next),
        { replace: true },
      ),
    [setSp],
  )
  const onWindow = useCallback(
    (next: ReadWindow) =>
      setSp(
        (prev) => writeReadWindow(new URLSearchParams(prev), next),
        { replace: true },
      ),
    [setSp],
  )
  const whenMenu: ReactNode = d?.available && layer !== 'survey' ? <ReadsWindowSwitch value={shownWindow} onChange={onWindow} /> : null
  const layerMenu: ReactNode = d?.available || surveyAvailable ? <ReadsLayerMenu value={layer} options={options} onChange={onLayer} /> : null
  // The menu offers "All questions" first (#2592); with one question or none there is nothing to choose. Votes are on items,
  // not questions (#3195), so under Official votes the Question menu would change nothing and is not drawn.
  const questionMenu: ReactNode = questions.length > 0 && layer !== 'votes' && layer !== 'survey' ? <QuestionMenu propositions={questions} value={question ?? undefined} onChange={onQuestion} withAll /> : null
  // #3351: one row when both menus fit; otherwise Compare wraps below and the question keeps its words (ReadsMenus).
  const menu: ReactNode = questionMenu || layerMenu || whenMenu ? <ReadsMenus question={questionMenu} layer={layerMenu} when={whenMenu} /> : null
  const comparable = d?.sides_comparable === true
  // #3307: ignored (not cleared) where it means nothing: All questions, votes, divergence, survey.
  const askedSpoke = activeSpoke(parseSpoke(sp), { comparable, layer })
  // #3530: a side nobody here spoke on (carried from another topic) is not applied, so it never blanks the map; the line says so.
  const spoke = spokeWithin(askedSpoke, nationalData)
  const unmatchedSpoke = askedSpoke && !spoke ? askedSpoke : null
  const onSpoke = useCallback(
    (next: SpokeSide | null) =>
      setSp(
        (prev) => writeSpoke(new URLSearchParams(prev), next),
        { replace: true },
      ),
    [setSp],
  )
  const label = comparable ? (d?.question_label ?? null) : null
  const sideWords = useMemo(() => sideWordsOf(d, question), [d, question])
  const nationalCounts = nationalData?.totals
  // The national line names the states read (Alabama so far), so it never speaks for states nobody read.
  // #3176: its ⓘ states the meetings read only, never a second total of meetings on the topic (the map's KPI is the count).
  const nationalPlace = readsNationalPlace(nationalData)
  // #3195: votes or divergence paint the national map's states (every state not painted is the squares' grey).
  // #3307: the people-who-spoke filter paints the states the same way (one flat colour), through the same paint.
  const restrict = restrictsTopic(comparable ? question : null)
  const paint = useMemo(
    () => (spoke ? spokePaint(nationalData, spoke, { subject, restrict, base: BOX_COLORS.none, baseIds: NATIONAL_IDS }) : layerPaint(nationalData, layer, { subject, base: BOX_COLORS.none, baseIds: NATIONAL_IDS })),
    [nationalData, layer, subject, spoke, restrict],
  )
  const control: ReactNode = (
    <>
      {menu}
      {nationalData?.available ? (
        paint ? (
          <ReadsSummary text={paint.headline(nationalPlace, nationalCounts)} basis={paint.basis(nationalPlace, nationalCounts)} periodNote={periodNote} spoke={spoke} unmatched={unmatchedSpoke} onSpoke={onSpoke} />
        ) : (
          <ReadsSummary
            text={readsHeadline({ place: nationalPlace, subject, counts: nationalCounts, comparable, questionLabel: label, sideWords })}
            basis={readsBasis({ place: nationalPlace, subject, counts: nationalCounts, comparable, questionLabel: label, sideWords })}
            periodNote={periodNote}
            unmatched={unmatchedSpoke}
            onSpoke={onSpoke}
          />
        )
      ) : null}
    </>
  )
  const stance = useMemo(() => (paint ? layerStance(nationalData, paint) : readsStance(nationalData, subject)), [nationalData, subject, paint])
  // #3408: on a drilled state the Comments layer's state colour comes from the state's own read, so the drilled map never
  // waits on (or flashes from) the national read. Votes and divergence keep their national paint for the state's row.
  // The test is what the reader asked for (the layer and the spoke filter), never `paint`: paint is null until the national
  // read is in, so testing it would draw a Comments colour first under Official votes and then switch (a flash).
  const ownStateOnly = Boolean(mapState) && layer === 'public' && !askedSpoke
  const shapeStance = useMemo(
    () => (ownStateOnly ? withDrilledState(stance, drilledStateStance(stateData, mapState), mapState) : stance),
    [ownStateOnly, mapState, stance, stateData],
  )
  // #3179: the same question and colours as the map (a restrict question draws "for" red).
  const sides = useCallback(
    (code: string | null, name: string | null) => {
      if (!paint || paint.layer === 'spoke') {
        // #3307: the speaker counts are buttons here (Comments layer, one question); the list follows the row's scope.
        const scope = code ? (nationalData?.areas ?? []).filter((a) => a.area_id === code) : (nationalData?.areas ?? [])
        const quotes = [...spokeQuotes(scope, 'against'), ...spokeQuotes(scope, 'for')]
        return withQuestion(
          withSpokeControl(nationalSidesKpi(nationalData, code, name, restrict, sideWords), layer === 'public' && comparable ? { spoke, onSpoke, quotes } : null),
          label,
        )
      }
      if (!nationalData?.available) return null
      // #3195: the row follows the layer: votes passed and failed, or the meetings where officials went against the public.
      if (!code) return paint.kpi(nationalPlace, nationalData.totals)
      const area = (nationalData.areas ?? []).find((a) => a.area_id === code)
      return paint.kpi(area?.name ?? name ?? code, area ?? null)
    },
    [nationalData, restrict, paint, nationalPlace, layer, comparable, spoke, onSpoke, sideWords, label],
  )
  const spokeCards = useSpokeQuotes(nationalData, spoke)
  const loading = scoped.isLoading || surveyPending || (Boolean(question) && national.isLoading && !nationalData)
  // #3524: on Public comments the hover quotes lead with residents' sides from the reads.
  const sidesData = layer === 'public' && comparable ? (nationalData ?? null) : null
  return {
    stance,
    loading,
    shapeStance,
    shapeLoading: ownStateOnly ? scoped.isLoading || surveyPending : loading,
    positionReading: { notChecked: false, divergence: null, neutral: 'exclude', question: label, proposition: comparable ? question : null, colourWords: null, sideWords },
    control,
    totals: (mapState ? stateData : nationalData)?.totals ?? null,
    shape: { data: stateData, subject, sideWords, menu, layer, spoke: askedSpoke, onSpoke },
    question,
    sides,
    layer,
    paint,
    survey: layer === 'survey' && surveyAvailable ? surveyQ.data! : null,
    surveyControl: layerMenu,
    spoke,
    onSpoke,
    spokeQuotes: spokeCards,
    sidesData,
  }
}

function useSpokeQuotes(d: TopicQuestionReadings | null | undefined, spoke: SpokeSide | null): Map<string, StateQuote[]> | null {
  return useMemo(() => (spoke ? spokeStateQuotes(d, spoke) : null), [d, spoke])
}

/** Every state the national map draws, so the key names the plain grey a state with nothing to show is drawn in. */
const NATIONAL_IDS = Object.keys(STATE_CODE_TO_NAME)
