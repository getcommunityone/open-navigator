import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ChatBubbleLeftRightIcon, MinusIcon, PlusIcon } from '@heroicons/react/24/outline'
import { fetchQuestionReadings } from '../../api/questionReadings'
import { MEETING_TOPICS, type MeetingTopic } from '../../utils/meetingTopics'

interface Props {
  topic: string | null
  question: string | null
  onPick: (topic: string, question: string | null) => void
}

const PlusMinus = ({ open }: { open: boolean }) =>
  open ? <MinusIcon className="h-4 w-4 shrink-0 text-slate-400" aria-hidden /> : <PlusIcon className="h-4 w-4 shrink-0 text-slate-400" aria-hidden />

function TopicRow({ t, topic, question, onPick }: Props & { t: MeetingTopic }) {
  const active = t.slug === topic
  const [toggled, setToggled] = useState<boolean | null>(null)
  const open = toggled ?? active
  const q = useQuery({
    queryKey: ['meeting-topic-questions', t.slug],
    queryFn: () => fetchQuestionReadings(t.slug, { window: 'all' }),
    enabled: open,
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const questions = q.data?.questions ?? []
  return (
    <li>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => {
          setToggled(!open)
          if (!open && !active) onPick(t.slug, null)
        }}
        className={`flex w-full items-center gap-2 rounded-md px-2 py-2 text-left text-sm ${active ? 'bg-indigo-100 font-medium text-indigo-900' : 'text-slate-700 hover:bg-slate-100'}`}
      >
        <span className="min-w-0 flex-1">{t.label}</span>
        <PlusMinus open={open} />
      </button>
      {open ? (
        q.isLoading ? (
          <p className="px-4 py-1.5 text-[12px] text-slate-500">Loading questions…</p>
        ) : q.isError ? (
          <p className="px-4 py-1.5 text-[12px] text-slate-500">The questions could not be loaded.</p>
        ) : questions.length === 0 ? (
          <p className="px-4 py-1.5 text-[12px] text-slate-500">No questions on record</p>
        ) : (
          <ul className="ml-2 border-l border-slate-200 pl-1">
            {questions.map((x) => {
              const selected = active && x.slug === question
              return (
                <li key={x.slug}>
                  <button
                    type="button"
                    aria-current={selected ? 'true' : undefined}
                    onClick={() => onPick(t.slug, x.slug)}
                    className={`block w-full rounded-md px-2 py-1.5 text-left text-[13px] leading-snug ${selected ? 'bg-indigo-100 font-medium text-indigo-900' : 'text-slate-600 hover:bg-slate-100'}`}
                  >
                    {x.label.charAt(0).toUpperCase() + x.label.slice(1)}?
                  </button>
                </li>
              )
            })}
          </ul>
        )
      ) : null}
    </li>
  )
}

/** The metric panel's "In a meeting" group (#5286): topics, each holding its questions. */
export default function MeetingTopicsGroup(props: Props) {
  const [open, setOpen] = useState(props.topic != null)
  return (
    <div className="overflow-hidden rounded-lg border border-slate-200">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-2.5 px-3 py-2.5 text-left text-sm font-semibold text-slate-800 hover:bg-slate-50"
      >
        <ChatBubbleLeftRightIcon className="h-[18px] w-[18px] shrink-0 text-slate-500" aria-hidden />
        <span className="min-w-0 flex-1">In a meeting</span>
        <PlusMinus open={open} />
      </button>
      {open ? (
        <ul className="border-t border-slate-200 p-1.5">
          {MEETING_TOPICS.map((t) => (
            <TopicRow key={t.slug} t={t} {...props} />
          ))}
        </ul>
      ) : null}
    </div>
  )
}
