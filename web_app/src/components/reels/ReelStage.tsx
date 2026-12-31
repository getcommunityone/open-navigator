// One reel as a full card (#5520): the recording's still fills it, with the place, the headline and the vote on top and
// Previous, Details and Next at the bottom. The video is YouTube's own player, loaded only when the reader presses Play,
// and nothing covers it: the words being said are large under it (#5749). The topic is at the top, and the outcome with its vote
// under the headline it belongs to; Save and Follow are in Details (#5787). Map, Officials, Topics and Timeline open the Topic
// map of the clip's meeting (#5525). On a computer the whole meeting is beside the card, so Timeline isn't on it; on a phone
// Pause is beside Prev and Next while a clip plays (#5590).
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Pause, Play } from 'lucide-react'
import { formatDateOnly } from '../../lib/dates'
import { themeLabel } from '../../lib/themeLabel'
import { formatTimestamp } from '../../lib/timestamp'
import { outcomeLabel, outcomeTone, type OutcomeTone } from '../../utils/decisionOutcome'
import { CLIP_DATE, topicSaid, voteTally, type Reel, type Swipe } from '../../utils/reels'
import { MAP_TAB_LABEL, MAP_TABS, type MapTab } from '../../utils/reelMap'
import ClipCaptions from './ClipCaptions'
import FileReelPlayer, { type FilePlayerState, type FileReelPlayerHandle } from './FileReelPlayer'
import ReelDetails from './ReelDetails'
import ReelStill from './ReelStill'
import { ReelPeek, SwipeStamp } from './ReelSwipe'
import { TAB_ICON } from './map/tabIcons'
import { cardStyle, useCardSwipe } from './useCardSwipe'
import { clipPlayerUrl, useClipPlayer, type PlayerClock } from './useClipPlayer'

const NOOP = () => {}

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

export default function ReelStage({ reel, playing, following, position = null, canPrevious = false, canNext = true, arrows = false, wide = false, before, after, onPlay, onAction, onSaved, onMap, onTopic, onTopicSlug, topicSlug, onMoment, onMissing }: {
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
  /** Called when YouTube answers with its picture for a video that was removed or made private (#5785). */
  onMissing?: (reel: Reel) => void
}) {
  const [details, setDetails] = useState(false)
  const isFile = reel.player === 'file' && Boolean(reel.mediaUrl)
  const filePlayerRef = useRef<FileReelPlayerHandle>(null)
  const fileClock = useRef<PlayerClock | null>(null)
  const [fileState, setFileState] = useState<FilePlayerState>('running')
  const player = useClipPlayer(playing && !isFile, onPlay)
  const running = playing && (isFile ? fileState === 'running' : player.running)
  useEffect(() => {
    if (!playing) fileClock.current = null
  }, [playing])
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
  const Timeline = TAB_ICON.timeline
  // Following is for the clip's town; a clip whose record names none has no follow button.
  const town = reel.jurisdictionId ? reel.townName : null
  // On a short screen the buttons stay on the card and the words give way, sooner while the video takes its share of it.
  const shortHide = playing ? '[@media(max-height:720px)]:hidden' : '[@media(max-height:620px)]:hidden'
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
          {!playing && <ReelStill key={reel.videoId} videoId={reel.videoId} player={reel.player} mediaUrl={reel.mediaUrl} onMissing={onMissing ? () => onMissing(reel) : undefined} />}
          <SwipeStamp drag={drag} town={town} following={following} />
          <div className="relative flex min-h-[44px] shrink-0 items-start justify-between gap-2 px-4 pt-2" data-testid="reel-row">
            {topic && reel.theme ? (
              <div className="flex min-h-[44px] min-w-0 items-center" data-testid="reel-topic">
                {onTopic ? (
                  <button type="button" onClick={() => onTopic(reel.theme!)} aria-label={`${topic}: play this topic’s clips`} className="group flex min-h-[44px] min-w-0 items-center">
                    <span className={`${tag} group-hover:bg-[#134e4a]`}>{topic}</span>
                  </button>
                ) : (
                  <span className={tag}>{topic}</span>
                )}
              </div>
            ) : clipTopics.length > 0 ? (
              <div className="flex min-h-[44px] min-w-0 flex-wrap items-center gap-x-2" data-testid="reel-topic">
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
            ) : null}
            {reel.meetingId !== null && !wide && (
              <button type="button" onClick={() => onMap('timeline')} aria-haspopup="dialog" className="ml-auto inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-lg bg-stone-950/80 px-3 text-sm font-semibold text-white hover:bg-stone-950" data-testid="reel-timeline">
                <Timeline size={16} aria-hidden="true" />{MAP_TAB_LABEL.timeline}
              </button>
            )}
          </div>
          {playing ? (
            // Where the card is too short for all of it the player gives way, down to 180 px, so no button is cut off below it.
            <>
              <div className="relative mb-auto mt-auto aspect-video min-h-[180px] w-full shrink bg-black has-[+[data-testid=reel-captions]]:mb-0" data-testid="reel-player">
                {isFile ? (
                  <FileReelPlayer
                    key={reel.id}
                    ref={filePlayerRef}
                    clockRef={fileClock}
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
              <ClipCaptions
                key={reel.id}
                reel={reel}
                clock={isFile ? fileClock : player.clock}
                running={running}
                showOwnCaptions={isFile ? NOOP : player.showOwnCaptions}
              />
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
          <div className={`relative shrink-0 ${playing ? 'pt-2' : 'bg-gradient-to-t from-black/90 via-black/75 via-75% to-transparent pt-12'}`} data-testid="reel-words">
            <div className="flex items-baseline justify-between gap-3 px-4 text-sm">
              <p className="min-w-0 font-semibold">{[reel.place, formatDateOnly(reel.date, CLIP_DATE)].filter(Boolean).join(' · ')}</p>
              {position && <p className="sr-only" data-testid="reel-position">{position}</p>}
            </div>
            <h2 className={`mt-1 px-4 font-display text-[26px] font-bold leading-[1.15] sm:text-[30px] ${playing ? 'line-clamp-2 md:[@media(min-height:721px)_and_(max-height:800px)]:text-[22px] [@media(max-height:720px)]:text-[20px] [@media(max-height:620px)]:line-clamp-1' : 'line-clamp-4 [@media(max-height:620px)]:line-clamp-2 [@media(max-height:620px)]:text-[20px]'}`}>
              <Link to={reel.decisionUrl ?? reel.meetingUrl} className="underline-offset-4 hover:underline">{reel.headline}</Link>
            </h2>
            {/* The result never gives way: on a short screen or a long name, the body's name does. */}
            <div className="mx-4 mt-1.5 flex min-w-0 items-center gap-2 text-[15px] text-stone-200">
              {outcome && (
                <span
                  role="img"
                  aria-label={`Outcome: ${outcome}${tally ? `, ${reel.voteYes} to ${reel.voteNo}` : ''}`}
                  className="flex min-w-0 max-w-[75%] shrink-0 items-center gap-1.5"
                  data-testid="reel-outcome"
                >
                  <span className={`line-clamp-1 min-w-0 rounded-md px-2 py-0.5 text-sm font-bold ${TONE[outcomeTone(reel.outcome)]}`}>{outcome}</span>
                  {tally && <span className="shrink-0 font-bold text-white">{tally}</span>}
                </span>
              )}
              <p className={`min-w-0 ${reel.kind === 'topic' ? 'line-clamp-2' : 'line-clamp-1'} ${shortHide}`}>{under}</p>
            </div>
            {reel.meetingId !== null && (
              <div role="group" aria-label="Topic map" className="grid grid-cols-3 gap-1.5 px-4 pt-2.5" data-testid="reel-map-buttons">
                {MAP_TABS.filter((t) => t !== 'timeline').map((t) => {
                  const Icon = TAB_ICON[t]
                  return (
                    <button key={t} type="button" onClick={() => onMap(t)} aria-haspopup="dialog" className="flex min-h-[44px] flex-col items-center justify-center gap-0.5 rounded-lg border border-white/25 bg-black/50 text-[13px] font-semibold leading-none text-white hover:bg-[#292524]">
                      <Icon size={17} aria-hidden="true" />{MAP_TAB_LABEL[t]}
                    </button>
                  )
                })}
              </div>
            )}
            <div className={`grid ${playing ? 'grid-cols-4' : 'grid-cols-3'} gap-2 px-4 pb-4 pt-2 [@media(max-height:720px)]:pb-2 ${arrows ? 'md:grid-cols-1' : 'md:grid-cols-3'}`}>
              {!arrows && (
                <button type="button" onClick={() => onAction('previous')} disabled={!canPrevious} aria-label="Prev: the clip before" className={`${step} ${quiet}`}>
                  <ArrowLeft size={18} aria-hidden="true" />Prev
                </button>
              )}
              {/* At rest the picture's own Play button is the only one (#5787). */}
              {playing && (
                <button type="button" onClick={togglePlay} className={`${step} ${quiet} md:hidden`} data-testid="reel-play-pause">
                  {running ? <Pause size={16} fill="currentColor" aria-hidden="true" /> : <Play size={16} fill="currentColor" aria-hidden="true" />}
                  {running ? 'Pause' : 'Play'}
                </button>
              )}
              <button type="button" onClick={() => setDetails(true)} aria-haspopup="dialog" className={`${step} bg-[#0f766e] hover:bg-[#115e59]`}>Details</button>
              {!arrows && (
                <button type="button" onClick={() => onAction('next')} disabled={!canNext} aria-label="Next clip" className={`${step} ${quiet}`}>
                  Next<ArrowRight size={18} aria-hidden="true" />
                </button>
              )}
            </div>
          </div>
        </article>
      </div>
      {details && (
        <ReelDetails
          reel={reel}
          following={following}
          onFollow={
            town
              ? () => {
                  // The page answers (a notice, or how to sign in) where the sheet would cover it.
                  setDetails(false)
                  onAction('follow', true)
                }
              : undefined
          }
          onSaved={onSaved}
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
