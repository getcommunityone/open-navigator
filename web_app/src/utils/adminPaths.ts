/** Admin area base path (operational tools behind the logged-in profile menu). */
export const ADMIN_BASE = '/admin'

/** Lighthouse data-quality scores from bronze (paired with accessibility batches). */
export const ADMIN_LIGHTHOUSE_REPORT = '/admin/lighthouse-report'

/** YouTube caption / policy pipeline batch job progress (live from API). */
export const ADMIN_BATCH_JOBS = '/admin/batch-jobs'

/** Job-application links for data center projects (DC-1.3, #248). */
export const ADMIN_APPLICATION_LINKS = '/admin/application-links'

/** Jev meeting-kind review / not_government overrides (#668). */
export const ADMIN_MEETING_KINDS = '/admin/meeting-kinds'

/** Owner checks of the Claude meeting reads (#3106). */
export const ADMIN_READ_REVIEW = '/admin/read-review'

/** Data requests to publishers, tracked as GitHub issues (#2579). */
export const ADMIN_DATA_REQUESTS = '/admin/data-requests'

/**
 * Databricks (external) — the production Azure Databricks workspace
 * (`dbw-opennav-prod-eastus-001`) and the deployed Databricks App. These open
 * in a new tab and are surfaced only behind the admin-gated profile menu.
 */
export const DATABRICKS_WORKSPACE_URL = 'https://adb-7405608833986267.7.azuredatabricks.net'

/**
 * Deployed Databricks App URL (the running app itself, not the workspace manage
 * page): `https://<app-name>-<workspace-id>.<region>.azure.databricksapps.com/`.
 */
export const DATABRICKS_APP_URL = 'https://rag-chat-app-7405608833986267.7.azure.databricksapps.com/'

/** Google AI Mode website lookup for governments missing a website (#2766). */
export const ADMIN_WEBSITE_LOOKUP = '/admin/website-lookup'
export const ADMIN_FACEBOOK_MEETINGS = '/admin/facebook-meetings'

/** Website and YouTube coverage by kind of government, from the saved snapshot (#4146: moved from the Data explorer). */
export const ADMIN_JURISDICTION_QUALITY = '/admin/jurisdiction-quality'

/** Story screens left out because the record is missing or all one clear outcome (#1509; moved here by #4146). */
export const ADMIN_STORY_QUALITY = '/admin/story-quality'

/** Pasted Google News results saved as news stories (#3199). */
export const ADMIN_NEWS_REFRESH = '/admin/news-refresh'

/**
 * #3487 (owner, 13 Dec 2026: "we need them better organized … more tab subtabs"): the admin pages in four groups, each a tab
 * with an icon; the active group's pages are sub-tabs. `blurb` is the one plain line under the tabs; `source` (the table or
 * endpoint) goes behind the ⓘ. Every admin route is in exactly one group (AdminLayout.test.tsx checks it).
 */
export interface AdminPage {
  path: string
  label: string
  icon: string
  blurb: string
  source?: string
}

export interface AdminGroup {
  key: string
  label: string
  icon: string
  pages: AdminPage[]
}

export const ADMIN_GROUPS: AdminGroup[] = [
  {
    key: 'runs',
    label: 'Runs',
    icon: 'activity',
    pages: [
      {
        path: ADMIN_BATCH_JOBS,
        label: 'Batch jobs',
        icon: 'activity',
        blurb: 'Watch the caption and analysis runs as they happen, state by state. Click a place for each video.',
        source: 'Live from bronze.youtube_batch_job_runs via GET /api/batch-jobs/stream.',
      },
    ],
  },
  {
    key: 'review',
    label: 'Review',
    icon: 'check',
    pages: [
      {
        path: ADMIN_READ_REVIEW,
        label: 'Meeting reads',
        icon: 'check',
        blurb: 'Check what the meeting reads found, one item at a time: right, wrong or can’t tell.',
      },
      {
        path: ADMIN_MEETING_KINDS,
        label: 'Meeting kinds',
        icon: 'tags',
        blurb: 'Fix videos the screen wrongly marked as not a government meeting.',
        source: 'Jev not_government screens; overrides go to bronze.bronze_video_meeting_kind_override.',
      },
    ],
  },
  {
    key: 'find',
    label: 'Find by hand',
    icon: 'search',
    pages: [
      {
        path: ADMIN_WEBSITE_LOOKUP,
        label: 'Websites',
        icon: 'globe',
        blurb: 'Find the official website of governments that have none: open Google, paste its answer, check each site.',
      },
      {
        path: ADMIN_FACEBOOK_MEETINGS,
        label: 'Facebook meetings',
        icon: 'video',
        blurb: 'Save a government’s public meeting from Facebook, one video at a time, for the next read.',
        source: 'Rows go to bronze.bronze_manual_recording; audio to data/cache/manual_recordings/facebook.',
      },
      {
        path: ADMIN_NEWS_REFRESH,
        label: 'News',
        icon: 'newspaper',
        blurb: 'Run a Google News search for a topic and state, paste the results and save the stories.',
      },
    ],
  },
  {
    key: 'site',
    label: 'Site data',
    icon: 'database',
    pages: [
      {
        path: ADMIN_APPLICATION_LINKS,
        label: 'Job links',
        icon: 'link',
        blurb: 'Job application links for data center projects. A link not checked in 30 days shows as stale.',
        source: 'public.job_application_link.',
      },
      {
        path: ADMIN_LIGHTHOUSE_REPORT,
        label: 'Website scores',
        icon: 'gauge',
        blurb: 'Accessibility and speed scores for a government website.',
        source: 'The latest bronze.bronze_jurisdiction_website_lighthouse row for the URL you enter.',
      },
      {
        path: ADMIN_DATA_REQUESTS,
        label: 'Data requests',
        icon: 'inbox',
        blurb: 'Our requests to data publishers, API access requests and tech grants, and where each stands.',
      },
      {
        path: ADMIN_JURISDICTION_QUALITY,
        label: 'Data quality',
        icon: 'chart',
        blurb: 'How many governments have a website and a YouTube channel on record, and which are missing one.',
        source: 'The snapshot ingestion.jurisdictions.mapping.export_quality_json saves, and live lists from GET /api/jurisdiction-mapping/*.',
      },
      {
        path: ADMIN_STORY_QUALITY,
        label: 'Story quality',
        icon: 'book',
        blurb: 'Screens a story left out for a place because nothing is on record, or all of it is one clear outcome.',
      },
    ],
  },
]

/** The group and page a path belongs to (a page's own sub-paths count, e.g. /admin/batch-jobs/failures). */
export function adminPlace(pathname: string): { group: AdminGroup; page: AdminPage } | null {
  for (const group of ADMIN_GROUPS)
    for (const page of group.pages) if (pathname === page.path || pathname.startsWith(`${page.path}/`)) return { group, page }
  return null
}
