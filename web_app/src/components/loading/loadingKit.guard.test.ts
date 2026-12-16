import { readFileSync, readdirSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// #3687: new loading states use the kit in this folder. This list is what still has its own, from before the kit; it only
// shrinks. The batches that clear it: web_docs/docs/development/loading-states.md.

/** A small green dot that pulses while something is live. It is a status, not a load, and it stays. */
const LIVE_DOTS = ['components/DeploymentPanel.tsx', 'pages/BatchJobStatusPage.tsx']

/** The kit's own circular spinner: the one place Tailwind's spin belongs. */
const KIT_SPINNER = 'components/loading/Spinner.tsx'

const STILL_TO_MOVE = [
  'components/AddressLookup.tsx',
  'components/ClaimProfile.tsx',
  'components/DecisionCardList.tsx',
  'components/FollowButton.tsx',
  'components/FollowTargetButton.tsx',
  'components/FollowTheMoney.tsx',
  'components/MeetingCardList.tsx',
  'components/MoneyGameModal.tsx',
  'components/OpenPublicaTranscript.tsx',
  'components/SocialStats.tsx',
  'components/StoryLenses.tsx', // its Live update dot stays; its grey boxes move
  'components/TopicMeetingList.tsx',
  'components/batch/DataSourcesPanel.tsx',
  'components/bills/MeetingBillLinks.tsx',
  'components/stance/KpiDrill.tsx',
  'components/stance/StoryVoteScreens.tsx',
  'pages/ApplicationLinksAdminPage.tsx',
  'pages/BatchDiscoverMissesPage.tsx',
  'pages/BillDetail.tsx',
  'pages/BodyDetail.tsx',
  'pages/DecisionDetail.tsx',
  'pages/EventBillDetail.tsx',
  'pages/FacebookMeetingsAdminPage.tsx',
  'pages/FeedSetup.tsx',
  'pages/GrantDetail.tsx',
  'pages/Home.tsx',
  'pages/HomeV9.tsx',
  'pages/JurisdictionsSearch.tsx',
  'pages/LighthouseReportPage.tsx',
  'pages/MeetingByVideo.tsx',
  'pages/MeetingChat.tsx',
  'pages/MeetingCompare.tsx',
  'pages/MeetingDetail.tsx',
  'pages/MeetingDocuments.tsx',
  'pages/MeetingKindsAdminPage.tsx',
  'pages/MoneyTalk.tsx',
  'pages/Nonprofits.tsx',
  'pages/NonprofitsHF.tsx',
  'pages/OpenPublicaMeeting.tsx',
  'pages/OrganizationPage.tsx',
  'pages/PeopleFinder.tsx',
  'pages/PersonDetail.tsx',
  'pages/PolicyMap.tsx',
  'pages/PolicyQuestionPage.tsx',
  'pages/PolicyQuestionsPage.tsx',
  'pages/ReadReviewPage.tsx',
  'pages/ThisWeek.tsx',
  'pages/TopicStory.tsx',
  'pages/UnifiedSearch.tsx',
  'utils/dataStory.ts',
]

const SRC = new URL('../../', import.meta.url)
const ONE_OFF = /\bLoading(?:…|\\u2026|\.\.\.)|\banimate-(?:spin|pulse)\b/
const withoutComments = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|\s)\/\/.*/g, '')

const found = readdirSync(SRC, { recursive: true, encoding: 'utf8' })
  .filter((f) => /\.tsx?$/.test(f) && !/\.test\.tsx?$/.test(f) && !f.startsWith('pages/design-lab/') && f !== KIT_SPINNER)
  .filter((f) => ONE_OFF.test(withoutComments(readFileSync(new URL(f, SRC), 'utf8'))))
  .sort()

describe('one loading kit (#3687)', () => {
  it('no new file writes its own bare "Loading…", spinner or pulse: use components/loading', () => {
    expect(found.filter((f) => !LIVE_DOTS.includes(f) && !STILL_TO_MOVE.includes(f))).toEqual([])
  })
  it('a file that has moved to the kit leaves the list, so it cannot come back', () => {
    expect([...STILL_TO_MOVE, ...LIVE_DOTS].filter((f) => !found.includes(f))).toEqual([])
  })
})
