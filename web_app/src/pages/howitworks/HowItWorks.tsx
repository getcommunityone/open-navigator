import { Link, useLocation } from 'react-router-dom'
import { carriedPlace } from '../../utils/headerPlace'
import { GUIDE_GROUPS, guideBySlug } from './guides'

/** The site's other pages that explain us or let you take part, all of which exist already. */
const MORE = [
  { label: 'About CommunityOne', to: '/about' },
  { label: 'Corrections and removals', to: '/corrections' },
  { label: 'Take action', to: '/explore' },
  { label: 'For developers', to: '/developers' },
  { label: 'Chat and contact', to: '/chat' },
]

/** `/how-it-works` (#4239): the guides, grouped, each with its own address. */
export default function HowItWorks() {
  const { pathname, search } = useLocation()
  const place = carriedPlace(pathname, new URLSearchParams(search))
  const carried = place
    ? `?${new URLSearchParams({ state: place.state, ...(place.city ? { city: place.city } : {}) }).toString()}`
    : ''
  return (
    <div className="mx-auto max-w-5xl px-4 py-10 text-slate-800 sm:px-6">
      <nav aria-label="Breadcrumb" className="mb-3 text-sm text-slate-600" data-testid="how-it-works-crumbs">
        <ol className="flex flex-wrap items-center gap-x-2">
          <li>
            <Link to={`/${carried}`} className="font-medium text-teal-800 underline underline-offset-2 hover:text-teal-950">
              Home
            </Link>
          </li>
          <li className="flex items-center gap-x-2">
            <span aria-hidden="true">/</span>
            <span aria-current="page" className="font-semibold text-slate-900">
              How it works
            </span>
          </li>
        </ol>
      </nav>
      <h1 className="text-3xl font-bold text-slate-900">How it works</h1>
      <p className="mt-3 max-w-2xl text-lg">
        We read the meetings most people can't get to, and show what was said, what was decided and how to have your say.
      </p>

      {GUIDE_GROUPS.map((group) => (
        <section key={group.title} className="mt-9" aria-label={group.title}>
          <h2 className="text-xl font-semibold text-slate-900">{group.title}</h2>
          <ul className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {group.slugs.map((slug) => {
              const guide = guideBySlug(slug)!
              return (
                <li key={slug}>
                  <Link
                    to={`/how-it-works/${slug}`}
                    className="block h-full rounded-xl border border-stone-200 bg-white p-4 no-underline hover:border-teal-600"
                  >
                    <span className="block font-bold text-teal-800">{guide.title}</span>
                    <span className="mt-1 block text-sm text-slate-700">{guide.summary}</span>
                  </Link>
                </li>
              )
            })}
          </ul>
        </section>
      ))}

      <nav className="mt-10 border-t border-stone-200 pt-5" aria-label="More about us">
        <ul className="flex flex-wrap gap-x-6 gap-y-2">
          {MORE.map((item) => (
            <li key={item.to}>
              <Link to={item.to} className="font-medium text-teal-800 underline">
                {item.label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  )
}
