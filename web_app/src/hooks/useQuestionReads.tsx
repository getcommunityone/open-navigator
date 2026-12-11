import { useCallback, useEffect, useMemo, type ReactNode } from 'react'
import type { SetURLSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchQuestionReadings, type TopicQuestionReadings } from '../api/questionReadings'
import QuestionMenu from '../components/stance/QuestionMenu'
import ReadsSummary from '../components/home/ReadsSummary'
import { nationalSidesKpi, readsBasis, readsHeadline, readsNationalPlace, readsStance, type SidesKpi } from '../components/home/questionReads'
import { restrictsTopic } from '../utils/propositionColor'
import type { StateStance } from '../components/home/StoryStatesMap'

/** The URL parameter of the question the map shows: the one the topic stories already use (#2080). */
export const QUESTION_PARAM = 'proposition'

/** What the drilled state's shape map needs from the reads (#3077). */
export interface ShapeReads {
  /** The state's counties (null while loading or for another state). */
  data: TopicQuestionReadings | null
  subject: string
  /** The Question menu, drawn in the map's controls. */
  menu: ReactNode
}

export interface HomeReads {
  /** The national map's states, coloured from the reads; undefined while loading. */
  stance: StateStance[] | undefined
  loading: boolean
  /** The shared reading props: the question shown (its words name the key's swatches) and that nothing is "not checked". */
  positionReading: { notChecked: false; divergence: null; neutral: 'exclude'; question: string | null; proposition: string | null; colourWords: null }
  /** The national map's controls: the Question menu and the plain-words headline with its ⓘ. */
  control: ReactNode
  shape: ShapeReads
  /** The question shown (`all` or a slug), null while loading. */
  question: string | null
  /**
   * #3179: the national map's sides row for the left column: the national totals, or the hovered state's own row (`code`
   * and its name). Null under All questions and while the reads load.
   */
  sides: (code: string | null, name: string | null) => SidesKpi | null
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
  const scoped = useQuery({
    queryKey: ['question-readings', topic, mapState ?? '', asked ?? ''],
    queryFn: () => fetchQuestionReadings(topic, { state: mapState, question: asked }),
    staleTime: 5 * 60_000,
    retry: (n, e) => statusOf(e) !== 422 && n < 1,
    enabled: Boolean(topic),
    // Keep the last answer for the same topic while the next question loads, so the menu stays put (#2080).
    placeholderData: (prev, q) => (q?.queryKey[1] === topic && q?.queryKey[2] === (mapState ?? '') ? prev : undefined),
  })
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
    queryKey: ['question-readings', topic, '', question ?? ''],
    queryFn: () => fetchQuestionReadings(topic, { question }),
    staleTime: 5 * 60_000,
    retry: 1,
    enabled: Boolean(topic && question),
    placeholderData: (prev, q) => (q?.queryKey[1] === topic ? prev : undefined),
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
  const questions = d?.questions ?? []
  // The menu offers "All questions" first (#2592); with one question or none there is nothing to choose.
  const menu: ReactNode = questions.length > 0 ? <QuestionMenu propositions={questions} value={question ?? undefined} onChange={onQuestion} withAll /> : null
  const comparable = d?.sides_comparable === true
  const label = comparable ? (d?.question_label ?? null) : null
  const nationalCounts = nationalData?.totals
  // The national line names the states read (Alabama so far), so it never speaks for states nobody read.
  // #3176: its ⓘ states the meetings read only, never a second total of meetings on the topic (the map's KPI is the count).
  const nationalPlace = readsNationalPlace(nationalData)
  const control: ReactNode = (
    <>
      {menu}
      {nationalData?.available ? (
        <ReadsSummary
          text={readsHeadline({ place: nationalPlace, subject, counts: nationalCounts, comparable })}
          basis={readsBasis({ place: nationalPlace, subject, counts: nationalCounts, comparable, questionLabel: label })}
        />
      ) : null}
    </>
  )
  const stance = useMemo(() => readsStance(nationalData, subject), [nationalData, subject])
  // #3179: the same question and colours as the map (a restrict question draws "for" red).
  const restrict = restrictsTopic(comparable ? question : null)
  const sides = useCallback((code: string | null, name: string | null) => nationalSidesKpi(nationalData, code, name, restrict), [nationalData, restrict])
  return {
    stance,
    loading: scoped.isLoading || (Boolean(question) && national.isLoading && !nationalData),
    positionReading: { notChecked: false, divergence: null, neutral: 'exclude', question: label, proposition: comparable ? question : null, colourWords: null },
    control,
    shape: { data: stateData, subject, menu },
    question,
    sides,
  }
}
