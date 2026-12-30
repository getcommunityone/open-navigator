import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  BriefcaseIcon,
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
import { measureClass } from '../CensusMetricBrowserPanel'
import { MEETING_TOPICS, type MeetingTopic } from '../../utils/meetingTopics'
import { placesMapFor, type PlacesLayer } from './placesMaps'

interface Props {
  topic: string | null
  question: string | null
  onPick: (topic: string, question: string | null) => void
  /** The map of places on screen (`places=`), listed under its own topic; null on a meeting map. */
  places: PlacesLayer | null
  onPickPlaces: (layer: PlacesLayer) => void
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

function TopicCategory({ t, topic, question, onPick, places, onPickPlaces }: Props & { t: MeetingTopic }) {
  const active = t.slug === topic
  const pins = placesMapFor(t.slug)
  const pinsOn = pins != null && pins.layer === places
  const [toggled, setToggled] = useState<boolean | null>(null)
  const open = toggled ?? (active || pinsOn)
  const q = useQuery({
    queryKey: ['meeting-topic-questions', t.slug],
    queryFn: () => fetchQuestionReadings(t.slug, { window: 'all' }),
    enabled: open,
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const questions = q.data?.questions ?? []
  const Icon = ICONS[t.slug] ?? HomeIcon
  const Sign = open ? MinusIcon : PlusIcon
  return (
    <div>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setToggled(!open)}
        className="flex min-h-11 w-full items-center gap-2.5 px-3 py-1 text-left text-[15px] font-semibold leading-tight text-slate-900 hover:bg-slate-50"
      >
        <Icon className="h-[18px] w-[18px] shrink-0 text-slate-500" aria-hidden />
        <span className="min-w-0 flex-1">{t.label}</span>
        <Sign className="h-4 w-4 shrink-0 text-slate-400" aria-hidden />
      </button>
      {open ? (
        <div className="pb-2">
        <ul>
          {/* Where the places are, which nobody has to say in a meeting (#5631). */}
          {pins ? (
            <>
              <li className="px-3 pb-0.5 pt-2 text-[13px] font-semibold text-slate-600">Places on the map</li>
              <li>
                <button type="button" aria-current={pinsOn ? 'true' : undefined} onClick={() => onPickPlaces(pins.layer)} className={measureClass(pinsOn)}>
                  {pins.label}
                </button>
              </li>
            </>
          ) : null}
          {q.isLoading ? (
            <li className="px-3 py-1.5 text-[13px] text-slate-600">Loading questions…</li>
          ) : q.isError ? (
            <li className="px-3 py-1.5 text-[13px] text-slate-600">The questions could not be loaded.</li>
          ) : questions.length === 0 ? (
            <li className="px-3 py-1.5 text-[13px] text-slate-600">No questions on record</li>
          ) : (
            <>
              <li className="px-3 pb-0.5 pt-2 text-[13px] font-semibold text-slate-600">Said in meetings</li>
              {questions.map((x) => {
                const selected = active && x.slug === question
                return (
                  <li key={x.slug}>
                    <button type="button" aria-current={selected ? 'true' : undefined} onClick={() => onPick(t.slug, x.slug)} className={measureClass(selected)}>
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
    <div className="divide-y divide-slate-200">
      {MEETING_TOPICS.map((t) => (
        <TopicCategory key={t.slug} t={t} {...props} />
      ))}
    </div>
  )
}
