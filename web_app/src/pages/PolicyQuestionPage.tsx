import { useState } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  fetchPolicyQuestion,
  fetchQuestionFrameProfile,
  type CanonicalArgument,
  type PolicyQuestionDetail,
  type QuestionFrameProfile,
} from '../api/policyQuestions'
import ArgumentLeadersPanel from '../components/frames/ArgumentLeadersPanel'
import { everydayReasonLabel } from '../components/frames/everydayReasonLabels'
import QuestionFrameProfileView from '../components/frames/QuestionFrameProfile'
import { expandStateName, titleCaseCity } from '../utils/formatters'
import { themeLabel } from '../lib/themeLabel'
import { fetchTopics } from '../api/topics'
import RecordActions from '../components/actions/RecordActions'
import { NEUTRAL_LINE } from '../utils/neutralLine'
import StoryPicture, { PictureNote } from '../components/StoryPicture'
import { questionPicture } from '../utils/storyPictures'
import { curatedTopicOf } from '../components/actions/recordActionPlan'
import PageSkeleton from '../components/loading/PageSkeleton'

const OUTCOME_COLORS: Record<string, string> = {
  approved: 'bg-green-700',
  denied: 'bg-red-500',
  deferred: 'bg-amber-700',
  moratorium: 'bg-purple-700',
  other: 'bg-gray-600',
}

function RollupBar({ q }: { q: PolicyQuestionDetail }) {
  const r = q.rollup
  const total =
    r.approved_count + r.denied_count + r.moratorium_count + r.deferred_count + r.other_count
  const seg = (n: number) => (total > 0 ? `${(n / total) * 100}%` : '0%')
  const pct =
    r.jurisdictions_total > 0
      ? Math.round((r.jurisdictions_approved / r.jurisdictions_total) * 100)
      : 0
  return (
    <div className="bg-white rounded-lg border border-gray-200 p-5">
      {r.instances_total === 0 ? (
        <p className="text-gray-500">No mapped instances yet.</p>
      ) : (
        <>
          <p className="text-lg font-semibold text-gray-900">
            {r.jurisdictions_approved} of {r.jurisdictions_total} jurisdictions approved
            <span className="text-gray-500 font-normal"> ({pct}%)</span>
          </p>
          <p className="text-sm text-gray-500 mb-3">
            {r.decisions_total} local decision{r.decisions_total === 1 ? '' : 's'}
            {r.bills_total > 0 ? ` · ${r.bills_total} state bills` : ''} ·{' '}
            {r.states_total} state{r.states_total === 1 ? '' : 's'}
          </p>
          <div className="flex h-3 w-full overflow-hidden rounded-full">
            {(['approved', 'denied', 'moratorium', 'deferred', 'other'] as const).map((k) => {
              const n = r[`${k}_count` as keyof typeof r] as number
              return n > 0 ? (
                <div
                  key={k}
                  className={OUTCOME_COLORS[k]}
                  style={{ width: seg(n) }}
                  title={`${k}: ${n}`}
                />
              ) : null
            })}
          </div>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-600">
            <span>● approved {r.approved_count}</span>
            <span>● denied {r.denied_count}</span>
            <span>● moratorium {r.moratorium_count}</span>
            <span>● deferred {r.deferred_count}</span>
            <span>● other {r.other_count}</span>
          </div>
        </>
      )}
    </div>
  )
}

function ArgumentCard({ questionId, a }: { questionId: string; a: CanonicalArgument }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="rounded-md border border-gray-200 bg-white p-3">
      <div className="flex items-center justify-between gap-2">
        <span className="font-medium text-gray-900 text-sm">{a.label}</span>
        <span className="shrink-0 text-[11px] text-gray-600">×{a.member_count}</span>
      </div>
      {a.summary && <p className="mt-1 text-sm text-gray-600">{a.summary}</p>}
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px]">
        <div className="flex flex-wrap gap-1">
          {(() => {
            const reasonLabel = everydayReasonLabel(a.frame_id, a.frame_label)
            return reasonLabel ? (
              <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-indigo-800">
                {reasonLabel}
              </span>
            ) : null
          })()}
          {a.source_role && (
            <span className="rounded bg-gray-100 px-1.5 py-0.5 text-gray-700">{a.source_role}</span>
          )}
        </div>
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          className="font-semibold text-teal-800 hover:underline"
        >
          {open ? 'Hide officials & similar' : 'Officials & similar arguments'}
        </button>
      </div>
      {open && <ArgumentLeadersPanel questionId={questionId} argumentId={a.argument_id} />}
    </div>
  )
}

// "← Back" affordance: returns to the previous page in history (e.g. the home
// "Big questions" section or search), falling back to the questions list when
// the page was opened directly (no in-app history).
function BackLink() {
  const navigate = useNavigate()
  return (
    <button
      type="button"
      onClick={() => (window.history.length > 1 ? navigate(-1) : navigate('/policy-questions'))}
      className="inline-flex items-center gap-1.5 text-sm font-medium text-gray-500 hover:text-gray-900"
    >
      <span aria-hidden="true">←</span> Back
    </button>
  )
}

export default function PolicyQuestionPage() {
  const { questionId } = useParams<{ questionId: string }>()
  const { data: q, isLoading, error } = useQuery<PolicyQuestionDetail>({
    queryKey: ['policy-question', questionId],
    queryFn: () => fetchPolicyQuestion(questionId as string),
    enabled: !!questionId,
  })
  const frameProfileQ = useQuery<QuestionFrameProfile>({
    queryKey: ['policy-question-frame-profile', questionId],
    queryFn: () => fetchQuestionFrameProfile(questionId as string),
    enabled: !!questionId,
    staleTime: 10 * 60_000,
    retry: 0,
  })
  // #4210: the question's Browse Topics topic, as a curated slug the follow API serves (none when it has no topic).
  const topicsQ = useQuery({ queryKey: ['topics', null, null], queryFn: () => fetchTopics(), enabled: q?.topic_id != null, staleTime: 30 * 60_000 })

  if (isLoading) {
    return (
      <div className="min-h-screen page-bg">
        <PageSkeleton what="this question" />
      </div>
    )
  }
  if (error || !q) {
    return (
      <div className="min-h-screen page-bg py-12">
        <div className="max-w-3xl mx-auto px-4 text-center">
          <p className="text-red-700">We couldn’t load this question.</p>
          <Link to="/policy-questions" className="text-blue-600 underline">
            Back to issues being decided
          </Link>
        </div>
      </div>
    )
  }

  const pros = q.arguments.filter((a) => a.stance === 'pro')
  const cons = q.arguments.filter((a) => a.stance === 'con')
  const other = q.arguments.filter((a) => a.stance !== 'pro' && a.stance !== 'con')

  return (
    <div className="min-h-screen page-bg py-8">
      <div className="max-w-5xl mx-auto px-4 space-y-6">
        <BackLink />
        <div className="flex flex-col gap-4 sm:flex-row-reverse sm:items-center">
          <StoryPicture name={questionPicture(q)} className="w-full shrink-0 rounded-lg sm:w-64" sizes="(min-width: 640px) 256px, 100vw" />
          <div className="min-w-0 flex-1">
            <p className="text-xs text-indigo-600 font-semibold">
              This question keeps coming up
            </p>
            <h1 className="text-2xl font-bold text-gray-900 mt-1">{q.canonical_text}</h1>
            <div className="mt-2 flex flex-wrap gap-2 text-xs text-gray-500">
              {themeLabel(q.primary_theme) && (
                <span className="rounded bg-gray-100 px-2 py-0.5">{themeLabel(q.primary_theme)}</span>
              )}
              {q.question_scope && <span className="rounded bg-gray-100 px-2 py-0.5">scope: {q.question_scope}</span>}
              {q.topic_code && (
                <span className="rounded bg-gray-100 px-2 py-0.5">CAP {q.topic_code}</span>
              )}
            </div>
          </div>
        </div>

        <div>
          <p className="text-xs text-gray-600">{NEUTRAL_LINE}</p>
          <PictureNote />
        </div>

        <RollupBar q={q} />

        {frameProfileQ.data && <QuestionFrameProfileView profile={frameProfileQ.data} />}

        {q.relations && q.relations.length > 0 && (
          <div className="rounded-lg border border-amber-300 bg-amber-50 p-4">
            <h2 className="text-sm font-semibold text-amber-900 mb-2">Across levels of government</h2>
            <ul className="space-y-1.5">
              {q.relations.map((r) => (
                <li key={`${r.relation_type}-${r.question_id}`} className="text-sm">
                  <span className="mr-2 rounded bg-amber-200 px-1.5 py-0.5 text-[11px] font-medium text-amber-900">
                    {r.relation_type === 'preempts'
                      ? r.direction === 'incoming'
                        ? 'may be preempted by'
                        : 'may preempt'
                      : r.relation_type === 'implements'
                      ? r.direction === 'incoming'
                        ? 'may be enabled by'
                        : 'may enable'
                      : 'related to'}
                  </span>
                  <Link to={`/policy-question/${r.question_id}`} className="text-blue-700 hover:underline">
                    {r.canonical_text}
                  </Link>
                  {r.scope && <span className="ml-1 text-gray-500">({r.scope})</span>}
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <h2 className="mb-2 text-sm font-semibold text-green-700">
              Arguments for ({pros.length})
            </h2>
            <div className="space-y-2">
              {pros.length ? pros.map((a) => <ArgumentCard key={a.argument_id} questionId={q.question_id} a={a} />) : (
                <p className="text-sm text-gray-500">None extracted.</p>
              )}
            </div>
          </div>
          <div>
            <h2 className="mb-2 text-sm font-semibold text-red-700">
              Arguments against ({cons.length})
            </h2>
            <div className="space-y-2">
              {cons.length ? cons.map((a) => <ArgumentCard key={a.argument_id} questionId={q.question_id} a={a} />) : (
                <p className="text-sm text-gray-500">None extracted.</p>
              )}
            </div>
          </div>
        </div>
        {other.length > 0 && (
          <div className="space-y-2">
            <h2 className="text-sm font-semibold text-gray-600">Other arguments</h2>
            {other.map((a) => <ArgumentCard key={a.argument_id} questionId={q.question_id} a={a} />)}
          </div>
        )}

        <div>
          <h2 className="mb-2 text-sm font-semibold text-gray-700">
            Where it came up ({q.rollup.instances_total})
          </h2>
          <div className="overflow-hidden rounded-lg border border-gray-200 bg-white">
            <table className="w-full text-sm">
              <tbody className="divide-y divide-gray-100">
                {q.sample_instances.map((i) => (
                  <tr key={i.instance_id}>
                    <td className="px-3 py-2">
                      {i.source_type === 'state_bill' ? (
                        <Link to={`/bills/${i.source_id}`} className="text-blue-600 hover:underline">
                          {i.jurisdiction_name || expandStateName(i.state_code)} (bill)
                        </Link>
                      ) : (
                        <Link
                          to={`/decisions/${i.source_id}`}
                          className="text-blue-600 hover:underline"
                        >
                          {i.jurisdiction_name || titleCaseCity(i.city) || expandStateName(i.state_code)}
                        </Link>
                      )}
                    </td>
                    <td className="px-3 py-2 text-gray-600">{i.outcome_raw}</td>
                    <td className="px-3 py-2">
                      <span
                        className={`rounded px-1.5 py-0.5 text-xs text-white ${
                          OUTCOME_COLORS[i.outcome_normalized || 'other']
                        }`}
                      >
                        {i.outcome_normalized}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <RecordActions kind="question" topic={curatedTopicOf(topicsQ.data, q.topic_id)} />
      </div>
    </div>
  )
}
