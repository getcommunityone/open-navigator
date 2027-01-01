import { lazy, useEffect } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Route, Routes, Navigate, useParams, useLocation } from 'react-router-dom'
import { useKeptFollow } from './hooks/useKeptFollow'
import { useStorySearchParams } from './hooks/useStorySearchParams'
import { canonicalStoryLocation } from './utils/storyPath'
import { activeSite } from './topicSites/topicSites'
import { tracer } from './instrumentation'
import Layout from './components/Layout'
import SkipLink from './components/SkipLink'
import HomeV9 from './pages/HomeV9'
import MapsPage from './pages/MapsPage'
const ReelsPage = lazy(() => import('./pages/ReelsPage'))
const WhatPeopleSay = lazy(() => import('./pages/WhatPeopleSay'))
const MeetingsPage = lazy(() => import('./pages/MeetingsPage'))
const PolicyQuestionsPage = lazy(() => import('./pages/PolicyQuestionsPage'))
const PolicyQuestionPage = lazy(() => import('./pages/PolicyQuestionPage'))
const BrowseTopics = lazy(() => import('./pages/BrowseTopics'))
const BrowseCauses = lazy(() => import('./pages/BrowseCauses'))
const DataCenters = lazy(() => import('./pages/DataCenters'))
const Nonprofits = lazy(() => import('./pages/Nonprofits'))
const Efile990Viewer = lazy(() => import('./pages/Efile990Viewer'))
const Settings = lazy(() => import('./pages/Settings'))
const PeopleFinder = lazy(() => import('./pages/PeopleFinder'))
const PersonDetail = lazy(() => import('./pages/PersonDetail'))
const NewsDetail = lazy(() => import('./pages/NewsDetail'))
import KeepQueryRedirect from './components/KeepQueryRedirect'
import { OLD_PAGE_REDIRECTS } from './data/oldPageRedirects'
import { ADMIN_JURISDICTION_QUALITY, ADMIN_STORY_QUALITY } from './utils/adminPaths'
const Profile = lazy(() => import('./pages/Profile'))
const Explore = lazy(() => import('./pages/Explore'))
const Events = lazy(() => import('./pages/Events'))
const Developers = lazy(() => import('./pages/Developers'))
const JurisdictionMappingQualityPage = lazy(() => import('./pages/JurisdictionMappingQualityPage'))
const StoryQualityPage = lazy(() => import('./pages/StoryQualityPage'))
const LighthouseReportPage = lazy(() => import('./pages/LighthouseReportPage'))
const BatchJobStatusPage = lazy(() => import('./pages/BatchJobStatusPage'))
const BatchFailureReasonsPage = lazy(() => import('./pages/BatchFailureReasonsPage'))
const BatchDiscoverMissesPage = lazy(() => import('./pages/BatchDiscoverMissesPage'))
const ApplicationLinksAdminPage = lazy(() => import('./pages/ApplicationLinksAdminPage'))
const MeetingKindsAdminPage = lazy(() => import('./pages/MeetingKindsAdminPage'))
const ReadReviewPage = lazy(() => import('./pages/ReadReviewPage'))
const WebsiteLookupAdminPage = lazy(() => import('./pages/WebsiteLookupAdminPage'))
const FacebookMeetingsAdminPage = lazy(() => import('./pages/FacebookMeetingsAdminPage'))
const NewsRefreshAdminPage = lazy(() => import('./pages/NewsRefreshAdminPage'))
const DataRequestsAdminPage = lazy(() => import('./pages/DataRequestsAdminPage'))
const Hackathons = lazy(() => import('./pages/Hackathons'))
const OpenSource = lazy(() => import('./pages/OpenSource'))
const About = lazy(() => import('./pages/About'))
const HowItWorksMoved = lazy(() => import('./pages/HowItWorksMoved'))
const Corrections = lazy(() => import('./pages/Corrections'))
const Research = lazy(() => import('./pages/Research'))
const TextAlerts = lazy(() => import('./pages/TextAlerts'))
const AdvocacyTopics = lazy(() => import('./pages/AdvocacyTopics'))
const UnifiedSearch = lazy(() => import('./pages/UnifiedSearch'))
const MeetingChat = lazy(() => import('./pages/MeetingChat'))
const JurisdictionsSearch = lazy(() => import('./pages/JurisdictionsSearch'))
const PolicyMap = lazy(() => import('./pages/PolicyMap'))
const DecisionsMapPage = lazy(() => import('./pages/DecisionsMapPage'))
const NearHomePage = lazy(() => import('./pages/NearHomePage'))
const WhoGovernsPage = lazy(() => import('./pages/WhoGovernsPage'))
const DecisionStancePage = lazy(() => import('./pages/DecisionStancePage'))
const CensusDrilldownMapPage = lazy(() => import('./pages/CensusDrilldownMapPage'))
import DataExplorerLayout from './components/DataExplorerLayout'
import AdminLayout from './components/AdminLayout'
const DataExplorerScorecardPage = lazy(() => import('./pages/DataExplorerScorecardPage'))
import LazyRouteBoundary from './components/LazyRouteBoundary'
import { loadDataStory, loadTopicStory, loadedStoryPage } from './utils/storyRoutePreload'
const BillDetail = lazy(() => import('./pages/BillDetail'))
const OrdinanceDetail = lazy(() => import('./pages/OrdinanceDetail'))
const ObituarySubmitPage = lazy(() => import('./pages/ObituarySubmitPage'))
const ObituaryDirectoryPage = lazy(() => import('./pages/ObituaryDirectoryPage'))
const ObituaryNoticePage = lazy(() => import('./pages/ObituaryNoticePage'))
const ObituaryOpenDataPage = lazy(() => import('./pages/ObituaryOpenDataPage'))
const GrantDetail = lazy(() => import('./pages/GrantDetail'))
const DecisionDetail = lazy(() => import('./pages/DecisionDetail'))
const MeetingDetail = lazy(() => import('./pages/MeetingDetail'))
const OpenPublicaMeeting = lazy(() => import('./pages/OpenPublicaMeeting'))
const MeetingByVideo = lazy(() => import('./pages/MeetingByVideo'))
const PlatformMeeting = lazy(() => import('./pages/PlatformMeeting'))
const TopicLinkRedirect = lazy(() => import('./pages/TopicLinkRedirect'))
const BodyDetail = lazy(() => import('./pages/BodyDetail'))
const CommunitySite = lazy(() => import('./pages/CommunitySite'))
// Your town pages (#4204): one frame, each tab its own address.
const TownLayout = lazy(() => import('./pages/town/TownLayout'))
const TownFrontPage = lazy(() => import('./pages/town/TownFrontPage'))
const TownMeetings = lazy(() => import('./pages/town/TownSections').then((m) => ({ default: m.TownMeetings })))
const TownGovernment = lazy(() => import('./pages/town/TownSections').then((m) => ({ default: m.TownGovernment })))
const TownMoney = lazy(() => import('./pages/town/TownSections').then((m) => ({ default: m.TownMoney })))
const TownCommunity = lazy(() => import('./pages/town/TownSections').then((m) => ({ default: m.TownCommunity })))
const AlertsPage = lazy(() => import('./pages/AlertsPage'))
const TownSchools = lazy(() => import('./pages/town/TownSchools')) // #4221
const TownPublicSafety = lazy(() => import('./pages/town/TownPublicSafety')) // #4225
const TownNews = lazy(() => import('./pages/town/TownNews')) // #4219
const TownEvents = lazy(() => import('./pages/town/TownEvents')) // #4223
const YourTown = lazy(() => import('./pages/town/YourTown'))
/** What `/money-and-talk` says while it waits for a town: what the town's Government tab shows (#4565). */
const MONEY_AND_TALK_ASK = {
  title: 'Money and talk',
  line: "Pick your town to see each subject's share of its spending next to its share of the decisions made in its meetings.",
}
const PartnersPage = lazy(() => import('./pages/PartnersPage'))
const ThisWeek = lazy(() => import('./pages/ThisWeek'))
const Unsubscribe = lazy(() => import('./pages/Unsubscribe'))
const NewsletterConfirm = lazy(() => import('./pages/NewsletterConfirm'))
const MeetingCompare = lazy(() => import('./pages/MeetingCompare'))
const EventBillDetail = lazy(() => import('./pages/EventBillDetail'))
import NotFound from './pages/NotFound'
import { DATA_EXPLORER_MAP_BASE, resolveMapLegacyRedirect } from './utils/dataExplorerPaths'
import { storyRoute } from './utils/topicStories'
import { recordLocation } from './lib/pageClose'
import { STORIES } from './utils/dataStory'
import { useTopicStories } from './hooks/useTopicStories'
import { useDocumentTitle } from './utils/useDocumentTitle'
import { cityLabel, stateName, storyPageTitle } from './utils/routeMeta'
import RouteMetaSync from './components/RouteMetaSync'
import { BoxFlightProvider } from './components/stance/BoxFlightProvider'

// Loaded only when its route is visited (#856): its fonts and chart code stay out of the main bundle, and a
// failure to load it cannot blank the rest of the site.
const DataExplorerMatrixPage = lazy(() => import('./pages/DataExplorerMatrixPage'))

/** Old route-based drill-down (`/map/state/13/...`, `/map/place/13/...`) is now in-page;
 * redirect those bookmarks to the unified `/map/us/{vintage}/{metric}` entry. */
function LegacyStatePlaceRedirect() {
  const { vintage, metric } = useParams<{ vintage: string; metric: string }>()
  const { search } = useLocation()
  const v = vintage ?? '2024'
  const m = metric ?? 'median_household_income'
  return <Navigate to={`${DATA_EXPLORER_MAP_BASE}/us/${v}/${m}${search}`} replace />
}

/** `/map-v2/...` was the staging URL while the new page lived alongside the old one. */
function MapV2AliasRedirect() {
  const { pathname, search } = useLocation()
  const next = pathname.replace(/^\/data-explorer\/map-v2/, DATA_EXPLORER_MAP_BASE)
  return <Navigate to={`${next}${search}`} replace />
}

/** Retired `/map-legacy/...` rollback routes redirect to the canonical `/map/...` routes (#1942). */
function MapLegacyAliasRedirect() {
  const { pathname, search } = useLocation()
  return <Navigate to={resolveMapLegacyRedirect(pathname, search)} replace />
}

/** Old bookmarked URLs used `/census-map/county/...`; national view is now state-level under Data explorer. */
function CensusCountyAliasRedirect() {
  const { vintage, metric } = useParams<{ vintage: string; metric: string }>()
  const { search } = useLocation()
  const v = vintage ?? '2024'
  const m = metric ?? 'median_household_income'
  return <Navigate to={`${DATA_EXPLORER_MAP_BASE}/us/${v}/${m}${search}`} replace />
}

function DataExplorerMapDefaultRedirect() {
  const { data, isError, isPending } = useQuery({
    queryKey: ['data-explorer-map-root-redirect'],
    queryFn: async (): Promise<string> => {
      const rm = await fetch('/data/census-map/manifest.json')
      if (!rm.ok) throw new Error('manifest')
      const manifest = (await rm.json()) as {
        vintage?: string
        vintages?: string[]
        metrics?: { slug: string }[]
      }
      const mv =
        Array.isArray(manifest.vintages) && manifest.vintages.length > 0
          ? manifest.vintages
          : manifest.vintage
            ? [manifest.vintage]
            : []
      let vintages = mv
      const rt = await fetch('/data/census-map/state_trends.json')
      if (rt.ok) {
        const t = (await rt.json()) as { vintages?: string[] }
        if (t.vintages?.length) vintages = t.vintages
      }
      const v = vintages.length ? vintages[vintages.length - 1]! : (manifest.vintage ?? '2024')
      const metric = manifest.metrics?.[0]?.slug ?? 'median_household_income'
      return `${DATA_EXPLORER_MAP_BASE}/us/${v}/${metric}`
    },
  })
  if (isPending) return <div className="p-8 text-slate-600">Loading map…</div>
  if (isError) return <Navigate to={`${DATA_EXPLORER_MAP_BASE}/us/2024/median_household_income`} replace />
  return <Navigate to={data!} replace />
}

/** Rewrites `/census-map/...` bookmarks to `/data-explorer/map/...`. */
function LegacyCensusMapRedirect() {
  const { pathname, search } = useLocation()
  if (pathname === '/census-map' || pathname === '/census-map/') {
    return <DataExplorerMapDefaultRedirect />
  }
  const path = pathname.replace(/^\/census-map/, DATA_EXPLORER_MAP_BASE)
  return <Navigate to={`${path}${search}`} replace />
}

/**
 * Emits a short `route.change` span on every navigation. Rendered inside the
 * Router so `useLocation()` is available. Attribute is the path only (no query
 * string) to keep cardinality bounded and avoid leaking search terms.
 */
function RouteChangeTracer() {
  const location = useLocation()
  // The trail lets Close (#1405) know the page before this one.
  recordLocation({ pathname: location.pathname, search: location.search })
  useEffect(() => {
    const span = tracer.startSpan('route.change', {
      attributes: { 'route.path': location.pathname },
    })
    span.end()
  }, [location.pathname])
  return null
}

// The challenge and the story pull in gsap and lenis, so they load on their own route chunks and no other page pays for them.
const DataStory = lazy(loadDataStory)
const TopicStory = lazy(loadTopicStory)
const BrowseAllTopics = lazy(() => import('./pages/BrowseAllTopics'))
const WhereTownsStand = lazy(() => import('./pages/WhereTownsStand'))
const OrganizationPage = lazy(() => import('./pages/OrganizationPage'))
const DataStories = lazy(() => import('./pages/DataStories'))

/**
 * The Data Center Challenge is retired (#981): its statements are asked in the story itself. `/challenge`,
 * `/challenge/:packId`, `/play` and `/play/:packId` go to the story for that topic, keeping the place in the URL.
 */
function ChallengeRedirect({ to = 'data-centers' }: { to?: string }) {
  const { search } = useLocation()
  return <Navigate to={`/stories/${to}${search}`} replace />
}

function PlayPackRedirect() {
  const { packId = 'data-centers' } = useParams()
  return <ChallengeRedirect to={encodeURIComponent(packId)} />
}

/** `/stories/:storyId` (#1133): the registry's stories (data centers) on DataStory, topic slugs on TopicStory. */
function StoryRoute() {
  const { storyId = '' } = useParams()
  const location = useLocation()
  // The tab names the story's topic (#1191): the registry's topic, else the curated topic's name from the catalog.
  const { stories } = useTopicStories()
  // `state` reads from the path (/stories/guns/alabama) or ?state= (#2216).
  const [params] = useStorySearchParams()
  const reg = STORIES[storyId]
  const topic = reg ? reg.topic : stories[storyId]?.title
  // The same title the server sends in the page's HTML (#1430): "Firearms in Alabama — Data story".
  useDocumentTitle(topic ? storyPageTitle(topic, cityLabel(params.get('city'), params.get('state')) ?? stateName(params.get('state'))) : 'Data story')
  const ready = loadedStoryPage()
  // #5254: a topic with its own site (off by default). Any `?screen=` link still opens the story.
  const site = activeSite(storyId, params)
  // #2216: the path form is canonical. ?state=XX (an old link, or the header's place pick) moves into the path, and a path
  // segment that isn't a state is dropped, in place (replace), keeping the navigation's state so a pick still remounts.
  const canonical = canonicalStoryLocation(location.pathname, location.search)
  if (canonical) return <Navigate to={`${canonical}${location.hash}`} replace state={location.state} />
  if (storyRoute(storyId) === 'data') {
    const Page = ready.data ?? DataStory
    return <Page site={site} />
  }
  const Topic = ready.topic ?? TopicStory
  return <Topic slug={storyId} site={site} />
}

function App() {
  useKeptFollow()
  return (
    <>
      <SkipLink />
      <RouteChangeTracer />
      <RouteMetaSync />
      <BoxFlightProvider>
      <Routes>
      {/* Home is the feed; Maps holds the data explorer and Data Stories. Both have their own header. */}
      <Route path="/" element={<HomeV9 />} />
      <Route path="/maps" element={<MapsPage />} />
      <Route path="/reels" element={<LazyRouteBoundary name="Reels"><ReelsPage /></LazyRouteBoundary>} />

      {/* All other pages with sidebar layout */}
      <Route path="/" element={<Layout />}>
        <Route path="explore" element={<Explore />} />
        <Route path="search" element={<UnifiedSearch />} />
        <Route path="chat" element={<MeetingChat />} />
        <Route path="jurisdictions" element={<JurisdictionsSearch />} />
        <Route path="people" element={<PeopleFinder />} />
        <Route path="person/:id" element={<PersonDetail />} />
        <Route path="policy-map" element={<PolicyMap />} />
        <Route path="decisions-map" element={<DecisionsMapPage />} />
        {/* One topic and place: what public speakers said, on both sides (#5567). */}
        <Route path="what-people-say" element={<LazyRouteBoundary name="What people are talking about"><WhatPeopleSay /></LazyRouteBoundary>} />
        {/* Does the city, the town or the county govern where a reader lives (#244)? */}
        <Route path="who-governs" element={<WhoGovernsPage />} />
        {/* What our records hold within a mile of a home; the address is never in the URL (#4216). */}
        <Route path="near-home" element={<NearHomePage />} />
        {/* Public comment by decision as diverging bars, net support first (#854). */}
        <Route path="decision-stance" element={<DecisionStancePage />} />
        <Route path="policy-questions" element={<PolicyQuestionsPage />} />
        <Route path="policy-question/:questionId" element={<PolicyQuestionPage />} />
        <Route path="browse-topics" element={<BrowseTopics />} />
        {/* Every main topic, last year against this year, in one animated dumbbell (#1343). */}
        <Route
          path="browse-topics/all"
          element={
            <LazyRouteBoundary name="Browse all topics">
              <BrowseAllTopics />
            </LazyRouteBoundary>
          }
        />
        {/* Where towns stand: per place and topic, how public speakers leaned (#1438). */}
        <Route
          path="where-towns-stand"
          element={
            <LazyRouteBoundary name="Compare communities">
              <WhereTownsStand />
            </LazyRouteBoundary>
          }
        />
        <Route path="browse-causes" element={<BrowseCauses />} />
        <Route path="data-centers" element={<DataCenters />} />
        <Route path="play" element={<ChallengeRedirect />} />
        <Route path="play/:packId" element={<PlayPackRedirect />} />
        <Route path="challenge" element={<ChallengeRedirect />} />
        <Route path="challenge/:packId" element={<PlayPackRedirect />} />
        <Route
          path="stories"
          element={
            <LazyRouteBoundary name="Data stories">
              <DataStories />
            </LazyRouteBoundary>
          }
        />
        {/* One route for every story (#1133): the registry's stories on DataStory, any curated topic on TopicStory. The
            optional state segment (#2216, /stories/guns/alabama) keeps one route, so a place change never remounts it. */}
        <Route
          path="stories/:storyId/:stateSlug?"
          element={
            <LazyRouteBoundary name="Data story">
              <StoryRoute />
            </LazyRouteBoundary>
          }
        />
        {/* Organization page (#1015). */}
        <Route
          path="organizations/:masterOrgId"
          element={
            <LazyRouteBoundary name="Organization">
              <OrganizationPage />
            </LazyRouteBoundary>
          }
        />
        {/* #4226: Money and Talk is on each town's Government tab now; old links open it there. */}
        <Route path="money-and-talk" element={<LazyRouteBoundary name="Your town"><YourTown section="government" ask={MONEY_AND_TALK_ASK} /></LazyRouteBoundary>} />
        <Route path="census-map/county/:vintage/:metric" element={<CensusCountyAliasRedirect />} />
        <Route path="census-map/*" element={<LegacyCensusMapRedirect />} />
        <Route path="data-explorer" element={<DataExplorerLayout />}>
          <Route index element={<DataExplorerMapDefaultRedirect />} />
          <Route path="scorecard" element={<DataExplorerScorecardPage />} />
          <Route
            path="matrix"
            element={
              <LazyRouteBoundary name="How states compare">
                <DataExplorerMatrixPage />
              </LazyRouteBoundary>
            }
          />
          {/* Data quality and Story quality are for admins only (#4146). Lighthouse report + batch jobs moved to the
              Admin area before them; keep old URLs working. */}
          <Route path="jurisdiction-quality" element={<KeepQueryRedirect to={ADMIN_JURISDICTION_QUALITY} />} />
          <Route path="story-quality" element={<KeepQueryRedirect to={ADMIN_STORY_QUALITY} />} />
          <Route path="lighthouse-report" element={<Navigate to="/admin/lighthouse-report" replace />} />
          <Route path="batch-jobs" element={<Navigate to="/admin/batch-jobs" replace />} />
          <Route path="map/us/:vintage/:metric" element={<CensusDrilldownMapPage />} />
          <Route path="map/state/:stateFips/:vintage/:metric" element={<LegacyStatePlaceRedirect />} />
          <Route path="map/place/:stateFips/:vintage/:metric" element={<LegacyStatePlaceRedirect />} />
          <Route path="map" element={<DataExplorerMapDefaultRedirect />} />
          {/* Legacy staging URLs while the drilldown lived alongside the old page.
              Anyone with a bookmark to /map-v2/... lands on the canonical /map/... now. */}
          <Route path="map-v2/*" element={<MapV2AliasRedirect />} />
          {/* Retired `/map-legacy/...` rollback routes redirect to canonical `/map/...` (#1942). */}
          <Route path="map-legacy/*" element={<MapLegacyAliasRedirect />} />
        </Route>
        {/* Admin area — operational tools, reachable from the logged-in profile menu. */}
        <Route path="admin" element={<AdminLayout />}>
          <Route index element={<Navigate to="/admin/batch-jobs" replace />} />
          <Route path="lighthouse-report" element={<LighthouseReportPage />} />
          <Route path="batch-jobs" element={<BatchJobStatusPage />} />
          <Route path="batch-jobs/failures" element={<BatchFailureReasonsPage />} />
          <Route path="batch-jobs/discover-misses" element={<BatchDiscoverMissesPage />} />
          <Route path="application-links" element={<ApplicationLinksAdminPage />} />
          <Route path="meeting-kinds" element={<MeetingKindsAdminPage />} />
          <Route path="read-review" element={<ReadReviewPage />} />
          <Route path="data-requests" element={<DataRequestsAdminPage />} />
          <Route path="website-lookup" element={<WebsiteLookupAdminPage />} />
          <Route path="facebook-meetings" element={<FacebookMeetingsAdminPage />} />
          <Route path="news-refresh" element={<NewsRefreshAdminPage />} />
          <Route path="jurisdiction-quality" element={<JurisdictionMappingQualityPage />} />
          <Route path="story-quality" element={<StoryQualityPage />} />
        </Route>
        <Route path="bill/:billId" element={<BillDetail />} />
        <Route path="ordinances/:ordinanceUid" element={<OrdinanceDetail />} />
        {/* Families submit a death notice for review (#3243). */}
        <Route
          path="obituaries/submit"
          element={
            <LazyRouteBoundary name="Submit a death notice">
              <ObituarySubmitPage />
            </LazyRouteBoundary>
          }
        />
        {/* The public obituary directory, notice page and open-data page (#3244). */}
        <Route path="obituaries" element={<LazyRouteBoundary name="Obituaries"><ObituaryDirectoryPage /></LazyRouteBoundary>} />
        <Route path="obituaries/open-data" element={<LazyRouteBoundary name="Obituaries open data"><ObituaryOpenDataPage /></LazyRouteBoundary>} />
        <Route path="obituaries/:slug" element={<LazyRouteBoundary name="Obituary"><ObituaryNoticePage /></LazyRouteBoundary>} />
        <Route path="grants/:id" element={<GrantDetail />} />
        <Route path="efile990" element={<Efile990Viewer />} />
        <Route path="efile990/:objectId" element={<Efile990Viewer />} />
        <Route path="decisions/:id" element={<DecisionDetail />} />
        {/* What is coming up and what past meetings decided, by state (#5596). */}
        <Route path="meetings" element={<LazyRouteBoundary name="Meetings"><MeetingsPage /></LazyRouteBoundary>} />
        <Route path="meetings/:id" element={<MeetingDetail />} />
        {/* Open Publica meetings: summary, transcript and links (#2191). */}
        <Route path="meetings/openpublica/:meetingId" element={<OpenPublicaMeeting />} />
        {/* A recording with no analyzed meeting: video on top, whatever summary we hold below (#3069). */}
        <Route path="meetings/video/:videoId" element={<MeetingByVideo />} />
        {/* A meeting read from a meeting platform, with its Vimeo recording (#5915). */}
        <Route path="meetings/platform/:platformMeetingId" element={<PlatformMeeting />} />
        <Route path="news/:newsStoryId" element={<NewsDetail />} />
        <Route path="bodies/:bodyId" element={<BodyDetail />} />
        <Route path="community/:jurisdictionId" element={<CommunitySite />} />
        <Route path="your-town" element={<LazyRouteBoundary name="Your town"><YourTown /></LazyRouteBoundary>} />
        <Route path="jurisdiction/:jurisdictionId" element={<LazyRouteBoundary name="Your town"><TownLayout /></LazyRouteBoundary>}>
          <Route index element={<TownFrontPage />} />
          <Route path="meetings" element={<TownMeetings />} />
          <Route path="government" element={<TownGovernment />} />
          <Route path="money" element={<TownMoney />} />
          <Route path="community" element={<TownCommunity />} />
          <Route path="news" element={<TownNews />} />
          <Route path="events" element={<TownEvents />} />
          <Route path="schools" element={<TownSchools />} />
          <Route path="public-safety" element={<TownPublicSafety />} />
        </Route>
        {/* Our Town Weekly, the weekly edition (#3514, #4213): latest, a given week, or the header's saved place. */}
        <Route path="this-week" element={<ThisWeek />} />
        <Route element={<LazyRouteBoundary name="Your town"><TownLayout /></LazyRouteBoundary>}>
          <Route path="this-week/:jurisdictionId" element={<ThisWeek />} />
          <Route path="this-week/:jurisdictionId/:weekStart" element={<ThisWeek />} />
        </Route>
        <Route
          path="jurisdiction/:jurisdictionId/meetings/:eventMeetingId/compare"
          element={<MeetingCompare />}
        />
        <Route path="bills/:id" element={<EventBillDetail />} />
        <Route path="nonprofits" element={<Nonprofits />} />
        <Route path="profile" element={<Profile />} />
        <Route path="settings" element={<Settings />} />
        {/* The signed-in reader's alerts on the website (#4295). */}
        <Route path="alerts" element={<LazyRouteBoundary name="Your alerts"><AlertsPage /></LazyRouteBoundary>} />
        {/* Stop links in every email (#3576): what the link stops, one button, then a confirmation. No sign-in. */}
        <Route path="unsubscribe" element={<Unsubscribe />} />
        <Route path="newsletter/confirm" element={<NewsletterConfirm />} />
        <Route path="events" element={<Events />} />
        <Route path="developers" element={<Developers />} />
        <Route
          path="build/jurisdiction-mapping-quality"
          element={<KeepQueryRedirect to={ADMIN_JURISDICTION_QUALITY} />}
        />
        <Route path="hackathons" element={<Hackathons />} />
        <Route path="opensource" element={<OpenSource />} />
        <Route path="about" element={<About />} />
        <Route path="corrections" element={<Corrections />} />
        <Route path="research" element={<Research />} />
        <Route path="partners" element={<LazyRouteBoundary name="Partners"><PartnersPage /></LazyRouteBoundary>} />
        {/* What text alerts are and how to sign up, readable without an account: the carriers review it (#4290). */}
        <Route path="text-alerts" element={<TextAlerts />} />
        <Route path="how-it-works" element={<HowItWorksMoved />} />
        <Route path="how-it-works/:guide" element={<HowItWorksMoved />} />
        <Route path="advocacy-topics" element={<AdvocacyTopics />} />
      </Route>
      
      {/* Old addresses that now open another page, each keeping its query (#4211) */}
      {OLD_PAGE_REDIRECTS.map(({ from, to, params, rename, hash }) => (
        <Route key={from} path={from} element={<KeepQueryRedirect to={to} params={params} rename={rename} hash={hash} />} />
      ))}

      {/* Old search links to a meeting topic open its decision or meeting (#4282) */}
      <Route path="topics/:topicId" element={<LazyRouteBoundary name="Topic"><TopicLinkRedirect /></LazyRouteBoundary>} />

      {/* 404 Page - Catch all unmatched routes */}
      <Route path="*" element={<NotFound />} />
      </Routes>
      </BoxFlightProvider>
    </>
  )
}

export default App
