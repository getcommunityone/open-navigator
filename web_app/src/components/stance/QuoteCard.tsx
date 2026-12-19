import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { highlightSnippet } from '../../lib/highlight'
import { clockTime, youtubeEmbedUrl, youtubeHoverEmbedUrl } from '../../lib/youtubeEmbed'
import { isYoutubePlaceholder } from '../../lib/youtubeThumbnail'
import type { Stance } from '../../utils/boxSplit'
import { speakerRole, type SpeakerRoleKind } from '../../utils/speakerRole'
import { aiSummary, archiveMediaSrc, dateBesideTitle, isArchiveAudioOnly, playLabel, POSITION_CHIP_LABEL, positionChipColors, quoteDate, stanceReason } from './quoteCardUtils'
import './QuoteCard.css'

/** A state bill on the story's subject matched to the meeting (#1136): from the record, never guessed. */
export interface RelatedBillView {
  bill_id: string
  identifier?: string | null
  title?: string | null
  /** What the bill does to the subject. */
  category: 'restrict' | 'incentive' | 'protect'
  /** Deprecated: kept optional for API payload compatibility (#1786); not displayed. */
  aligns_with_title?: boolean
  /** The bill's status (enacted, failed, pending, passed_chamber), when known. */
  status?: string | null
  url?: string | null
}

export const BILL_CATEGORY_LABEL: Record<RelatedBillView['category'], string> = {
  restrict: 'Restricts',
  incentive: 'Incentivizes',
  protect: 'Protects',
}

/** "HB 1: A test moratorium", or the id when the record has neither. */
export const billName = (b: RelatedBillView) => [b.identifier, b.title].filter(Boolean).join(': ') || b.bill_id

/** "Restricts · passed chamber" (what the bill does and its status, never tied to the story's title). */
export const billMeta = (b: RelatedBillView) =>
  [BILL_CATEGORY_LABEL[b.category], b.status ? b.status.replace(/_/g, ' ') : null]
    .filter(Boolean)
    .join(' · ')

export interface QuoteCardProps {
  /** "De Soto, MO", from the record. */
  place: string
  /** ISO date of the meeting, or null when the record has none. */
  date?: string | null
  /** The verbatim passage; matched words in <mark> (rendered with highlightSnippet, React-escaped). */
  quote: string
  /** The speaker's recorded side; absent for a meeting passage. */
  side?: Stance | null
  /** #2457: the speaker's own words that show `side` (served `stance_evidence`, verbatim). Shown under the quote as
   *  "Against, because: “…”" only with a for/against side; none → no line, never a made-up reason. */
  stanceEvidence?: string | null
  /** The name as served ("Rob D."), never more than the record gives. */
  speakerName?: string | null
  /** The real role on record ("Resident"). */
  role?: string | null
  /** The item the comment is on (decision headline): shown as "On: …". */
  item?: string | null
  /** The meeting's title, for a meeting passage with no speaker. */
  meeting?: string | null
  /** A short line on where the public stood at this meeting (#1230), e.g. "Public: Favor gun rights" or
   *  "Mentions gun control; no public stance in this meeting"; none → nothing shown. */
  stanceNote?: string | null
  /** The recording's YouTube id: its real thumbnail is shown. None → no image block. */
  videoId?: string | null
  /** Direct playable https://archive.org/ media URL fallback when there is no YouTube recording (#3064). */
  audioUrl?: string | null
  /** Seconds into the recording where the passage starts. */
  startSeconds?: number | null
  /** The recording at that moment, opened by the image when there is no onPlay. */
  url?: string | null
  /** Play in place (the caller's video popup) instead of opening `url`. */
  onPlay?: () => void
  /** #3494: a still image instead of a player (the map's meeting popup). Set → the image is this picture (YouTube's own
   *  thumbnail, or a frame captured from the recording), with no player loaded; null → no image box. Unset → the YouTube
   *  thumbnail from `videoId`, as before. */
  thumbnailUrl?: string | null
  /** #3494, with `thumbnailUrl`: where the image opens the recording at the quote's moment (Watch video's page). The play
   *  badge shows only when it is set; null → a plain image, no badge, nothing to click. */
  playHref?: string | null
  /** The meeting's AI summary from the record (#1124), clamped to about 3 lines and labelled; none → nothing shown. */
  summary?: string | null
  /** The meeting page in the app, with the scope already in its query (#1124); none → no link. The compact map card and the
   *  `media-meta-quote` slot show it too (#3161), as "Open the meeting at m:ss →" when the passage has a start second. */
  analysisUrl?: string | null
  /** State bills matched to the meeting by state and date (#1136); none or empty → no block. The compact map card names
   *  the closest one as plain text (it holds nothing to click); the full card lists them as links. */
  relatedBills?: RelatedBillView[] | null
  /** Play the recording inside the card (#1277, the story maps' hover card): `autoplay` embeds it playing, muted, at
   *  `startSeconds`, with no play button (desktop mouse hover only); `click` shows the still image with a play button that
   *  plays it in the card (keyboard focus, reduced motion, data saving). None → the image opens `onPlay` / `url`. */
  inlineVideo?: 'autoplay' | 'click'
  /** #2975: the playing recording's sound (autoplay only). It starts with this, and a change mutes or unmutes the player
   *  in place (YouTube IFrame API command), never reloading it. Unset → muted, as before. */
  sound?: boolean
  /** The map hover card (#1277), person-first: the recording, the quote, who said it, then the meeting, place and date;
   *  tighter text, the quote clamped, no AI summary. It links our meeting page only when the caller gives `analysisUrl`
   *  (#3161, the home map's county reads). */
  compact?: boolean
  /** Speaker first (#2450, the map quote cards): the speaker's name large above a big quote mark and the passage at reading
   *  size, or "Speaker not named in the record" in one small line when the record has no name. Never a guessed name. */
  speakerFirst?: boolean
  /** `card`: with the recording image; `header`: no image (the meeting video popup, which plays the video itself). */
  variant?: 'card' | 'header'
  className?: string
  style?: CSSProperties
  /** The place's numbers as one line (#1691), shown above the quote: the meetings where the topic came up and how the public
   *  leaned, from the data the map already holds (never fetched on hover or computed here). None or blank → no line. */
  counts?: string | null
  /** Extra lines under the card's text (counts, links), from the caller. */
  children?: ReactNode
  /** #2609, the home map's card in the wide column slot: the video on the left with the counts line, the meeting and date and
   *  the caller's lines (the drill link) to its right; below, at full width, the speaker as the record names them and the whole
   *  passage at body size. Only with a video; otherwise the card keeps its stacked layout. */
  layout?: 'media-meta-quote'
}

/** One small icon per role kind, so a resident and an official differ by shape as well as by words. */
const ROLE_ICON: Record<SpeakerRoleKind, string> = {
  resident: 'M12 3 3 11h2v9h5v-6h4v6h5v-9h2z',
  official: 'M12 2 3 7v2h18V7zM5 10v7h2v-7zm4 0v7h2v-7zm4 0v7h2v-7zm4 0v7h2v-7zM3 19v2h18v-2z',
  staff: 'M9 3h6v3h5v14H4V6h5zm2 2v1h2V5z',
  applicant: 'M6 2h9l5 5v15H6z',
  advocacy: 'M3 10v4h3l7 4V6L6 10zm13-1v6a3 3 0 0 0 0-6z',
  other: 'M12 3l9 9-9 9-9-9z',
  unknown: '',
}

function RoleIcon({ kind }: { kind: SpeakerRoleKind }) {
  return (
    <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true" focusable="false" className="qcard-role-icon">
      {kind === 'unknown' ? (
        <circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" strokeWidth="2" strokeDasharray="3 3" />
      ) : (
        <path d={ROLE_ICON[kind]} fill="currentColor" fillRule="evenodd" />
      )}
    </svg>
  )
}

function PlayGlyph() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">
      <path d="M8 5.5v13l11-6.5z" fill="currentColor" />
    </svg>
  )
}

/** #3089: a video camera with a line through it; since #3179 a small icon on the hover card's "No video" note. */
function VideoOffGlyph() {
  return (
    <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
      <path d="M15 10.5 20 7v10l-5-3.5" />
      <path d="M13 17H5a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v6" />
      <path d="M3 3l18 18" />
    </svg>
  )
}

/**
 * A quoted moment from a meeting, in the owner's card format (#1108): the meeting's real recording thumbnail with a play
 * button, where and when, the verbatim quote large, and a speaker row (an initials circle, the name as served, the side and
 * the real role or item). Only what the record holds is shown: no photo of anyone, no invented line; a missing field is left
 * out. Wide cards (560px and up) put the image on the left; narrower ones stack.
 */
/** #2457: "Against, because: “<the speaker's own words>”", or nothing. */
function StanceReason({ side, evidence }: { side?: Stance | null; evidence?: string | null }) {
  const reason = stanceReason(side, evidence)
  if (!reason) return null
  return (
    <p className="qcard-reason" data-reason={side ?? ''}>
      <span className="qcard-reason-lead">{reason.lead}</span> “{reason.words}”
    </p>
  )
}

export default function QuoteCard({
  place,
  date,
  quote,
  side,
  stanceEvidence,
  speakerName,
  role,
  item,
  meeting,
  stanceNote,
  videoId,
  audioUrl,
  startSeconds,
  url,
  onPlay,
  thumbnailUrl,
  playHref = null,
  summary,
  analysisUrl,
  relatedBills,
  inlineVideo,
  compact = false,
  speakerFirst = false,
  variant = 'card',
  className,
  style,
  counts,
  children,
  sound = false,
  layout,
}: QuoteCardProps) {
  const when = quoteDate(date)
  // #2979: wherever the meeting's title shows too, its date is left off when the title already holds it.
  const whenByTitle = dateBesideTitle(date, meeting)
  const from = variant === 'header' && startSeconds != null && startSeconds > 0 ? `from ${clockTime(startSeconds)}` : null
  const where = [place, whenByTitle, from].filter(Boolean).join(' · ')
  const name = (speakerName ?? '').trim() || null
  const roleChip = speakerRole(role)
  // A speaker is on the card when the record names one, a side, or a role; the chips then always show (a role that is not
  // on record says so).
  const hasSpeaker = Boolean(name || side || roleChip.kind !== 'unknown')
  // #3057: who said it, in the words the record has: the name as served ("First L.", then the role), else the role alone
  // ("Resident"); "not named" is for a quote with neither.
  const roleText = (role ?? '').trim()
  const leadLabel = name ? (roleText ? `${name} · ${roleText}` : name) : roleText || null
  const line = item ? `On: ${item}` : null
  // Name, place and date as one line (#1675); the compact map card puts the meeting's title first, after the name.
  const placeLine = [compact ? meeting : null, place, compact ? whenByTitle : when, from].filter(Boolean).join(' · ')
  // Speaker first (#2450): the line under the quote is where and when (the full card adds the meeting); the name leads.
  const leadPlace = compact ? placeLine : [where, meeting].filter(Boolean).join(' · ')
  // #3057: the map hover card with a quote leads with the meeting (place, then the meeting and date), then the speaker and the
  // quote; the place and date used to follow the quote.
  const headFirst = compact && speakerFirst && Boolean(quote.trim())
  const headLine = [place, meeting, whenByTitle, from].filter(Boolean).join(' · ')
  // #3494: a still (the meeting popup) never loads a player, so YouTube's bot check can't show inside it.
  const still = thumbnailUrl !== undefined
  const imageSrc = still ? thumbnailUrl : videoId ? `https://i.ytimg.com/vi/${videoId}/hqdefault.jpg` : null
  // #3494: a still that fails to load, or is YouTube's grey "video unavailable" placeholder, leaves no image box.
  const [stillGone, setStillGone] = useState<string | null>(null)
  const showImage = variant === 'card' && Boolean(imageSrc) && !(still && stillGone === imageSrc)
  // #3064: direct archive.org fallback when there is no YouTube recording (and not in still-only popup mode).
  const archiveSrc = variant === 'card' && !videoId && !still ? archiveMediaSrc(audioUrl, startSeconds) : null
  const archiveAudioOnly = archiveSrc ? isArchiveAudioOnly(archiveSrc) : false
  const showArchive = Boolean(archiveSrc)
  const label = playLabel(startSeconds)
  const summaryShown = compact ? null : aiSummary(summary)
  // #3161: the map card's link to our meeting page says where in the meeting it opens.
  const meetingLink = analysisUrl ? (
    <p className="qcard-analysis">
      <a href={analysisUrl}>{startSeconds != null && startSeconds > 0 ? `Open the meeting at ${clockTime(startSeconds)} →` : 'Open the meeting →'}</a>
    </p>
  ) : null
  // Which recording the reader pressed play on (`click`): keyed by video and moment, so a card that moves to another
  // passage shows its still image again instead of carrying the play over.
  const [playing, setPlaying] = useState<string | null>(null)
  const videoKey = videoId ? `${videoId}:${startSeconds ?? 0}` : archiveSrc ? `archive:${archiveSrc}` : null
  // #2975: the sound a recording starts with is fixed when it loads, so turning the sound on or off never reloads it.
  const startSound = useRef<{ key: string | null; sound: boolean }>({ key: null, sound })
  if (startSound.current.key !== videoKey) startSound.current = { key: videoKey, sound }
  const frame = useRef<HTMLIFrameElement | null>(null)
  const archiveMediaRef = useRef<HTMLMediaElement | null>(null)
  useEffect(() => {
    frame.current?.contentWindow?.postMessage(JSON.stringify({ event: 'command', func: sound ? 'unMute' : 'mute', args: [] }), '*')
    if (archiveMediaRef.current) archiveMediaRef.current.muted = !sound
  }, [sound])
  const embed =
    showImage && videoId && !still
      ? inlineVideo === 'autoplay'
        ? youtubeHoverEmbedUrl(videoId, startSeconds, { sound: startSound.current.sound })
        : inlineVideo === 'click' && playing === videoKey
          ? youtubeEmbedUrl(videoId, startSeconds)
          : null
      : null
  // #3057: the autoplay player is loaded once and then switched to the next passage in place (YouTube IFrame API
  // `loadVideoById` through postMessage, as the sound control does), never remounted: a new iframe cost a full player load on
  // every tile. Until the player has loaded, a change still takes a new iframe (a command sent too early is lost).
  const live = useRef<{ src: string; key: string | null; ready: boolean } | null>(null)
  if (inlineVideo !== 'autoplay' || !embed) live.current = null
  else if (!live.current || !live.current.ready) live.current = { src: embed, key: videoKey, ready: false }
  const embedSrc = live.current?.src ?? embed
  useEffect(() => {
    const l = live.current
    if (!l || !l.ready || l.key === videoKey || !videoId) return
    l.key = videoKey
    const start = startSeconds != null && Number.isFinite(startSeconds) && startSeconds > 0 ? Math.floor(startSeconds) : 0
    frame.current?.contentWindow?.postMessage(JSON.stringify({ event: 'command', func: 'loadVideoById', args: [{ videoId, startSeconds: start }] }), '*')
  }, [videoKey, videoId, startSeconds])
  const onFrameLoad = () => {
    const l = live.current
    if (!l || l.ready) return
    // The player needs a moment after the frame loads before it takes commands.
    window.setTimeout(() => {
      if (live.current === l) l.ready = true
    }, 400)
  }
  const media = showImage ? (
    <>
      <img
        src={imageSrc ?? undefined}
        alt={`Recording of the ${place} meeting`}
        loading="lazy"
        onError={still ? () => setStillGone(imageSrc) : undefined}
        onLoad={still ? (e) => isYoutubePlaceholder(e.currentTarget) && setStillGone(imageSrc) : undefined}
      />
      {!still || playHref ? (
        <span className="qcard-play" data-play-badge="">
          <span className="qcard-play-btn">
            <PlayGlyph />
          </span>
          <span className="qcard-play-label">{label}</span>
        </span>
      ) : null}
    </>
  ) : null

  const archiveNode = archiveSrc ? (
    inlineVideo === 'click' && playing !== videoKey ? (
      <button type="button" className="qcard-media qcard-media--archive-btn" onClick={() => setPlaying(videoKey)} aria-label={`${label}: play the recording of the ${place} meeting here`}>
        <span className="qcard-play" data-play-badge="">
          <span className="qcard-play-btn">
            <PlayGlyph />
          </span>
          <span className="qcard-play-label">{label}</span>
        </span>
      </button>
    ) : archiveAudioOnly ? (
      <div className="qcard-media qcard-media--audio" data-archive-media="audio">
        <audio
          ref={(el) => { archiveMediaRef.current = el }}
          key={archiveSrc}
          src={archiveSrc}
          controls
          preload="metadata"
          autoPlay={inlineVideo === 'autoplay' || (inlineVideo === 'click' && playing === videoKey)}
          muted={inlineVideo === 'autoplay' ? !startSound.current.sound : false}
          aria-label={`Recording of the ${place} meeting${startSeconds && startSeconds > 0 ? `, from ${clockTime(startSeconds)}` : ''}`}
        />
      </div>
    ) : (
      <div className="qcard-media qcard-media--embed" data-archive-media="video">
        <video
          ref={(el) => { archiveMediaRef.current = el }}
          key={archiveSrc}
          src={archiveSrc}
          controls
          playsInline
          preload="metadata"
          autoPlay={inlineVideo === 'autoplay' || (inlineVideo === 'click' && playing === videoKey)}
          muted={inlineVideo === 'autoplay' ? !startSound.current.sound : false}
          aria-label={`Recording of the ${place} meeting${startSeconds && startSeconds > 0 ? `, from ${clockTime(startSeconds)}` : ''}`}
        />
      </div>
    )
  ) : null

  const mediaNode = showImage ? (
          still ? (
            playHref ? (
              <a className="qcard-media" href={playHref} aria-label={`${label}: watch the ${place} meeting at the quote`} data-still-media="">
                {media}
              </a>
            ) : (
              <div className="qcard-media qcard-media--still" data-still-media="">
                {media}
              </div>
            )
          ) : (embed ? (
            // One player per card; a new src (another state's passage) is a new iframe, and unmounting the card stops it.
            <div className="qcard-media qcard-media--embed">
              <iframe
                ref={frame}
                key={embedSrc}
                src={embedSrc ?? undefined}
                onLoad={onFrameLoad}
                title={`Recording of the ${place} meeting${startSeconds ? `, from ${clockTime(startSeconds)}` : ''}`}
                allow="autoplay; encrypted-media; picture-in-picture"
                allowFullScreen
                referrerPolicy="strict-origin-when-cross-origin"
              />
            </div>
          ) : inlineVideo === 'click' ? (
            <button type="button" className="qcard-media" onClick={() => setPlaying(videoKey)} aria-label={`${label}: play the recording of the ${place} meeting here`}>
              {media}
            </button>
          ) : onPlay ? (
            <button type="button" className="qcard-media" onClick={onPlay} aria-label={`${label}: recording of the ${place} meeting`}>
              {media}
            </button>
          ) : url ? (
            <a className="qcard-media" href={url} target="_blank" rel="noopener noreferrer" aria-label={`${label}: recording of the ${place} meeting (opens YouTube)`}>
              {media}
            </a>
          ) : (
            <div className="qcard-media">{media}</div>
          ))
  ) : archiveNode

  if (layout === 'media-meta-quote' && variant === 'card') {
    // #3179 (AGENTS.md "No colour without data"): with no recording there is no empty video box (#3089 kept one); the
    // details take the card's width and a small note says there is no video, so the card is short and the column fits.
    const noVideo = !mediaNode ? (
      <p className="qcard-novideo" data-no-video="">
        <VideoOffGlyph />
        <span>No video</span>
      </p>
    ) : null
    // #2609: the details beside the video (the place's counts, else the place; the meeting, place and date; the drill link),
    // then the speaker and the passage in full under both. The quote is never cut here: it is as long as the API serves it.
    // #3057: the meeting leads (place, then the meeting and date); the place's totals, when the caller gives them, come after
    // and never replace it. #2979: the date is left off when the meeting's title already holds it.
    const details = [meeting, whenByTitle].filter(Boolean).join(' · ')
    return (
      <figure className={`qcard qcard--${variant} qcard--mmq${className ? ` ${className}` : ''}`} style={style} data-layout="media-meta-quote">
        <div className={`qcard-mmq-top${mediaNode ? '' : ' is-novideo'}`}>
          {mediaNode}
          <div className="qcard-mmq-meta">
            {place && (
              <p className="qcard-counts" data-place="">
                {place}
              </p>
            )}
            {details && <p className="qcard-where qcard-attrib">{details}</p>}
            {counts?.trim() && (
              <p className="qcard-where qcard-attrib" data-counts="">
                {counts.trim()}
              </p>
            )}
            {noVideo}
            {meetingLink}
            {children}
          </div>
        </div>
        {quote.trim() && (
          <blockquote className="qcard-mmq-quote" data-quote="">
            <span className="qcard-mmq-speaker" data-lead={leadLabel ? '' : 'none'}>
              {leadLabel ? `${leadLabel}:` : 'Speaker not named in the record:'}
            </span>{' '}
            {/* #2457: the recorded side, in words, beside the speaker, so the reason line below has its chip here too. */}
            {side && (
              <>
                <span className="qcard-side qcard-mmq-side" data-side={side} style={positionChipColors(side)}>
                  {POSITION_CHIP_LABEL[side]}
                </span>{' '}
              </>
            )}
            {highlightSnippet(quote)}
          </blockquote>
        )}
        <StanceReason side={side} evidence={stanceEvidence} />
      </figure>
    )
  }

  return (
    <figure className={`qcard qcard--${variant}${compact ? ' qcard--compact' : ''}${speakerFirst ? ' qcard--lead' : ''}${className ? ` ${className}` : ''}`} style={style}>
      <div className={`qcard-in${showImage || showArchive ? ' has-media' : ''}`}>
        {mediaNode}
        <div className="qcard-text">
          {/* Person-first on the map hover card (#1277, the owner's mockup): the quote leads, then who said it, then the
              meeting, place and date. No "In the meeting" filler: what the record lacks is left out. */}
          {counts?.trim() && (
            <p className="qcard-counts" data-counts="">
              {counts.trim()}
            </p>
          )}
          {headFirst && headLine && (
            <p className="qcard-counts" data-place="">
              {headLine}
            </p>
          )}
          {speakerFirst && quote.trim() && (
            name || roleText ? (
              <p className="qcard-lead" data-lead="">
                {name ? <span className="qcard-lead-name">{name}</span> : <span className="qcard-lead-name">{roleText}</span>}
                {name && roleText && <span className="qcard-lead-role">{` · ${roleText}`}</span>}
              </p>
            ) : (
              <p className="qcard-lead qcard-lead--none" data-lead="none">
                Speaker not named in the record
              </p>
            )
          )}
          {!speakerFirst && !compact && !hasSpeaker && <p className="qcard-where">{where}</p>}
          {!speakerFirst && !compact && !hasSpeaker && <p className="qcard-meeting">{meeting ? `In the meeting · ${meeting}` : 'In the meeting'}</p>}
          {!compact && stanceNote && <p className="qcard-stance">{stanceNote}</p>}
          {quote.trim() && (
            <blockquote className="qcard-quote">
              <span className="qcard-qmark" aria-hidden="true">
                “
              </span>
              {highlightSnippet(quote)}
              <span className="qcard-qmark-end" aria-hidden="true">
                ”
              </span>
            </blockquote>
          )}
          {!headFirst && speakerFirst && !hasSpeaker && quote.trim() && leadPlace && (
            <p className="qcard-where qcard-attrib">{leadPlace}</p>
          )}
          {hasSpeaker && (
            <figcaption className="qcard-speaker">
              {/* Role and position first (#1675): a reader sees who spoke and which side at a glance. */}
              <span className="qcard-chips">
                <span className={`qcard-role qcard-role--${roleChip.kind}`} data-role={roleChip.kind}>
                  <RoleIcon kind={roleChip.kind} />
                  {roleChip.label}
                </span>
                {side && (
                  <span className="qcard-side" data-side={side} style={positionChipColors(side)}>
                    {POSITION_CHIP_LABEL[side]}
                  </span>
                )}
              </span>
              <StanceReason side={side} evidence={stanceEvidence} />
              {speakerFirst ? (
                !headFirst && leadPlace && (
                  <p className="qcard-where qcard-attrib">{leadPlace}</p>
                )
              ) : (
                (name || placeLine) && (
                  <p className="qcard-where qcard-attrib">
                    {name && <span className="qcard-name">{name}</span>}
                    {name && placeLine ? ' · ' : ''}
                    {placeLine}
                  </p>
                )
              )}
              {line && <span className="qcard-line">{line}</span>}
            </figcaption>
          )}
          {summaryShown && (
            <div className="qcard-summary">
              <span className="qcard-summary-label">AI summary</span>
              <p className="qcard-summary-text">{summaryShown}</p>
            </div>
          )}
          {relatedBills && relatedBills.length > 0 && (
            <div className="qcard-bills">
              <span className="qcard-summary-label">{relatedBills.length === 1 ? 'Related state bill' : 'Related state bills'}</span>
              {compact ? (
                <p className="qcard-bill-compact">
                  {billName(relatedBills[0]!)}
                  <span className="qcard-bill-meta">
                    {billMeta(relatedBills[0]!)}
                    {relatedBills.length > 1 ? ` · ${relatedBills.length - 1} more` : ''}
                  </span>
                </p>
              ) : (
                <ul>
                  {relatedBills.map((b) => (
                    <li key={b.bill_id}>
                      {b.url ? (
                        <a href={b.url} target="_blank" rel="noopener noreferrer">
                          {billName(b)}
                        </a>
                      ) : (
                        billName(b)
                      )}
                      <span className="qcard-bill-meta">{billMeta(b)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
          {analysisUrl && !compact && (
            <p className="qcard-analysis">
              <a href={analysisUrl}>Open the meeting analysis →</a>
            </p>
          )}
          {compact && meetingLink}
          {children}
        </div>
      </div>
    </figure>
  )
}
