import { useCallback, useEffect, useMemo, type ReactNode } from 'react'
import type { SetURLSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicDefaultProposition, fetchTopicDivergence, fetchTopicStanceMap, fetchTopicSurveyMap, type TopicSide } from '../api/topics'
import {
  anyNotChecked,
  compareReading,
  compareScopeLabel,
  effectiveSide,
  neutralScopeNote,
  parseCompare,
  resolveCompare,
  stateReading,
  writeCompare,
  type CompareChoice,
} from '../components/home/readingKey'
import CompareMenu from '../components/stance/CompareMenu'
import QuestionMenu from '../components/stance/QuestionMenu'
import { topicStanceForMap } from '../utils/topicStance'
import { ALL_QUESTIONS, mergesByColour } from '../utils/propositionColor'
import { colourWordsFor } from '../utils/allQuestionsWords'

/**
 * What a topic story's map reads (#2038, #2042): the Compare menu's choice from the URL (`?compare=`, `&neutral=`, old `?side=`),
 * the v4 state readings for the side that choice names, and divergence for the officials' validation. One hook so the topic
 * stories and the Data Center Story read the same readings the same way, and the label, the menu and the data move together.
 */
/**
 * #2421: which `?proposition=` the page reads. With the topic's question list known, only its own slugs count, and a slug
 * from another topic is foreign (#2133). Where the list call failed (an API without `/default-proposition`), the reader's
 * pick is still honoured: ignoring it left the Question menu stuck on the first question.
 */
export function askedProposition(url: string | undefined, topicSlugs: readonly string[] | undefined, listFailed: boolean): { asked: string | undefined; foreign: boolean } {
  if (!url) return { asked: undefined, foreign: false }
  // #2592: `all` belongs to every topic whose questions all have a colour direction.
  if (topicSlugs) {
    const ok = url === ALL_QUESTIONS ? mergesByColour(topicSlugs) : topicSlugs.includes(url)
    return ok ? { asked: url, foreign: false } : { asked: undefined, foreign: true }
  }
  return { asked: listFailed ? url : undefined, foreign: false }
}

export function useTopicReading({
  topicId,
  sp,
  setSp,
  scope,
}: {
  topicId: number
  sp: URLSearchParams
  setSp: SetURLSearchParams
  /** The page's place scope (#2101): the question it opens on is the most contested one there. */
  scope?: { stateCode?: string | null; city?: string | null }
}) {
  const asked = parseCompare(sp)
  // #3112: the Survey option exists only where the topic has a survey measure. The same national call answers both "is there
  // one" and the map's rows (a drilled state is filtered from it), so it is asked once per topic.
  const surveyQ = useQuery({
    queryKey: ['topic-survey', topicId],
    queryFn: () => fetchTopicSurveyMap(topicId),
    staleTime: 10 * 60_000,
    retry: 1,
    enabled: topicId > 0,
  })
  const surveyAvailable = surveyQ.data?.measure != null
  const surveyPending = asked.compare === 'survey' && topicId > 0 && surveyQ.isPending
  // An old `?compare=survey` link on a topic with no measure reads the default view.
  const choice = resolveCompare(asked, { available: surveyAvailable, pending: surveyPending })
  const compare = choice.compare
  const survey = compare === 'survey' && surveyAvailable ? surveyQ.data! : null
  const urlProposition = sp.get('proposition') || undefined
  const scopeState = scope?.stateCode || undefined
  const scopeCity = scopeState ? scope?.city || undefined : undefined
  // #2101: with no `?proposition=`, the page asks ONCE which question is most contested in its scope, then sends that
  // slug to every request (state map, divergence, county map, caption, meetings), so one page never mixes the nation's,
  // the state's and the town's picks.
  const defaultQ = useQuery({
    queryKey: ['topic-story', topicId, 'default-proposition', scopeState ?? '', scopeCity ?? ''],
    queryFn: () => fetchTopicDefaultProposition(topicId, { state: scopeState, city: scopeCity }),
    staleTime: 5 * 60_000,
    retry: 1,
    // Always asked: its `propositions` say which slugs belong to THIS topic (#2133).
    enabled: topicId > 0,
  })
  // A `?proposition=` from another topic (the home page's topic tabs keep the URL) is not this page's question: it would
  // 422 or, with the previous answer kept, show the last topic's map under this topic's name (#2133, owner 2026-12-06:
  // "when I first change to traffic safety it still shows license plate readers"). It is ignored, and dropped from the URL.
  const topicSlugs = defaultQ.data?.propositions?.map((p) => p.slug)
  const { asked: askedParam, foreign: foreignAsked } = askedProposition(urlProposition, topicSlugs, defaultQ.isError)
  useEffect(() => {
    if (!foreignAsked) return
    setSp(
      (prev) => {
        const n = new URLSearchParams(prev)
        n.delete('proposition')
        return n
      },
      { replace: true },
    )
  }, [foreignAsked, setSp])
  const pickSettled = !defaultQ.isPending
  // #2592 (owner, 2026-12-08: "probably should default to all questions per topic"): with no `?proposition=`, a topic whose
  // questions all have a colour direction opens on All questions; the scope's most contested pick is used only elsewhere.
  const propositionParam = askedParam ?? (mergesByColour(topicSlugs) ? ALL_QUESTIONS : defaultQ.data?.proposition ?? undefined)
  // Divergence: public vs. voting officials per state, for the same proposition as the map. It also says whether the officials'
  // readings are validated: All comments reads the public alone until they are. The previous answer is kept while a changed
  // "Exclude neutral" refetches, so the side the page reads never flips back and forth.
  const divergenceQ = useQuery({
    queryKey: ['topic-story', topicId, 'divergence', '', choice.neutral, propositionParam ?? ''],
    queryFn: () => fetchTopicDivergence(topicId, { neutral: choice.neutral, ...(propositionParam ? { proposition: propositionParam } : {}) }),
    staleTime: 5 * 60_000,
    retry: 1,
    // The previous answer is kept only for the same topic: never the last topic's map (#2133).
    placeholderData: (prev, prevQuery) => (prevQuery?.queryKey[1] === topicId ? prev : undefined),
    enabled: topicId > 0 && pickSettled,
  })
  const divergence = divergenceQ.data ?? null
  const officialsValidated = divergence?.officials_validated === true
  const side: TopicSide = effectiveSide(compare, officialsValidated)
  const applyCompare = useCallback(
    (next: CompareChoice) =>
      setSp(
        (prev) => {
          const n = new URLSearchParams(prev)
          return writeCompare(n, next)
        },
        { replace: true },
      ),
    [setSp],
  )
  /** The Question menu (#2080): `?proposition=` names the question the map, caption and meetings read. */
  const applyProposition = useCallback(
    (slug: string) =>
      setSp(
        (prev) => {
          const n = new URLSearchParams(prev)
          n.set('proposition', slug)
          return n
        },
        { replace: true },
      ),
    [setSp],
  )
  /** The compare choice and proposition travel with the story's own links (a state's story, a town's story). */
  const carryReading = (n: URLSearchParams) => {
    writeCompare(n, choice)
    // Only a question the reader chose travels: a default is re-picked for the next page's own scope (#2101).
    if (askedParam) n.set('proposition', askedParam)
    return n
  }
  // "All comments" reads the public's alone until the officials validate, which divergence says. The state map waits for that
  // answer, so the map is first drawn on the side it keeps: it is never drawn on the public's and then redrawn on all.
  const sideSettled = pickSettled && (compare !== 'all' || !divergenceQ.isPending)
  const stanceQ = useQuery({
    queryKey: ['topic-story', topicId, 'state-map', side, propositionParam ?? ''],
    queryFn: () => fetchTopicStanceMap(topicId, { side, ...(propositionParam ? { proposition: propositionParam } : {}) }),
    staleTime: 5 * 60_000,
    retry: 1,
    // #2080: keep the previous question's map while the next loads, so the Question menu stays mounted and focused.
    // The previous answer is kept only for the same topic: never the last topic's map (#2133).
    placeholderData: (prev, prevQuery) => (prevQuery?.queryKey[1] === topicId ? prev : undefined),
    enabled: topicId > 0 && sideSettled,
  })
  // #2421: with no question list, the map's own list says whether a kept `?proposition=` belongs to this topic.
  const mapSlugs = stanceQ.data?.propositions?.map((p) => p.slug)
  const strayPick = defaultQ.isError && !!urlProposition && !!mapSlugs?.length && !mapSlugs.includes(urlProposition)
  useEffect(() => {
    if (!strayPick) return
    setSp(
      (prev) => {
        const n = new URLSearchParams(prev)
        n.delete('proposition')
        return n
      },
      { replace: true },
    )
  }, [strayPick, setSp])
  const v4 = stanceQ.data?.reading === 'v4'
  const stance = useMemo(
    () => topicStanceForMap(stanceQ.data, side, { compare, divergence, neutral: choice.neutral }),
    [stanceQ.data, side, compare, divergence, choice.neutral],
  )
  const propositionLabel = v4 ? (stanceQ.data?.propositions ?? []).find((pr) => pr.slug === stanceQ.data?.proposition)?.label ?? null : null
  /** The label of the question the map shows, the default one included (#2080, owner 2026-12-06: the title and subtitle say
   *  which question every conclusion is for or against). Null on a v1 topic. */
  // Only while the map's data is the question the URL names: during a switch the page keeps neither question's words.
  const showingAsked = !askedParam || stanceQ.data?.proposition === askedParam
  const chosenQuestion = v4 && showingAsked ? propositionLabel : null
  /** #2592: under All questions, what teal and red mean across the topic's questions (null for one question). */
  const colourWords = v4 ? colourWordsFor(stanceQ.data?.proposition, stanceQ.data?.propositions) : null
  const positionReading = v4
    ? {
        notChecked: anyNotChecked((stanceQ.data?.by_state ?? []).map((st) => compareReading(stateReading(st), compare, officialsValidated))),
        divergence: compare === 'divergence' && officialsValidated ? choice.neutral : null,
        neutral: choice.neutral,
        question: propositionLabel,
        proposition: stanceQ.data?.proposition ?? null,
        colourWords,
      }
    : null
  // "Voting officials" and "Divergence" say "not checked yet" until the officials axis is validated (#2038, owner 5 Dec).
  const officialsNotChecked =
    v4 && ((compare === 'divergence' && divergenceQ.isFetched && !officialsValidated) || (compare === 'officials' && positionReading?.notChecked === true))
  // The one short line above the map; the longer explanation waits in "How to read this map".
  const statusLine = !v4
    ? null
    : compare === 'all' && divergenceQ.isFetched && !officialsValidated
      ? 'Officials’ readings aren’t checked yet, so All shows the public’s readings'
      : officialsNotChecked
        ? 'Officials’ readings not checked yet'
        : null
  const compareControl: ReactNode = !v4 && surveyAvailable && !stanceQ.isLoading ? (
    // #3112: a descriptive topic (no for/against readings) gets a two-option menu: its meetings, or the survey.
    <CompareMenu choice={choice} onChange={applyCompare} survey descriptive />
  ) : v4 ? (
    <div className="topic-reading-controls inline-flex max-w-full flex-wrap items-center justify-end gap-x-4 gap-y-1">
      <QuestionMenu propositions={stanceQ.data?.propositions ?? []} value={stanceQ.data?.proposition} onChange={applyProposition} />
      <CompareMenu choice={choice} onChange={applyCompare} survey={surveyAvailable} />
      {/* #2101: the API opened on p1 because no question here has both sides on the record yet. */}
      {!askedParam && defaultQ.data?.default_reason === 'fallback_p1' && defaultQ.data.contested === false ? (
        <span className="text-xs text-stone-600" data-testid="nothing-contested">
          Nothing contested here yet
        </span>
      ) : null}
    </div>
  ) : null
  // What the map is filtered to, and why: kept inside "How to read this map", not above it.
  const readingNotes: ReactNode = v4 ? (
    <p className="mt-1 text-xs text-stone-600" data-testid="reading-side-label">
      {compareScopeLabel(choice)}
      {choice.compare === 'divergence' ? '' : ` · ${neutralScopeNote(choice)}`}
      {propositionLabel ? ` · Showing: ${propositionLabel}` : colourWords ? ' · Showing: All questions, each meeting coloured by the side it took across them' : ''}
      {statusLine ? `. ${statusLine}.` : ''}
    </p>
  ) : null
  return {
    choice,
    compare,
    propositionParam,
    divergenceQ,
    divergence,
    officialsValidated,
    side,
    applyCompare,
    applyProposition,
    carryReading,
    stanceQ,
    v4,
    stance,
    positionReading,
    statusLine,
    compareControl,
    /** #3112: the survey the map draws while Survey is chosen (null otherwise), and while a `?compare=survey` link waits for it. */
    survey,
    surveyPending,
    propositionLabel,
    chosenQuestion,
    readingNotes,
    /** True while the map's reading is still on its way (the national map keeps its loading box until it answers). */
    loading: !sideSettled || stanceQ.isLoading || surveyPending || (compare === 'divergence' && v4 && divergenceQ.isLoading),
  }
}

export type TopicReading = ReturnType<typeof useTopicReading>
