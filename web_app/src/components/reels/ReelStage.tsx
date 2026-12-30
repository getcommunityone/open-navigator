// One reel as a full card (#5520): the recording's still fills it, with the place, the headline and the vote on top and
// Previous, Details and Next at the bottom. The video is YouTube's own player, loaded only when the reader presses Play,
// and nothing covers it: the words being said are large under it (#5749). The outcome with its vote, Save and Follow are one row at the top of the card (#5475). Map,
// Officials, Topics and Timeline open the Topic map of the clip's meeting (#5525). On a computer the whole meeting is beside
// the card, so Timeline isn't on it; on a phone Play or Pause is beside Prev and Next (#5590).
import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Check, Pause, Play, UserPlus } from 'lucide-react'
import { formatDateOnly } from '../../lib/dates'
import { themeLabel } from '../../lib/themeLabel'
import { formatTimestamp } from '../../lib/timestamp'
import { outcomeLabel, outcomeTone, type OutcomeTone } from '../../utils/decisionOutcome'
import { CLIP_DATE, topicSaid, voteTally, type Reel, type Swipe } from '../../utils/reels'
import { MAP_TAB_LABEL, MAP_TABS, type MapTab } from '../../utils/reelMap'
import SaveDecisionButton from '../SaveDecisionButton'
import ClipCaptions from './ClipCaptions'
import FileReelPlayer, { type FilePlayerState, type FileReelPlayerHandle } from './FileReelPlayer'
import ReelDetails from './ReelDetails'
import ReelStill from './ReelStill'
import { ReelPeek, SwipeStamp } from './ReelSwipe'
import { TAB_ICON } from './map/tabIcons'
import { cardStyle, useCardSwipe } from './useCardSwipe'
import { clipPlayerUrl, useClipPlayer } from './useClipPlayer'

const pill = 'inline-flex min-h-[44px] min-w-0 items-center gap-1.5 rounded-full px-3 text-sm font-semibold'
const step = 'inline-flex min-h-[44px] items-center justify-center gap-1 rounded-full text-[15px] font-bold text-white md:gap-1.5'
const quiet = 'bg-[#292524] hover:bg-[#44403c] disabled:cursor-default disabled:text-stone-400 disabled:hover:bg-[#292524]'
const tag = 'line-clamp-1 rounded-full border border-teal-300/70 bg-stone-950 px-2.5 py-0.5 text-[13px] font-semibold text-teal-200'

/** The colours of the decision cards' outcome chip (components/place/StoryCard.css). */
const TONE: Record<OutcomeTone, string> = {
  approved: 'bg-[#bbf7d0] text-[#14532d]',
  held: 'bg-[#fde68a] text-[#451a03]',
  denied: 'bg-[#fecaca] text-[#7f1d1d]',
  neutral: 'bg-[#e7e5e4] text-[#1c1917]',
}

export default function ReelStage({ reel, playing, following, position = null, canPrevious = false, canNext = true, arrows = false, wide = false, before, after, onPlay, onAction, onSaved, onMap, onTopic, onTopicSlug, topicSlug, onMoment }: {
  reel: Reel
  playing: boolean
  following: boolean
  /** "3 of 2,325", or null when the list has no total. */
  position?: string | null
  canPrevious?: boolean
  canNext?: boolean
  /** The up and down buttons are beside the card, so it has no Prev and Next of its own. */
  arrows?: boolean
  /** The whole meeting is beside the card. */
  wide?: boolean
  /** The clips each side of this one, shown as the card is dragged up or down. */
  before?: Reel
  after?: Reel
  onPlay: () => void
  /** `stay` keeps the reader on this clip: the Follow button follows and stays, a right swipe follows and moves on. */
  onAction: (action: Exclude<Swipe, null>, stay?: boolean) => void
  onSaved?: (saved: boolean) => void
  onMap: (tab: MapTab) => void
  /** Plays the clips of the topic pressed. Without it the topic is plain words: its clips are the ones playing. */
  onTopic?: (theme: string) => void
  /** The same for a topic clip's topics, by their slugs. */
  onTopicSlug?: (slug: string) => void
  /** The slug of the topic whose clips are playing. */
  topicSlug?: string
  /** Plays another moment of the meeting, chosen in Details. */
  onMoment?: (reel: Reel) => void
}) {
  const [details, setDetails] = useState(false)
  const isFile = reel.player === 'file' && Boolean(reel.mediaUrl)
  const filePlayerRef = useRef<FileReelPlayerHandle>(null)
  const [fileState, setFileState] = useState<FilePlayerState>('running')
  const player = useClipPlayer(playing && !isFile, onPlay)
  const running = playing && (isFile ? fileState === 'running' : player.running)
  const togglePlay = () => {
    if (!playing) return onPlay()
    if (isFile) filePlayerRef.current?.toggle()
    else player.toggle()
  }
  const topic = themeLabel(reel.theme)
  const { drag, handlers } = useCardSwipe({
    canPrevious,
    canNext,
    onAction,
    // A tap on the picture plays it, as the button in its middle does.
    onTap: () => {
      if (!playing) onPlay()
    },
  })
  const outcome = outcomeLabel(reel.outcome)
  const tally = voteTally(reel.voteYes, reel.voteNo)
  // A topic clip is not a decision: its headline is the topic's name, never called a summary.
  const summary = reel.kind === 'topic' ? reel.headline : `Summary: ${reel.headline}`
  // Its own topic is that headline, so the name isn't said again: a small button plays the topic, unless its clips are
  // the ones playing. Its other topics keep their names. A decision clip shows no topics of this kind.
  const own = reel.kind === 'topic' ? (reel.topics.find((t) => t.name === reel.headline) ?? reel.topics[0]) : undefined
  const clipTopics = reel.kind === 'topic' ? reel.topics.filter((t) => t !== own || (onTopicSlug && t.slug !== topicSlug)) : []
  const under = [reel.bodyName, reel.kind === 'topic' ? topicSaid(reel) : 'Summary'].filter(Boolean).join(' · ')
  // Following is for the clip's town; a clip whose record names none has no follow button.
  const town = reel.jurisdictionId ? reel.townName : null
  // On a short screen the buttons stay on the card and the words give way, sooner while the video takes its share of it.
  const shortHide = playing ? '[@media(max-height:720px)]:hidden' : '[@media(max-height:620px)]:hidden'
  // The topic goes last: most phones are under 720 px high once the browser's own bars show.
  const topicHide = playing ? '[@media(max-height:650px)]:hidden md:[@media(max-height:720px)]:hidden' : '[@media(max-height:540px)]:hidden'
  return (
    <>
      <div className="relative h-full overflow-hidden md:rounded-2xl">
        <ReelPeek drag={drag} previous={before} next={after} />
        <article
          className="relative flex h-full select-none flex-col overflow-hidden bg-stone-950 text-white md:rounded-2xl"
          style={cardStyle(drag)}
          {...handlers}
          aria-label={`Clip: ${summary}`}
          data-testid="reel"
        >
          {!playing && <ReelStill videoId={reel.videoId} player={reel.player} />}
          <SwipeStamp drag={drag} town={town} following={following} />
          {/* One row when it fits; a long outcome beside a long town name puts the buttons on a second line, so neither is cut. */}
          <div className="relative flex shrink-0 flex-wrap items-center gap-x-2 gap-y-1 px-4 pb-2 pt-3 [@media(max-height:560px)]:flex-nowrap" data-testid="reel-row">
            {outcome && (
              <div
                role="img"
                aria-label={`Outcome: ${outcome}${tally ? `, ${reel.voteYes} to ${reel.voteNo}` : ''}`}
                className="flex min-w-0 max-w-full items-center gap-2"
                data-testid="reel-outcome"
              >
                <span className={`line-clamp-1 min-w-0 rounded-full px-2.5 py-1 text-sm font-bold ${TONE[outcomeTone(reel.outcome)]}`}>{outcome}</span>
                {tally && <span className="shrink-0 text-base font-bold">{tally}</span>}
              </div>
            )}
            <div className="ml-auto flex min-w-0 max-w-full items-center gap-2">
              {/* A topic clip has no decision page: it is saved as its meeting's page, at that second. */}
              <SaveDecisionButton entry={{ id: reel.kind === 'topic' ? reel.meetingUrl.slice(1) : reel.id, headline: reel.headline, place: reel.place, date: reel.date }} dark onChange={onSaved} />
              {town &&
                (following ? (
                  <span className={`${pill} border border-white/40 text-stone-200`} data-testid="reel-following">
                    <Check size={16} aria-hidden="true" className="shrink-0" />
                    <span className="line-clamp-1">Following {town}</span>
                  </span>
                ) : (
                  <button type="button" onClick={() => onAction('follow', true)} aria-label={`Follow ${town}`} className={`${pill} bg-[#0f766e] text-white`}>
                    <UserPlus size={16} aria-hidden="true" className="shrink-0" />
                    <span className="line-clamp-1">Follow {town}</span>
                  </button>
                ))}
            </div>
          </div>
          {playing ? (
            // Where the card is too short for all of it the player gives way, down to 180 px, so no button is cut off below it.
            <>
              <div className="relative mb-auto mt-auto aspect-video min-h-[180px] w-full shrink bg-black has-[+[data-testid=reel-captions]]:mb-0" data-testid="reel-player">
                {isFile ? (
                  <FileReelPlayer
                    key={reel.id}
                    ref={filePlayerRef}
                    src={reel.mediaUrl!}
                    start={reel.start}
                    end={reel.end}
                    title={`Video clip: ${summary}`}
                    onStateChange={setFileState}
                  />
                ) : (
                  <iframe
                    key={`${reel.id}-${player.take}`}
                    ref={player.frame}
                    title={`Video clip: ${summary}`}
                    src={clipPlayerUrl(reel)}
                    className="h-full w-full border-0"
                    allow="autoplay; encrypted-media; picture-in-picture"
                    allowFullScreen
                  />
                )}
              </div>
              {!isFile && <ClipCaptions key={reel.id} reel={reel} clock={player.clock} running={player.running} showOwnCaptions={player.showOwnCaptions} />}
            </>
          ) : (
            <div className="relative grid min-h-[72px] flex-1 place-items-center">
              <button
                type="button"
                onClick={onPlay}
                aria-label={`Play clip from ${formatTimestamp(reel.start)}`}
                className="grid h-16 w-16 place-items-center rounded-full border-2 border-white bg-[#0f766e] shadow-lg hover:bg-[#115e59]"
              >
                <Play size={28} fill="currentColor" aria-hidden="true" className="ml-1" />
              </button>
            </div>
          )}
          {/* Its own dark ground over the still, so the words read on a pale picture too. */}
          <div className={`relative shrink-0 ${playing ? 'pt-2' : `bg-gradient-to-t from-black/90 via-black/75 via-75% to-transparent ${topic || clipTopics.length > 0 ? 'pt-4 [@media(max-height:540px)]:pt-12' : 'pt-12'}`}`} data-testid="reel-words">
            {topic && reel.theme && (
              <div className={`flex min-h-[44px] items-center px-4 ${topicHide}`} data-testid="reel-topic">
                {onTopic ? (
                  <button type="button" onClick={() => onTopic(reel.theme!)} aria-label={`${topic}: play this topic’s clips`} className="group flex min-h-[44px] min-w-0 items-center">
                    <span className={`${tag} group-hover:bg-[#134e4a]`}>{topic}</span>
                  </button>
                ) : (
                  <span className={tag}>{topic}</span>
                )}
              </div>
            )}
            {clipTopics.length > 0 && (
              <div className={`flex min-h-[44px] flex-wrap items-center gap-x-2 px-4 ${topicHide}`} data-testid="reel-topic">
                {clipTopics.map((t) => {
                  const words = t === own ? 'More clips on this topic' : t.name
                  return onTopicSlug && t.slug !== topicSlug ? (
                    <button key={t.slug} type="button" onClick={() => onTopicSlug(t.slug)} aria-label={t === own ? `${words}: ${t.name}` : `${t.name}: play this topic’s clips`} className="group flex min-h-[44px] min-w-0 items-center">
                      <span className={`${tag} group-hover:bg-[#134e4a]`}>{words}</span>
                    </button>
                  ) : (
                    <span key={t.slug} className={tag}>{words}</span>
                  )
                })}
              </div>
            )}
            <div className="flex items-baseline justify-between gap-3 px-4 text-sm">
              <p className="min-w-0 font-semibold">{[reel.place, formatDateOnly(reel.date, CLIP_DATE)].filter(Boolean).join(' · ')}</p>
              {position && <p className="shrink-0 text-stone-200" data-testid="reel-position">{position}</p>}
            </div>
            <h2 className={`mt-1 px-4 font-display text-[26px] font-bold leading-[1.15] sm:text-[30px] ${playing ? 'line-clamp-2 md:[@media(min-height:721px)_and_(max-height:800px)]:text-[22px] [@media(max-height:720px)]:text-[20px] [@media(max-height:620px)]:line-clamp-1' : 'line-clamp-4 [@media(max-height:620px)]:line-clamp-2 [@media(max-height:620px)]:text-[20px]'}`}>
              <Link to={reel.decisionUrl ?? reel.meetingUrl} className="underline-offset-4 hover:underline">{reel.headline}</Link>
            </h2>
            <p className={`mx-4 mt-1.5 text-[15px] text-stone-200 ${reel.kind === 'topic' ? 'line-clamp-2' : 'line-clamp-1'} ${shortHide}`}>{under}</p>
            {reel.meetingId !== null && (
              <div role="group" aria-label="Topic map" className={`grid gap-1.5 px-4 pt-2.5 ${wide ? 'grid-cols-3' : 'grid-cols-4'}`} data-testid="reel-map-buttons">
                {MAP_TABS.filter((t) => !(wide && t === 'timeline')).map((t) => {
                  const Icon = TAB_ICON[t]
                  return (
                    <button key={t} type="button" onClick={() => onMap(t)} aria-haspopup="dialog" className="flex min-h-[44px] flex-col items-center justify-center gap-0.5 rounded-lg border border-white/25 bg-black/50 text-[13px] font-semibold leading-none text-white hover:bg-[#292524]">
                      <Icon size={17} aria-hidden="true" />{MAP_TAB_LABEL[t]}
                    </button>
                  )
                })}
              </div>
            )}
            <div className={`grid grid-cols-4 gap-2 px-4 pt-2 [@media(max-height:720px)]:pb-2 ${arrows ? 'md:grid-cols-1' : 'md:grid-cols-3'}`}>
              {!arrows && (
                <button type="button" onClick={() => onAction('previous')} disabled={!canPrevious} aria-label="Prev: the clip before" className={`${step} ${quiet}`}>
                  <ArrowLeft size={18} aria-hidden="true" />Prev
                </button>
              )}
              <button type="button" onClick={togglePlay} className={`${step} ${quiet} md:hidden`} data-testid="reel-play-pause">
                {running ? <Pause size={16} fill="currentColor" aria-hidden="true" /> : <Play size={16} fill="currentColor" aria-hidden="true" />}
                {running ? 'Pause' : 'Play'}
              </button>
              <button type="button" onClick={() => setDetails(true)} aria-haspopup="dialog" className={`${step} bg-[#0f766e] hover:bg-[#115e59]`}>Details</button>
              {!arrows && (
                <button type="button" onClick={() => onAction('next')} disabled={!canNext} aria-label="Next clip" className={`${step} ${quiet}`}>
                  Next<ArrowRight size={18} aria-hidden="true" />
                </button>
              )}
            </div>
            <p className={`px-4 py-2 text-center text-xs leading-snug text-stone-200 md:hidden ${shortHide}`}>
              {town ? `Swipe left to skip · right to follow ${town} (turns on its weekly email) · up for next` : 'Swipe left to skip · up for next'}
            </p>
            <p className="hidden px-4 py-2 text-center text-xs leading-snug text-stone-200 md:block">
              {town && <span className="block">Following {town} turns on its weekly email</span>}
              <span className={playing ? '[@media(max-height:780px)]:hidden' : '[@media(max-height:660px)]:hidden'}>Up and down arrow keys change the clip · Space plays it · M opens the Topic map</span>
            </p>
          </div>
        </article>
      </div>
      {details && (
        <ReelDetails
          reel={reel}
          onClose={() => setDetails(false)}
          onSkip={() => {
            setDetails(false)
            onAction('skip')
          }}
          onMoment={
            onMoment &&
            ((moment) => {
              setDetails(false)
              onMoment(moment)
            })
          }
        />
      )}
    </>
  )
}
