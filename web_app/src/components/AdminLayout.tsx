import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'
import {
  ADMIN_APPLICATION_LINKS,
  ADMIN_BATCH_JOBS,
  ADMIN_DATA_REQUESTS,
  ADMIN_LIGHTHOUSE_REPORT,
  ADMIN_MEETING_KINDS,
  ADMIN_NEWS_REFRESH,
  ADMIN_READ_REVIEW,
  ADMIN_WEBSITE_LOOKUP,
  ADMIN_FACEBOOK_MEETINGS,
} from '../utils/adminPaths'
import { adminGuideHref } from '../utils/docsLinks'

function tabCls({ isActive }: { isActive: boolean }) {
  return [
    'inline-flex items-center gap-1.5 border-b-2 px-2.5 py-1.5 text-sm font-medium transition-colors',
    isActive
      ? 'border-teal-600 text-teal-800'
      : 'border-transparent text-slate-600 hover:border-slate-300 hover:text-slate-900',
  ].join(' ')
}

export default function AdminLayout() {
  const { pathname } = useLocation()
  const { user, isLoading, login } = useAuth()

  // Admin-only area: wait for auth to resolve. Someone not signed in gets the sign-in choices, and sign-in
  // returns them to the admin page they asked for (#2778); a signed-in non-admin is told and linked home.
  // This is a UX gate, not a security boundary — the underlying lighthouse/batch-job data endpoints are not
  // yet auth-protected.
  if (isLoading) {
    return (
      <div className="flex min-h-[calc(100dvh-4.25rem)] flex-1 items-center justify-center page-bg text-sm text-slate-600">
        Loading…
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
            {[
              ['google', 'Google'],
              ['facebook', 'Facebook'],
              ['github', 'GitHub'],
            ].map(([provider, label]) => (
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
  const onLighthouseReport =
    pathname === ADMIN_LIGHTHOUSE_REPORT || pathname.startsWith(`${ADMIN_LIGHTHOUSE_REPORT}/`)
  const onBatchJobs = pathname === ADMIN_BATCH_JOBS || pathname.startsWith(`${ADMIN_BATCH_JOBS}/`)
  const onApplicationLinks = pathname === ADMIN_APPLICATION_LINKS
  const onMeetingKinds =
    pathname === ADMIN_MEETING_KINDS || pathname.startsWith(`${ADMIN_MEETING_KINDS}/`)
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
          <p className="mt-0.5 max-w-[52rem] text-[11px] leading-snug text-slate-600 sm:text-xs">
            Operational tooling — live batch-job progress for the caption / analyze pipelines, meeting-kind
            review, application links, and data-quality Lighthouse scores.
          </p>
          <nav
            className="mt-1.5 -mx-1 flex gap-1 overflow-x-auto px-1 pb-0.5 sm:mx-0 sm:flex-wrap sm:overflow-visible sm:px-0"
            aria-label="Admin views"
            style={{ WebkitOverflowScrolling: 'touch' }}
          >
            <NavLink
              to={ADMIN_BATCH_JOBS}
              end
              className={({ isActive }) => `${tabCls({ isActive })} shrink-0 whitespace-nowrap`}
            >
              Batch jobs
            </NavLink>
            <NavLink
              to={ADMIN_MEETING_KINDS}
              end
              className={({ isActive }) => `${tabCls({ isActive })} shrink-0 whitespace-nowrap`}
            >
              Meeting kinds
            </NavLink>
            <NavLink
              to={ADMIN_READ_REVIEW}
              end
              className={({ isActive }) => `${tabCls({ isActive })} shrink-0 whitespace-nowrap`}
            >
              Read review
            </NavLink>
            <NavLink
              to={ADMIN_APPLICATION_LINKS}
              end
              className={({ isActive }) => `${tabCls({ isActive })} shrink-0 whitespace-nowrap`}
            >
              Application links
            </NavLink>
            <NavLink
              to={ADMIN_DATA_REQUESTS}
              end
              className={({ isActive }) => `${tabCls({ isActive })} shrink-0 whitespace-nowrap`}
            >
              Data requests
            </NavLink>
            <NavLink
              to={ADMIN_WEBSITE_LOOKUP}
              end
              className={({ isActive }) => `${tabCls({ isActive })} shrink-0 whitespace-nowrap`}
            >
              Website lookup
            </NavLink>
            <NavLink
              to={ADMIN_FACEBOOK_MEETINGS}
              end
              className={({ isActive }) => `${tabCls({ isActive })} shrink-0 whitespace-nowrap`}
            >
              Facebook meetings
            </NavLink>
            <NavLink
              to={ADMIN_NEWS_REFRESH}
              end
              className={({ isActive }) => `${tabCls({ isActive })} shrink-0 whitespace-nowrap`}
            >
              News refresh
            </NavLink>
            <NavLink
              to={ADMIN_LIGHTHOUSE_REPORT}
              end
              className={({ isActive }) => `${tabCls({ isActive })} shrink-0 whitespace-nowrap`}
            >
              Lighthouse report
            </NavLink>
          </nav>
          {onApplicationLinks && (
            <p className="mt-0.5 text-[10px] leading-snug text-slate-600 sm:text-[11px]" aria-live="polite">
              Job-application links for data center projects (`public.job_application_link`). Links not
              verified in 30 days are flagged Stale on the public page.
            </p>
          )}
          {onMeetingKinds && (
            <p className="mt-0.5 text-[10px] leading-snug text-slate-600 sm:text-[11px]" aria-live="polite">
              Troubleshoot Jev not_government screens: sort by probability and override false labels
              (`bronze.bronze_video_meeting_kind_override`).
            </p>
          )}
          {(onLighthouseReport || onBatchJobs) && (
            <p className="mt-0.5 text-[10px] leading-snug text-slate-600 sm:text-[11px]" aria-live="polite">
              {onLighthouseReport
                ? 'Scores and warnings are read from the latest `bronze.bronze_jurisdiction_website_lighthouse` row for the URL you enter (after accessibility lighthouse ingest).'
                : 'Live caption/analyze batch progress from Postgres (`bronze.youtube_batch_job_runs`) via SSE. Click a jurisdiction for per-video outcomes.'}
            </p>
          )}
        </header>

        {/* Workspace: mid-slate so white cards read clearly. */}
        <div className="mt-2 min-h-0 min-w-0 flex-1 rounded-xl border border-stone-300 bg-stone-200/50 p-1.5 shadow-inner sm:mt-2 sm:p-2 md:p-2.5">
          <Outlet />
        </div>
      </div>
    </div>
  )
}
