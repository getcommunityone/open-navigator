// Home for a reader whose town is known, or who picked National (#5566): the feed, and beside it the next public meetings,
// the weekly email, how the town's officials voted (#5633), their towns, the ways into the rest of the site and their topics. On a
// phone the weekly email and the next meeting come under the first decision, the votes under the second, and the other cards
// after the feed.
import type { LocationData } from '../../contexts/LocationContext'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { feedScope, nationalInstead, placeSources, talkingAbout, type FeedSource } from '../../utils/feed'
import { expandStateName } from '../../utils/formatters'
import { ownTown, type MyTown } from '../../utils/myTowns'
import type { LiveStory } from '../../utils/storyNav'
import type { HomeTown } from '../home/HomeHero'
import MoneyMovesTeaser from '../MoneyMovesTeaser'
import VotesCard from '../place/VotesCard'
import Feed, { type OwnTab } from './Feed'
import { FollowCard, FollowedTopics, MyTownsCard, Shortcuts, SuggestedTopics } from './FeedRails'
import NextMeetings, { useNextMeetings, type NextTown } from './NextMeetings'
import type { ReaderFollows } from './useReaderFollows'
import WeeklyBox from './WeeklyBox'

/** Where the two columns become one (the page's own CSS changes at the same width). */
const NARROW = '(max-width: 899px)'

export default function HomeFeed({ params, sources, own, ownFailed, saved, town, townId, townPending, towns, reader, live, titles, askBlock = false, weeklyAsked, onWeekly }: {
  params: URLSearchParams
  sources: FeedSource[]
  own: OwnTab
  /** The reader's town couldn't be read just now. */
  ownFailed: boolean
  saved: LocationData | null
  /** The town the page is about, else the reader's own. */
  town: HomeTown | null
  /** Its record's id, when we hold one; `townPending` while it is looked up. */
  townId: string | undefined
  townPending: boolean
  towns: readonly MyTown[]
  reader: ReaderFollows
  live: readonly LiveStory[]
  titles: ReadonlyMap<string, string>
  /** Signed in, with no neighborhood saved yet (#6103). */
  askBlock?: boolean
  /** The reader pressed "Get weekly email" before they had a town: its box opens at the next step. */
  weeklyAsked: boolean
  onWeekly: () => void
}) {
  const narrow = useMediaQuery(NARROW)
  const scope = feedScope(params, sources)
  const place = scope.mode === 'all' ? scope.place : null
  // The meetings to come are the list's own places: the reader's towns, or the town, state or country in the address.
  const nextTowns: NextTown[] = scope.mode === 'following'
    ? placeSources(scope.sources).map((p) => ({ id: p.jurisdictionId, name: p.name }))
    : place?.city && townId ? [{ id: townId, name: `${place.city}, ${place.stateCode}` }] : []
  const waiting = Boolean(place?.city && townPending)
  const coming = useNextMeetings(nextTowns, place?.stateCode ?? null, !waiting)
  const next = waiting ? null : (
    <NextMeetings towns={nextTowns} stateName={place ? expandStateName(place.stateCode) : null} next={coming} shown={narrow ? 1 : undefined} />
  )
  // How the officials of the list's own town voted (#5633): the reader's town when the list has it, else the one it is held to.
  // A list of a whole state or the country names no town, so it has none.
  const voters = nextTowns.find((t) => t.id === townId) ?? nextTowns[0]
  const votes = voters && <VotesCard key={voters.id} placeId={voters.id} placeName={voters.name} />
  // What people are talking about is that same town's (#5831), and never its state's.
  const talking = talkingAbout(params, voters?.id ?? townId, Boolean(town) || placeSources(sources).length > 0)
  // The weekly email is second beside the feed, so its button is on the first screen (#5861). Before it stands the next meeting,
  // or how the officials voted when there is no meeting to go to (#5798).
  const [first, last] = coming.none ? [votes, next] : [next, votes]
  const weekly = <WeeklyBox town={town} placeId={townId} pending={townPending} asked={weeklyAsked} onAsk={onWeekly} />
  // Government spending follows the feed's place, else the reader's town.
  const spending = scope.mode === 'all' ? place : town ? { stateCode: town.stateCode, city: town.name } : null
  return (
    <div className="v9-feed">
      <div className="v9-center">
        <Feed
          scope={scope}
          params={params}
          sources={sources}
          own={own}
          askBlock={askBlock}
          notice={nationalInstead(params, scope, ownTown(saved), ownFailed)}
          between={{ afterFirst: narrow ? <>{weekly}{coming.none ? null : next}</> : null, afterSecond: narrow ? <>{votes}{coming.none ? next : null}</> : null, talking }}
        />
      </div>
      <aside className="v9-rail" aria-label="Next meetings, weekly email, how officials voted and more">
        {!narrow && first}
        {!narrow && weekly}
        {!narrow && last}
        <FollowCard>
          <MyTownsCard towns={towns} reader={reader} />
          <FollowedTopics reader={reader} titles={titles} />
          <SuggestedTopics live={live} reader={reader} />
        </FollowCard>
        <Shortcuts townId={townId} />
        <MoneyMovesTeaser
          national={!spending}
          stateCode={spending?.stateCode}
          city={spending?.city ?? undefined}
          county={spending && saved?.state === spending.stateCode ? saved?.county || undefined : undefined}
          placeLabel={spending ? spending.city || spending.stateCode : 'the U.S.'}
        />
      </aside>
    </div>
  )
}
