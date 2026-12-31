// Aggregate Pro vs Con breakdown by everyday Boydstun policy frame (#5938).
import type { QuestionFrameProfile } from '../../api/policyQuestions'
import { NEUTRAL_LINE } from '../../utils/neutralLine'

export default function QuestionFrameProfileView({ profile }: { profile: QuestionFrameProfile }) {
  if (!profile.frames.length) return null
  return (
    <section
      aria-labelledby="question-frame-profile-heading"
      className="rounded-lg border border-gray-200 bg-white p-5"
      data-testid="question-frame-profile"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="question-frame-profile-heading" className="text-base font-bold text-gray-900">
          Arguments by frame
        </h2>
        <span className="text-xs text-gray-600">
          {profile.total_arguments} recurring point{profile.total_arguments === 1 ? '' : 's'}
          {profile.total_places > 0
            ? ` across ${profile.total_places} place${profile.total_places === 1 ? '' : 's'}`
            : ''}
        </span>
      </div>
      <p className="mt-1 text-xs text-gray-600">{NEUTRAL_LINE}</p>
      <ul className="mt-4 space-y-3">
        {profile.frames.map((f) => {
          const total = f.pro_members + f.con_members
          const proPct = total > 0 ? Math.round((f.pro_members / total) * 100) : 0
          const conPct = total > 0 ? 100 - proPct : 0
          return (
            <li key={f.frame_id} className="space-y-1">
              <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
                <span className="font-semibold text-gray-900">
                  {f.everyday_frame}
                  {f.frame_label && f.frame_label !== f.everyday_frame && (
                    <span className="ml-1.5 text-xs font-normal text-gray-600">({f.frame_label})</span>
                  )}
                </span>
                <span className="text-xs text-gray-700">
                  <span className="font-semibold text-green-800">For: {f.pro_members}</span>
                  {' · '}
                  <span className="font-semibold text-red-800">Against: {f.con_members}</span>
                </span>
              </div>
              {total > 0 && (
                <div
                  className="flex h-2 w-full overflow-hidden rounded-full bg-gray-100"
                  role="img"
                  aria-label={`${f.everyday_frame}: ${f.pro_members} for, ${f.con_members} against`}
                >
                  {proPct > 0 && <div className="bg-green-700" style={{ width: `${proPct}%` }} />}
                  {conPct > 0 && <div className="bg-red-700" style={{ width: `${conPct}%` }} />}
                </div>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
