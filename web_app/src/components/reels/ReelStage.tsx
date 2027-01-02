// One reel as a full card (#5520): the recording's still fills it, with the place, the headline and the vote on top and
// Previous, Details and Next at the bottom. The video is YouTube's own player, loaded only when the reader presses Play,
// and nothing covers it: the words being said are large under it (#5749). The topic is at the top, and the outcome with its vote
// under the headline it belongs to; Save and Follow are in Details (#5787). Map, Officials, Topics and Timeline open the Topic
// map of the clip's meeting (#5525). On a computer the whole meeting is beside the card, so Timeline isn't on it; on a phone
// Pause is beside Prev and Next while a clip plays (#5590).
import { useLayoutEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Pause, Play, RotateCcw, RotateCw, Undo2 } from 'lucide-react'
import { formatDateOnly } from '../../lib/dates'
import { themeLabel } from '../../lib/themeLabel'
import { formatTimestamp } from '../../lib/timestamp'
import { vimeoEmbedUrl } from '../../lib/vimeoEmbed'
import { outcomeLabel, outcomeTone, type OutcomeTone } from '../../utils/decisionOutcome'
import { CLIP_DATE, topicSaid, viralBadgeLabel, VIRAL_CATEGORY_LABEL, voteTally, type Reel, type Swipe } from '../../utils/reels'
import { MAP_TAB_LABEL, MAP_TABS, type MapTab } from '../../utils/reelMap'
import ClipCaptions from './ClipCaptions'
import ClipEnd from './ClipEnd'
import FileReelPlayer, { type FilePlayerState, type FileReelPlayerHandle } from './FileReelPlayer'
import ReelDetails from './ReelDetails'
import ReelStill from './ReelStill'
import { ReelPeek, SwipeStamp } from './ReelSwipe'
import { TAB_ICON } from './map/tabIcons'
import { cardStyle, useCardSwipe } from './useCardSwipe'
import { useClipPlayer, type PlayerClock } from './useClipPlayer'

const NOOP = () => {}

const step = 'inline-flex min-h-[44px] items-center justify-center gap-1 rounded-full text-[15px] font-bold text-white md:gap-1.5'
const quiet = 'bg-[#292524] hover:bg-[#44403c] disabled:cursor-default disabled:text-stone-400 disabled:hover:bg-[#292524]'
const skipBy = 'inline-flex h-11 shrink-0 items-center gap-1 rounded-full bg-[#292524] px-3 text-[13px] font-bold text-white hover:bg-[#44403c]'
const tagBase = 'line-clamp-1 rounded-full border px-2.5 py-0.5 text-[13px] font-semibold'
const tag = `${tagBase} border-teal-300/70 bg-stone-950 text-teal-200`
const viralTag = `${tagBase} border-amber-300 bg-amber-300 font-bold text-stone-950 hover:bg-amber-200 no-underline`

/** The colours of the two sides, as on the map and in the reels we export. */
const SIDE_TAG = { for: 'border-[#bbf7d0] bg-[#166534] text-white', against: 'border-[#fecaca] bg-[#991b1b] text-white' } as const

/** The colours of the decision cards' outcome chip (components/place/StoryCard.css). */
const TONE: Record<OutcomeTone, string> = {
  approved: 'bg-[#bbf7d0] text-[#14532d]',
  held: 'bg-[#fde68a] text-[#451a03]',
  denied: 'bg-[#fecaca] text-[#7f1d1d]',
  neutral: 'bg-[#e7e5e4] text-[#1c1917]',
}

export default function ReelStage({ reel, playing, following, position = null, canPrevious = false, canNext = true, canPreviousMeeting = false, canNextMeeting = true, wide = false, before, after, meetingBefore, meetingAfter, onPlay, onAction, onSaved, onMap, onTopic, onTopicSlug, topicSlug, onMoment, upNext, onUpNext, holdNext = false, backTo, onBack }: {
  reel: Reel
  playing: boolean
  following: boolean
  /** "3 of 2,325", or null when the list has no total. */
  position?: string | null
  /** A clip before or after this one, the meeting's own first: Prev and Next, and a swipe sideways. */
  canPrevious?: boolean
  canNext?: boolean
  /** A meeting before or after this one: a swipe down or up. */
  canPreviousMeeting?: boolean
  canNextMeeting?: boolean
  /** The whole meeting is beside the card. */
  wide?: boolean
  /** The clips Prev and Next go to, shown as the card is dragged sideways. */
  before?: Reel
  after?: Reel
  /** The clips of the meetings before and after, shown as the card is dragged down or up. */
  meetingBefore?: Reel
  meetingAfter?: Reel
  onPlay: () => void
  /** `stay` keeps the reader on this clip, as the Follow button does. */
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
  /** What plays when this clip ends; null at the end of the list. */
  upNext?: { reel: Reel; inMeeting: boolean; otherSide?: boolean } | null
  onUpNext?: (pressed: boolean) => void
  /** Something of the page's is up with the card: the next clip waits to be pressed for. */
  holdNext?: boolean
  /** The headline of the clip the reader was on before this one, and the way back to it. */
  backTo?: string | null
  onBack?: () => void
}) {
  const [details, setDetails] = useState(false)
  const isFile = reel.player === 'file' && Boolean(reel.mediaUrl)
  const vimeoSrc = reel.player === 'vimeo' ? vimeoEmbedUrl(reel.mediaUrl, reel.start) : null
  const isVimeo = Boolean(vimeoSrc)
  const filePlayerRef = useRef<FileReelPlayerHandle>(null)
  const fileClock = useRef<PlayerClock | null>(null)
  const [fileState, setFileState] = useState<FilePlayerState>('running')
  // The card stays while its clip changes under a playing video, so nothing of the last clip carries over.
  const [clipId, setClipId] = useState(reel.id)
  // The reader moved about, or kept watching: the recording is past the clip, and the captions go with it.
  const [wentOn, setWentOn] = useState(false)
  if (clipId !== reel.id) {
    setClipId(reel.id)
    setDetails(false)
    setFileState('running')
    setWentOn(false)
  }
  if (!playing && wentOn) setWentOn(false)
  const player = useClipPlayer(playing && !isFile && !isVimeo, onPlay, reel)
  const running = playing && (isFile ? fileState === 'running' : isVimeo ? true : player.running)
  // Cleared before the captions read it: the card stays from clip to clip, and this time is the last clip's.
  useLayoutEffect(() => {
    fileClock.current = null
  }, [playing, reel.id])
  const ended = playing && (isFile ? fileState === 'ended' : player.ended)
  // A file player that is gone says nothing: the next one starts as running, not as the last one ended.
  if (!playing && fileState !== 'running') setFileState('running')
  const refused = playing && !isFile && !isVimeo && player.refused
  const again = () => {
    setWentOn(false)
    if (isFile) filePlayerRef.current?.replay()
    else player.toggle()
  }
  const keepWatching = () => {
    setWentOn(true)
    if (isFile) filePlayerRef.current?.keepWatching()
    else player.keepWatching()
  }
  const skip = (by: number) => {
    if (isFile ? filePlayerRef.current?.seek(by) : player.seek(by)) setWentOn(true)
  }
  const togglePlay = () => {
    if (!playing) return onPlay()
    if (ended) return again()
    if (isFile) filePlayerRef.current?.toggle()
    else player.toggle()
  }
  const topic = themeLabel(reel.theme)
  const { drag, landed, handlers } = useCardSwipe({
    canPrevious,
    canNext,
    canPreviousMeeting,
    canNextMeeting,
    onAction,
    // A tap on the picture plays it, as the button in its middle does.
    onTap: () => {
      if (!playing) onPlay()
    },
  })
  const outcome = outcomeLabel(reel.outcome)
  const tally = voteTally(reel.voteYes, reel.voteNo)
  // Topic and viral clips are not decisions: their headlines are never called summaries.
  const summary = reel.kind === 'decision' ? `Summary: ${reel.headline}` : reel.headline
  const viralLabel = reel.viralCategory ? VIRAL_CATEGORY_LABEL[reel.viralCategory] ?? null : null
  // Its own topic is that headline, so the name isn't said again: a small button plays the topic, unless its clips are
  // the ones playing. Its other topics keep their names. A decision or viral clip shows no topic buttons of this kind.
  const own = reel.kind === 'topic' ? (reel.topics.find((t) => t.name === reel.headline) ?? reel.topics[0]) : undefined
  const clipTopics = reel.kind === 'topic' ? reel.topics.filter((t) => t !== own || (onTopicSlug && t.slug !== topicSlug)) : []
  const under = [
    reel.decidedDate && `Decided ${formatDateOnly(reel.decidedDate, CLIP_DATE)}`,
    reel.bodyName,
    reel.kind === 'topic' ? topicSaid(reel) : reel.kind === 'viral' ? viralLabel : reel.kind === 'side' ? null : 'Summary',
  ].filter(Boolean).join(' · ')
  const Timeline = TAB_ICON.timeline
  // Following is for the clip's town; a clip whose record names none has no follow button.
  const town = reel.jurisdictionId ? reel.townName : null
  // On a short screen the buttons stay on the card and the words give way, sooner while the video takes its share of it.
  const shortHide = playing ? '[@media(max-height:720px)]:hidden' : '[@media(max-height:620px)]:hidden'
  return (
    <>
      <div className="relative h-full overflow-hidden md:rounded-2xl">
        <ReelPeek drag={drag} previous={before} next={after} previousMeeting={meetingBefore} nextMeeting={meetingAfter} />
        <article
          className="relative flex h-full select-none flex-col overflow-hidden bg-stone-950 text-white md:rounded-2xl"
          style={cardStyle(drag, landed)}
          {...handlers}
          aria-label={`Clip: ${summary}`}
          data-testid="reel"
        >
          {!playing && <ReelStill id={reel.id} videoId={reel.videoId} player={reel.player} mediaUrl={reel.mediaUrl} side={reel.side} />}
          <SwipeStamp drag={drag} sameMeeting={{ next: after?.meetingId != null && after.meetingId === reel.meetingId, previous: before?.meetingId != null && before.meetingId === reel.meetingId }} />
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
            ) : reel.kind === 'viral' ? (
              <div className="flex min-h-[44px] min-w-0 flex-wrap items-center gap-2" data-testid="reel-viral-badge">
                <Link to="/reels?kinds=viral" className={viralTag}>{viralBadgeLabel(reel.viralViewCount)}</Link>
              </div>
            ) : reel.side && reel.sideLabel ? (
              <div className="flex min-h-[44px] min-w-0 flex-wrap items-center gap-x-2" data-testid="reel-side">
                <span className={`${tagBase} ${SIDE_TAG[reel.side]}`}>{reel.sideLabel}</span>
                {upNext?.otherSide && <span className="text-[13px] font-semibold text-white [text-shadow:0_1px_3px_#000]">Next: the other side</span>}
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
                    offset={reel.mediaOffset}
                    title={`Video clip: ${summary}`}
                    onStateChange={setFileState}
                  />
                ) : isVimeo ? (
                  <iframe
                    key={reel.id}
                    title={`Video clip: ${summary}`}
                    src={vimeoSrc!}
                    className="h-full w-full border-0"
                    allow="autoplay; fullscreen; picture-in-picture"
                    allowFullScreen
                    data-testid="reel-vimeo-player"
                  />
                ) : refused ? (
                  <div role="alert" className="flex h-full w-full flex-col items-center justify-center gap-3 px-4 text-center text-[15px] text-stone-200" data-testid="reel-refused">
                    <p>YouTube won’t play this video here.</p>
                    <a href={`https://www.youtube.com/watch?v=${encodeURIComponent(reel.videoId)}&t=${Math.floor(reel.start)}s`} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-[44px] items-center rounded-full bg-[#0f766e] px-5 font-semibold text-white no-underline hover:bg-[#115e59]">Watch on YouTube</a>
                  </div>
                ) : (
                  <iframe
                    key={player.take}
                    ref={player.frame}
                    title={`Video clip: ${summary}`}
                    src={player.src}
                    // Ended, it is put away for the box to take its place: YouTube allows nothing in front of its player.
                    className={`h-full w-full border-0 ${ended && onUpNext ? 'hidden' : ''}`}
                    allow="autoplay; encrypted-media; picture-in-picture"
                    allowFullScreen
                  />
                )}
                {/* A key of its own: with the file player's, React keeps the old player beside the next clip's (#6095). */}
                {ended && onUpNext && !isVimeo && <ClipEnd key={`end-${reel.id}`} next={upNext?.reel ?? null} inMeeting={upNext?.inMeeting ?? false} otherSide={upNext?.otherSide} hold={holdNext || details || drag !== null} onNext={onUpNext} onKeep={keepWatching} onAgain={again} />}
              </div>
              {!isVimeo && !refused && (
                <ClipCaptions
                  key={reel.id}
                  reel={wentOn ? { ...reel, start: 0, end: Infinity } : reel}
                  clock={isFile ? fileClock : player.clock}
                  running={running}
                  showOwnCaptions={isFile ? NOOP : player.showOwnCaptions}
                />
              )}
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
          {/* Under the video, never on it: 15 seconds back and on, and the way back to what was on before. */}
          {((playing && !isVimeo && !refused) || (backTo && onBack)) && (
            <div className="relative flex shrink-0 items-center gap-2 px-4" data-testid="reel-under">
              {playing && !isVimeo && !refused && (
                <button type="button" onClick={() => skip(-15)} aria-label="Back 15 seconds" className={skipBy}>
                  <RotateCcw size={16} aria-hidden="true" />15s
                </button>
              )}
              <div className="min-w-0 flex-1">
                {backTo && onBack && (
                  <button type="button" onClick={onBack} className="flex min-h-[44px] w-full min-w-0 items-center justify-center gap-1.5 rounded-full border border-white/30 bg-black/70 px-3 text-[13px] font-semibold text-white hover:bg-[#292524]" data-testid="reel-back">
                    <Undo2 size={15} aria-hidden="true" className="shrink-0" />
                    <span className="line-clamp-1 min-w-0 text-left">Back to: {backTo}</span>
                  </button>
                )}
              </div>
              {playing && !isVimeo && !refused && (
                <button type="button" onClick={() => skip(15)} aria-label="Forward 15 seconds" className={skipBy}>
                  15s<RotateCw size={16} aria-hidden="true" />
                </button>
              )}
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
            {/* While a clip plays on a short phone the row under the video takes this line's room; Details has the vote. */}
            <div className={`mx-4 mt-1.5 flex min-w-0 items-center gap-2 text-[15px] text-stone-200 ${playing ? '[@media(max-height:660px)]:hidden' : ''}`}>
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
            <div className={`grid ${playing && !refused ? 'grid-cols-4' : 'grid-cols-3'} gap-2 px-4 pb-4 pt-2 [@media(max-height:720px)]:pb-2 md:grid-cols-3`}>
              <button type="button" onClick={() => onAction('previous')} disabled={!canPrevious} aria-label="Prev: the clip before" className={`${step} ${quiet}`}>
                <ArrowLeft size={18} aria-hidden="true" />Prev
              </button>
              {/* At rest the picture's own Play button is the only one (#5787). */}
              {playing && !isVimeo && !refused && (
                <button type="button" onClick={togglePlay} className={`${step} ${quiet} md:hidden`} data-testid="reel-play-pause">
                  {running ? <Pause size={16} fill="currentColor" aria-hidden="true" /> : <Play size={16} fill="currentColor" aria-hidden="true" />}
                  {running ? 'Pause' : 'Play'}
                </button>
              )}
              <button type="button" onClick={() => setDetails(true)} aria-haspopup="dialog" className={`${step} bg-[#0f766e] hover:bg-[#115e59]`}>Details</button>
              <button type="button" onClick={() => onAction('next')} disabled={!canNext} aria-label="Next clip" className={`${step} ${quiet}`}>
                Next<ArrowRight size={18} aria-hidden="true" />
              </button>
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
