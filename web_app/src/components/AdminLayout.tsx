import { useOfferedProviders } from '../hooks/useOfferedProviders'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'
import { Activity, BarChart3, BookOpen, CheckCircle2, Database, Gauge, Globe, Inbox, Info, Link2, Newspaper, Search, Tags, Video, type LucideIcon } from 'lucide-react'
import { ADMIN_GROUPS, adminPlace } from '../utils/adminPaths'

/** #3487: the icon names ADMIN_GROUPS uses. */
const ICONS: Record<string, LucideIcon> = {
  activity: Activity,
  check: CheckCircle2,
  tags: Tags,
  search: Search,
  globe: Globe,
  video: Video,
  newspaper: Newspaper,
  database: Database,
  link: Link2,
  gauge: Gauge,
  inbox: Inbox,
  chart: BarChart3,
  book: BookOpen,
}
import { adminGuideHref } from '../utils/docsLinks'
import PageSkeleton from './loading/PageSkeleton'

function tabCls({ isActive }: { isActive: boolean }) {
  return [
    'inline-flex items-center gap-1.5 border-b-2 px-2.5 py-1.5 text-sm font-medium transition-colors',
    isActive
      ? 'border-teal-600 text-teal-800'
      : 'border-transparent text-slate-600 hover:border-slate-300 hover:text-slate-900',
  ].join(' ')
}

const ADMIN_SIGN_IN: readonly (readonly [string, string])[] = [
  ['google', 'Google'],
  ['facebook', 'Facebook'],
  ['github', 'GitHub'],
]

export default function AdminLayout() {
  // #4086: only the sign-in methods set up on this site.
  const offeredProviders = useOfferedProviders(ADMIN_SIGN_IN, (p) => p[0])
  const { pathname } = useLocation()
  const { user, isLoading, login } = useAuth()

  // Admin-only area: wait for auth to resolve. Someone not signed in gets the sign-in choices, and sign-in
  // returns them to the admin page they asked for (#2778); a signed-in non-admin is told and linked home.
  // This is a UX gate, not a security boundary — the underlying lighthouse/batch-job data endpoints are not
  // yet auth-protected.
  if (isLoading) {
    return (
      <div className="min-h-[calc(100dvh-4.25rem)] flex-1 page-bg">
        <PageSkeleton what="this page" />
      </div>
    )
  }
  if (!user) {
    return (
      <div className="flex min-h-[calc(100dvh-4.25rem)] flex-1 items-center justify-center page-bg px-4">
        <div className="w-full max-w-sm rounded-lg border border-slate-200 bg-white p-6 text-center shadow-sm">
          <h1 className="text-lg font-semibold text-slate-900">Sign in to open the admin area</h1>
          <p className="mt-1 text-sm text-slate-600">You'll come back to this page after signing in.</p>
          <div className="mt-4 flex flex-col gap-2">
            {offeredProviders.map(([provider, label]) => (
              <button
                key={provider}
                type="button"
                onClick={() => login(provider, window.location.href)}
                className="rounded-md border border-slate-300 px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50"
              >
                Continue with {label}
              </button>
            ))}
          </div>
        </div>
      </div>
    )
  }
  if (!user.is_admin) {
    return (
      <div className="flex min-h-[calc(100dvh-4.25rem)] flex-1 items-center justify-center page-bg px-4 text-center">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">This area is for site admins</h1>
          <p className="mt-1 text-sm text-slate-600">You're signed in, but your account isn't an admin account.</p>
          <Link to="/" className="mt-3 inline-block text-sm font-medium text-blue-700 hover:underline">
            Go to the home page
          </Link>
        </div>
      </div>
    )
  }
  const place = adminPlace(pathname)
  const guideHref = adminGuideHref(pathname)

  return (
    <div className="flex min-h-[calc(100dvh-4.25rem)] flex-1 flex-col page-bg">
      <div className="mx-auto flex w-full max-w-[1600px] flex-1 min-h-0 flex-col px-3 py-2 sm:px-4 md:px-5 md:py-3">
        <header className="shrink-0 rounded-lg border border-slate-300/80 bg-white px-3 py-2 shadow-sm sm:px-4 sm:py-2">
          <div className="flex items-start justify-between gap-3">
            <h1 className="text-lg font-semibold leading-tight text-slate-900 sm:text-xl">
              Admin
            </h1>
            {guideHref ? (
              <a
                href={guideHref}
                target="_blank"
                rel="noopener noreferrer"
                className="shrink-0 text-sm font-medium text-teal-800 hover:underline"
              >
                Guide ↗
              </a>
            ) : null}
          </div>
          {/* #3487: four groups as tabs with icons; the active group's pages as sub-tabs; one plain line per page. */}
          <nav className="mt-1.5 -mx-1 flex gap-1 overflow-x-auto px-1 pb-0.5 sm:mx-0 sm:flex-wrap sm:overflow-visible sm:px-0" aria-label="Admin sections" data-admin-groups="">
            {ADMIN_GROUPS.map((g) => {
              const Icon = ICONS[g.icon]
              const active = place?.group.key === g.key
              return (
                <Link
                  key={g.key}
                  to={g.pages[0].path}
                  aria-current={active ? 'page' : undefined}
                  data-admin-group={g.key}
                  className={`${tabCls({ isActive: active })} shrink-0 whitespace-nowrap`}
                >
                  <Icon aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                  {g.label}
                </Link>
              )
            })}
          </nav>
          {place && place.group.pages.length > 1 ? (
            <nav className="mt-1 flex gap-1 overflow-x-auto rounded-md bg-slate-50 p-1 sm:flex-wrap" aria-label={`${place.group.label} pages`} data-admin-pages="">
              {place.group.pages.map((pg) => {
                const Icon = ICONS[pg.icon]
                return (
                  <NavLink
                    key={pg.path}
                    to={pg.path}
                    data-admin-page={pg.path}
                    className={({ isActive }) =>
                      `inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded px-2.5 py-1 text-sm ${
                        isActive || place.page.path === pg.path ? 'bg-white font-medium text-teal-800 shadow-sm' : 'text-slate-600 hover:bg-white hover:text-slate-900'
                      }`
                    }
                  >
                    <Icon aria-hidden="true" className="h-3.5 w-3.5" strokeWidth={1.75} />
                    {pg.label}
                  </NavLink>
                )
              })}
            </nav>
          ) : null}
          {place ? (
            <p className="mt-1.5 flex items-start gap-1.5 text-xs leading-snug text-slate-700 sm:text-sm" data-admin-blurb="">
              <span>{place.page.blurb}</span>
              {place.page.source ? (
                <span className="inline-flex shrink-0 cursor-help text-slate-400" title={place.page.source} aria-label={`Source: ${place.page.source}`} role="img">
                  <Info aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
                </span>
              ) : null}
            </p>
          ) : null}
        </header>

        {/* Workspace: mid-slate so white cards read clearly. */}
        <div className="mt-2 min-h-0 min-w-0 flex-1 rounded-xl border border-stone-300 bg-stone-200/50 p-1.5 shadow-inner sm:mt-2 sm:p-2 md:p-2.5">
          <Outlet />
        </div>
      </div>
    </div>
  )
}
