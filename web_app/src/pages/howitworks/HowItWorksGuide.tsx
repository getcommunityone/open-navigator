import { Link, useLocation, useParams } from 'react-router-dom'
import { carriedPlace } from '../../utils/headerPlace'
import { useDocumentTitle } from '../../utils/useDocumentTitle'
import { GUIDE_GROUPS, guideBySlug } from './guides'

/** `/how-it-works/:guide` (#4239): one guide, ending in one action. An unknown address says so and links back. */
export default function HowItWorksGuide() {
  const { guide: slug } = useParams()
  const { pathname, search } = useLocation()
  const place = carriedPlace(pathname, new URLSearchParams(search))
  const carried = place
    ? `?${new URLSearchParams({ state: place.state, ...(place.city ? { city: place.city } : {}) }).toString()}`
    : ''
  const guide = guideBySlug(slug)
  useDocumentTitle(guide?.title ?? 'Guide not found')

  if (!guide) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 text-slate-800">
        <h1 className="text-3xl font-bold text-slate-900">We don't have that guide</h1>
        <p className="mt-3">
          <Link to="/how-it-works" className="font-medium text-teal-800 underline">
            See all the guides
          </Link>
        </p>
      </div>
    )
  }

  const siblings = (GUIDE_GROUPS.find((g) => g.slugs.includes(guide.slug))?.slugs ?? []).filter((s) => s !== guide.slug)
  return (
    <article className="mx-auto max-w-3xl px-4 py-10 text-slate-800">
      <nav aria-label="Breadcrumb" className="text-sm text-slate-600">
        <ol className="flex flex-wrap items-center gap-x-2">
          <li>
            <Link to={`/${carried}`} className="font-medium text-teal-800 underline underline-offset-2 hover:text-teal-950">
              Home
            </Link>
          </li>
          <li className="flex items-center gap-x-2">
            <span aria-hidden="true">/</span>
            <Link to={`/how-it-works${carried}`} className="font-medium text-teal-800 underline underline-offset-2 hover:text-teal-950">
              How it works
            </Link>
          </li>
          <li className="flex items-center gap-x-2">
            <span aria-hidden="true">/</span>
            <span aria-current="page" className="font-semibold text-slate-900">
              {guide.title}
            </span>
          </li>
        </ol>
      </nav>
      <h1 className="mt-3 text-3xl font-bold text-slate-900">{guide.title}</h1>
      <p className="mt-3 text-lg">{guide.summary}</p>

      {guide.sections.map((section) => (
        <section key={section.heading} className="mt-7">
          <h2 className="text-xl font-semibold text-slate-900">{section.heading}</h2>
          <div className="mt-2 leading-relaxed">{section.body}</div>
        </section>
      ))}

      <p className="mt-9">
        <Link
          to={guide.action.to}
          className="inline-block rounded-full bg-[#0f766e] px-6 py-3 font-bold text-white no-underline hover:bg-[#115e59]"
        >
          {guide.action.label}
        </Link>
      </p>

      {siblings.length > 0 && (
        <nav className="mt-9 border-t border-stone-200 pt-5" aria-label="More guides">
          <ul className="flex flex-wrap gap-x-6 gap-y-2">
            {siblings.map((s) => (
              <li key={s}>
                <Link to={`/how-it-works/${s}`} className="font-medium text-teal-800 underline">
                  {guideBySlug(s)!.title}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      )}
    </article>
  )
}
