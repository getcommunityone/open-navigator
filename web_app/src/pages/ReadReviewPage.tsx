/**
 * /admin/read-review — the owner checks the Claude meeting reads one item at a time (#3106).
 * Keys: Y right, N wrong (then pick the right value), U can't tell.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import {
  fetchReadReviewNext,
  fetchReadReviewProgress,
  fetchReadReviewSets,
  putReadReview,
  type ReadReviewField,
  type ReadReviewItem,
  type ReadReviewKind,
  type ReadReviewPut,
} from '../api/readReview'
import PanelSkeleton from '../components/loading/PanelSkeleton'

export const KINDS: { kind: ReadReviewKind; label: string }[] = [
  { kind: 'side', label: 'Sides' },
  { kind: 'vote', label: 'Votes' },
  { kind: 'role', label: 'Roles' },
]

export const FIELD_LABEL: Record<string, string> = {
  side: 'Side taken',
  speaker_group: 'Who is speaking',
  quote_supports_side: 'Quote supports the side',
  result: 'Vote result',
  motion_by: 'Motion made by',
  ayes_nays_correct: 'Ayes and nays correct',
  role: 'Speaker role',
}

export interface Answer {
  verdict: 'right' | 'wrong' | 'unsure'
  owner_value?: string
}

export interface ReviewState {
  answers: Record<string, Answer>
  focus: number
  /** True while the owner is choosing the right value for the focused field. */
  picking: boolean
}

export const initialState = (): ReviewState => ({ answers: {}, focus: 0, picking: false })

export const isFreeText = (f: ReadReviewField) => f.choices.length === 0
const isYesNo = (f: ReadReviewField) =>
  f.choices.length === 2 && f.choices.includes('yes') && f.choices.includes('no')

export function allAnswered(fields: ReadReviewField[], state: ReviewState): boolean {
  return fields.length > 0 && fields.every((f) => state.answers[f.field])
}

function answer(fields: ReadReviewField[], state: ReviewState, a: Answer): ReviewState {
  const answers = { ...state.answers, [fields[state.focus].field]: a }
  const next = fields.findIndex((f, i) => i > state.focus && !answers[f.field])
  const any = next >= 0 ? next : fields.findIndex((f) => !answers[f.field])
  return { answers, focus: any >= 0 ? any : state.focus, picking: false }
}

/** Free-text answer for the focused field (motion_by). */
export function submitText(fields: ReadReviewField[], state: ReviewState, text: string, blind: boolean): ReviewState {
  const t = text.trim()
  if (!t) return state
  return answer(fields, state, { verdict: blind ? 'right' : 'wrong', owner_value: t })
}

/** Pure key handler: returns the next state. Unknown keys return the same state. */
export function applyKey(fields: ReadReviewField[], blind: boolean, state: ReviewState, rawKey: string): ReviewState {
  const f = fields[state.focus]
  if (!f) return state
  const key = rawKey.toLowerCase()
  if (key === 'u') return answer(fields, state, { verdict: 'unsure' })
  const choosing = blind || state.picking
  if (!choosing && key === 'y') return answer(fields, state, { verdict: 'right' })
  if (!choosing && key === 'n') {
    if (isYesNo(f)) {
      const other = f.choices.find((c) => c !== f.ai_value) ?? 'no'
      return answer(fields, state, { verdict: 'wrong', owner_value: f.ai_value ? other : 'no' })
    }
    return { ...state, picking: true }
  }
  if (choosing && /^[1-9]$/.test(key)) {
    const choice = f.choices[Number(key) - 1]
    if (choice === undefined) return state
    // Blind: the server decides right or wrong; we send our own value as 'right'.
    return answer(fields, state, { verdict: blind ? 'right' : 'wrong', owner_value: choice })
  }
  return state
}

export function chooseValue(fields: ReadReviewField[], blind: boolean, state: ReviewState, choice: string): ReviewState {
  return answer(fields, state, { verdict: blind ? 'right' : 'wrong', owner_value: choice })
}

export function buildPutBody(fields: ReadReviewField[], state: ReviewState, secondsOnItem: number): ReadReviewPut {
  return {
    fields: fields.map((f) => {
      const a = state.answers[f.field]
      return a.owner_value !== undefined
        ? { field: f.field, verdict: a.verdict, owner_value: a.owner_value }
        : { field: f.field, verdict: a.verdict }
    }),
    seconds_on_item: Math.round(secondsOnItem * 10) / 10,
  }
}

const pct = (v: number) => `${Math.round(v * 100)}%`
const label = (f: string) => FIELD_LABEL[f] ?? f.replace(/_/g, ' ')

export function ItemView({
  item,
  state,
  onChoose,
  onText,
  onFocus,
  onKey,
}: {
  item: ReadReviewItem
  state: ReviewState
  onChoose?: (choice: string) => void
  onText?: (text: string) => void
  onFocus?: (i: number) => void
  onKey?: (k: string) => void
}) {
  const place = [item.jurisdiction_name, item.state_code].filter(Boolean).join(', ') || '—'
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-600">
        {place} · {item.meeting_date ?? '—'}
        {item.is_blind ? <span className="ml-2 rounded bg-amber-100 px-1.5 py-0.5 text-xs text-amber-900">Blind item</span> : null}
      </p>
      {item.context_before.map((t, i) => (
        <p key={i} className="text-sm text-slate-400">{t}</p>
      ))}
      <p className="text-lg font-medium text-slate-900 whitespace-pre-wrap">{item.text}</p>
      {item.video_url ? (
        <a href={item.video_url} target="_blank" rel="noopener noreferrer" className="inline-block text-sm font-medium text-teal-800 hover:underline">
          Open video at this moment ↗
        </a>
      ) : null}
      <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
        {item.fields.map((f, i) => {
          const a = state.answers[f.field]
          const focused = i === state.focus
          const choosing = item.is_blind || (focused && state.picking)
          return (
            <li
              key={f.field}
              data-testid={`field-${f.field}`}
              onClick={() => onFocus?.(i)}
              className={`flex flex-wrap items-center gap-3 px-3 py-2 ${focused ? 'bg-teal-50' : ''}`}
            >
              <span className="w-48 text-sm font-semibold text-slate-800">{label(f.field)}</span>
              <span className="w-56 text-sm text-slate-700">
                {item.is_blind ? <em className="text-slate-500">Hidden — your answer</em> : (f.ai_value ?? '—')}
              </span>
              <span className="flex flex-wrap items-center gap-1.5">
                {a ? (
                  <span className="text-sm text-teal-800">
                    {a.verdict === 'unsure' ? "Can't tell" : a.owner_value ?? 'Right'}
                    {a.verdict === 'wrong' ? ' (corrected)' : ''}
                  </span>
                ) : null}
                {!item.is_blind && !state.picking ? (
                  <button type="button" onClick={() => onKey?.('y')} className="rounded border px-2 py-0.5 text-sm">Y right</button>
                ) : null}
                {!item.is_blind && !state.picking ? (
                  <button type="button" onClick={() => onKey?.('n')} className="rounded border px-2 py-0.5 text-sm">N wrong</button>
                ) : null}
                {choosing && focused && !isFreeText(f)
                  ? f.choices.map((c, ci) => (
                      <button key={c} type="button" onClick={() => onChoose?.(c)} className="rounded border border-teal-700 px-2 py-0.5 text-sm">
                        {ci + 1} {c}
                      </button>
                    ))
                  : null}
                {choosing && focused && isFreeText(f) ? (
                  <input
                    autoFocus
                    aria-label={label(f.field)}
                    className="rounded border px-2 py-0.5 text-sm"
                    placeholder="Type, then Enter"
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') onText?.((e.target as HTMLInputElement).value)
                    }}
                  />
                ) : null}
                <button type="button" onClick={() => onKey?.('u')} className="rounded border px-2 py-0.5 text-sm">U can't tell</button>
              </span>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export default function ReadReviewPage() {
  const qc = useQueryClient()
  const [params, setParams] = useSearchParams()
  const raw = params.get('kind')
  const kind: ReadReviewKind = raw === 'vote' || raw === 'role' ? raw : 'side'
  const [item, setItem] = useState<ReadReviewItem | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [state, setState] = useState<ReviewState>(initialState())
  const shownAt = useRef(Date.now())
  const saving = useRef(false)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const next = await fetchReadReviewNext(kind)
      setItem(next)
      setState(initialState())
      shownAt.current = Date.now()
    } catch (e) {
      setError((e as Error).message ?? 'Could not load the next item.')
    } finally {
      setLoading(false)
    }
  }, [kind])

  useEffect(() => {
    void load()
  }, [load])

  const sets = useQuery({ queryKey: ['admin', 'read-review', 'sets'], queryFn: fetchReadReviewSets })
  const progress = useQuery({ queryKey: ['admin', 'read-review', 'progress', kind], queryFn: () => fetchReadReviewProgress(kind) })

  const submit = useCallback(
    async (it: ReadReviewItem, st: ReviewState) => {
      if (saving.current) return
      saving.current = true
      try {
        await putReadReview(it.item_kind, it.item_id, buildPutBody(it.fields, st, (Date.now() - shownAt.current) / 1000))
        await qc.invalidateQueries({ queryKey: ['admin', 'read-review'] })
        await load()
      } catch (e) {
        setError((e as Error).message ?? 'Could not save.')
      } finally {
        saving.current = false
      }
    },
    [load, qc],
  )

  const update = useCallback(
    (next: ReviewState) => {
      setState(next)
      if (item && allAnswered(item.fields, next)) void submit(item, next)
    },
    [item, submit],
  )

  const onKey = useCallback(
    (k: string) => {
      if (item) update(applyKey(item.fields, item.is_blind, state, k))
    },
    [item, state, update],
  )

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return
      const tag = (e.target as HTMLElement | null)?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA') return
      if (e.key === 'Enter' && item && allAnswered(item.fields, state)) {
        void submit(item, state)
        return
      }
      if (e.key.length === 1) onKey(e.key)
    }
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [item, state, onKey, submit])

  const p = progress.data
  const set = sets.data?.find((s) => s.item_kind === kind)
  const enough = (p?.reviewed ?? 0) >= 50

  return (
    <div className="mx-auto max-w-3xl space-y-4 p-4">
      <h2 className="text-lg font-semibold text-slate-900">Check the Claude reads</h2>
      <div className="flex gap-1" role="tablist">
        {KINDS.map(({ kind: k, label: l }) => {
          const s = sets.data?.find((x) => x.item_kind === k)
          return (
            <button
              key={k}
              role="tab"
              aria-selected={k === kind}
              type="button"
              onClick={() => setParams({ kind: k })}
              className={`rounded px-3 py-1 text-sm ${k === kind ? 'bg-teal-700 text-white' : 'border bg-white text-slate-700'}`}
            >
              {l}{s ? ` ${s.reviewed} of ${s.total}` : ''}
            </button>
          )
        })}
      </div>
      <p className="text-sm text-slate-600">
        Keys: Y right, N wrong then 1-9 to pick the right value, U can't tell. Reviewed {p?.reviewed ?? set?.reviewed ?? '—'} of {p?.total ?? set?.total ?? '—'}.
        {enough && p ? (
          <>
            {' '}Median {p.median_seconds != null ? `${p.median_seconds.toFixed(1)} s` : '—'} per item.
            {Object.keys(p.agreement_by_field).length > 0 ? (
              <> Agreement: {Object.entries(p.agreement_by_field).map(([f, v]) => `${label(f)} ${pct(v)}`).join(', ')}.</>
            ) : null}
            {Object.keys(p.blind_agreement_by_field).length > 0 ? (
              <> Blind agreement: {Object.entries(p.blind_agreement_by_field).map(([f, v]) => `${label(f)} ${pct(v)}`).join(', ')}.</>
            ) : null}
          </>
        ) : null}
      </p>
      {error ? <p role="alert" className="text-sm text-red-700">{error}</p> : null}
      {loading ? (
        <PanelSkeleton what="the next item to review" minHeight={240} />
      ) : item ? (
        <ItemView
          item={item}
          state={state}
          onKey={onKey}
          onFocus={(i) => setState({ ...state, focus: i, picking: false })}
          onChoose={(c) => update(chooseValue(item.fields, item.is_blind, state, c))}
          onText={(t) => update(submitText(item.fields, state, t, item.is_blind))}
        />
      ) : (
        <p className="rounded-lg border border-slate-200 bg-white p-4 text-sm text-slate-700">
          Done. Every item in this set has an answer.
        </p>
      )}
    </div>
  )
}
