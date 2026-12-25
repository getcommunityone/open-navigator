import { useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  BriefcaseIcon,
  HeartIcon,
  HomeIcon,
  HomeModernIcon,
  LifebuoyIcon,
  MinusIcon,
  MusicalNoteIcon,
  PlusIcon,
  ServerStackIcon,
  TruckIcon,
  VideoCameraIcon,
} from '@heroicons/react/24/outline'
import { fetchQuestionReadings } from '../../api/questionReadings'
import { MEETING_TOPICS, type MeetingTopic } from '../../utils/meetingTopics'

interface Props {
  topic: string | null
  question: string | null
  onPick: (topic: string, question: string | null) => void
  /** The camera map is showing; it is listed under the license plate reader topic. */
  cameras: boolean
  onPickCameras: () => void
  /** The census health measures, shown in the Health card beside what was said in meetings. */
  health?: { measures: ReactNode; active: boolean }
}

const ICONS: Record<string, typeof HomeIcon> = {
  'data-centers': ServerStackIcon,
  'license-plate-readers': VideoCameraIcon,
  'access-to-health-care': LifebuoyIcon,
  'homelessness-and-shelters': HomeIcon,
  'jobs-and-workforce': BriefcaseIcon,
  'short-term-rentals': HomeModernIcon,
  'traffic-safety': TruckIcon,
  'entertainment': MusicalNoteIcon,
}

const itemClass = (selected: boolean) =>
  `block w-full rounded-md px-2 py-2 text-left text-sm leading-snug ${selected ? 'bg-indigo-100 font-medium text-indigo-900' : 'text-slate-600 hover:bg-slate-100'}`

function TopicCategory({ t, topic, question, onPick, cameras, onPickCameras, health }: Props & { t: MeetingTopic }) {
  const active = t.slug === topic
  const hasCameras = t.slug === 'license-plate-readers'
  const [toggled, setToggled] = useState<boolean | null>(null)
  const combined = t.slug === 'access-to-health-care' && health ? health : null
  const open = toggled ?? (active || (hasCameras && cameras) || Boolean(combined?.active))
  const q = useQuery({
    queryKey: ['meeting-topic-questions', t.slug],
    queryFn: () => fetchQuestionReadings(t.slug, { window: 'all' }),
    enabled: open,
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const questions = q.data?.questions ?? []
  const Icon = combined ? HeartIcon : ICONS[t.slug] ?? HomeIcon
  const Sign = open ? MinusIcon : PlusIcon
  return (
    <div className="overflow-hidden rounded-lg border border-slate-200">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setToggled(!open)}
        className="flex w-full items-center gap-2.5 px-3 py-2.5 text-left text-sm font-semibold text-slate-800 hover:bg-slate-50"
      >
        <Icon className="h-[18px] w-[18px] shrink-0 text-slate-500" aria-hidden />
        <span className="min-w-0 flex-1">{combined ? 'Health' : t.label}</span>
        <Sign className="h-4 w-4 shrink-0 text-slate-400" aria-hidden />
      </button>
      {open ? (
        <div className="border-t border-slate-200 p-1.5">
          {combined?.measures}
        <ul>
          {hasCameras ? (
            <li>
              <button type="button" aria-current={cameras ? 'true' : undefined} onClick={onPickCameras} className={itemClass(cameras)}>
                Camera locations
              </button>
            </li>
          ) : null}
          {q.isLoading ? (
            <li className="px-2 py-1.5 text-[12px] text-slate-500">Loading questions…</li>
          ) : q.isError ? (
            <li className="px-2 py-1.5 text-[12px] text-slate-500">The questions could not be loaded.</li>
          ) : questions.length === 0 ? (
            <li className="px-2 py-1.5 text-[12px] text-slate-500">No questions on record</li>
          ) : (
            <>
              <li className="px-2 pb-0.5 pt-1.5 text-[11px] font-semibold text-slate-600">Said in meetings</li>
              {questions.map((x) => {
                const selected = active && x.slug === question
                return (
                  <li key={x.slug}>
                    <button type="button" aria-current={selected ? 'true' : undefined} onClick={() => onPick(t.slug, x.slug)} className={itemClass(selected)}>
                      {x.label.charAt(0).toUpperCase() + x.label.slice(1)}?
                    </button>
                  </li>
                )
              })}
            </>
          )}
        </ul>
        </div>
      ) : null}
    </div>
  )
}

/** The metric panel's topic categories (#5286), each holding its questions. */
export default function MeetingTopicsGroup(props: Props) {
  return (
    <>
      {MEETING_TOPICS.map((t) => (
        <TopicCategory key={t.slug} t={t} {...props} />
      ))}
    </>
  )
}
