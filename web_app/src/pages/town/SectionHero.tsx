// Shared top-left hero card for every town section tab (Government, Schools, Public Safety, Community, Events,
// Meetings, Money), matching the Front Page newspaper hero look (#4347, #4788) with AI illustration credit.
import { Link } from 'react-router-dom'
import StoryPicture, { PictureCredit } from '../../components/StoryPicture'
import type { StoryPictureName } from '../../utils/storyPictures'

export default function SectionHero({
  picture,
  kicker,
  title,
  meta,
  to,
  externalHref,
  actionLabel,
  testId,
}: {
  picture: StoryPictureName
  kicker: string
  title: string
  meta?: string | null
  to?: string
  externalHref?: string | null
  actionLabel?: string
  testId?: string
}) {
  const titleNode = to ? (
    <Link to={to} className="hover:underline focus:outline-none focus-visible:underline">
      {title}
    </Link>
  ) : externalHref ? (
    <a href={externalHref} target="_blank" rel="noopener noreferrer" className="hover:underline focus:outline-none focus-visible:underline">
      {title}
    </a>
  ) : (
    title
  )

  return (
    <article
      className="relative overflow-hidden rounded-xl bg-gray-900 text-white shadow-sm"
      data-testid={testId ?? 'section-hero'}
    >
      <StoryPicture name={picture} sizes="(max-width: 1024px) 100vw, 720px" className="h-56 w-full sm:h-72" />
      <div
        aria-hidden="true"
        className="absolute inset-0 bg-gradient-to-t from-gray-950/90 via-gray-950/55 to-gray-950/35"
      />
      <div className="absolute inset-0 flex flex-col justify-between p-5 sm:p-6">
        <div className="max-w-2xl">
          <p className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-emerald-300">
            <span aria-hidden="true" className="inline-block h-0.5 w-4 rounded-full bg-emerald-400" />
            {kicker}
          </p>
          <h2 className="mt-2 font-serif text-2xl font-bold leading-tight text-white sm:text-3xl">
            {titleNode}
          </h2>
        </div>

        <div className="flex flex-wrap items-end justify-between gap-2 text-sm text-gray-100">
          <div className="min-w-0">
            {meta && <p className="text-gray-200">{meta}</p>}
            {actionLabel && to && (
              <Link to={to} className="mt-1 inline-block font-semibold text-emerald-200 underline underline-offset-2 hover:text-white">
                {actionLabel}
              </Link>
            )}
            {actionLabel && !to && externalHref && (
              <a
                href={externalHref}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-1 inline-block font-semibold text-emerald-200 underline underline-offset-2 hover:text-white"
              >
                {actionLabel}
              </a>
            )}
          </div>
          <p className="shrink-0 text-xs text-gray-200 [&_a]:underline [&_a]:underline-offset-2">
            <PictureCredit />
          </p>
        </div>
      </div>
    </article>
  )
}
