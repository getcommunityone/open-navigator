// Mock-up (owner, 2026-12-25): on a phone, a town opens as a few decisions to swipe through, then the weekly email.
// Swiping only moves between cards; it never means for or against anything.
import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import type { MeetingCard, SpeakerQuote } from '../../api/meetings'
import { formatTimestamp } from '../../lib/timestamp'
import { youtubeThumbnail } from '../../lib/youtubeThumbnail'
import { outcomeLabel } from '../../utils/decisionOutcome'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import { plainDecisionTitle } from '../../utils/plainDecisionTitle'
import { meetingHref } from '../../utils/whatsNewCard'
import NewsletterSignup from '../NewsletterSignup'

const day = (iso: string) =>
  new Date(`${iso.slice(0, 10)}T12:00:00Z`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })

const picture = (videoId: string | null) => (videoId && /^[\w-]{11}$/.test(videoId) ? youtubeThumbnail(videoId) : null)

/** The card as a picture to text: the place, the decision, the vote and the date. */
async function cardPicture(lines: string[]): Promise<File | null> {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 1080
  const c = canvas.getContext('2d')
  if (!c) return null
  c.fillStyle = '#0f766e'
  c.fillRect(0, 0, 1080, 1080)
  c.fillStyle = '#ffffff'
  let y = 160
  lines.forEach((text, i) => {
    c.font = i === 1 ? 'bold 68px sans-serif' : '40px sans-serif'
    let row = ''
    for (const word of text.split(' ')) {
      if (c.measureText(`${row} ${word}`).width > 920 && row) {
        c.fillText(row, 80, y)
        y += i === 1 ? 84 : 54
        row = word
      } else row = row ? `${row} ${word}` : word
    }
    c.fillText(row, 80, y)
    y += i === 1 ? 140 : 90
  })
  c.font = '34px sans-serif'
  c.fillText('CommunityOne · For information only', 80, 1010)
  const blob = await new Promise<Blob | null>((done) => canvas.toBlob(done, 'image/png'))
  return blob && new File([blob], 'decision.png', { type: 'image/png' })
}

function Send({ lines, href }: { lines: string[]; href: string }) {
  const [said, setSaid] = useState('')
  const send = async () => {
    const url = new URL(href, window.location.origin).toString()
    const file = await cardPicture(lines)
    if (file && navigator.canShare?.({ files: [file] })) return navigator.share({ files: [file], text: url }).catch(() => undefined)
    if (file) {
      const a = document.createElement('a')
      a.href = URL.createObjectURL(file)
      a.download = file.name
      a.click()
      URL.revokeObjectURL(a.href)
      setSaid('Picture saved')
    }
  }
  return (
    <button type="button" onClick={send} className="min-h-[44px] flex-1 rounded-lg border border-gray-300 bg-white text-sm font-semibold text-gray-900">
      {said || 'Send to a neighbour'}
    </button>
  )
}

const WAITING = /on hold|deferred|tabled|postponed|continued/i

/** One side of the card's item: a person's own words with a link to that second, or that nobody spoke for it. */
function Side({ side, count, quote: q, videoId }: { side: 'for' | 'against'; count: number; quote: SpeakerQuote | null; videoId: string | null }) {
  if (count === 0) return <p className="text-sm text-gray-700">No one we read spoke {side}.</p>
  return (
    <div>
      <h4 className="text-sm font-bold text-gray-900">Spoke {side}</h4>
      {q ? (
        <>
          <blockquote className="text-sm text-gray-700">“{q.quote}”</blockquote>
          <p className="text-xs text-gray-600">{q.speaker}</p>
          {videoId && (
            <Link to={`/meetings/video/${videoId}?t=${q.start_seconds}`} className="inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline">
              Hear it ({formatTimestamp(q.start_seconds)})
            </Link>
          )}
        </>
      ) : (
        <p className="text-sm text-gray-700">
          {count} {count === 1 ? 'person' : 'people'}. The captions aren’t clear enough to quote.
        </p>
      )}
    </div>
  )
}

function Card({ meeting: m, placeName, comingUpHref }: { meeting: MeetingCard; placeName: string; comingUpHref: string }) {
  const [flipped, setFlipped] = useState(false)
  const [asked, setAsked] = useState(false)
  const item = m.lead_item ?? null
  const d = item ?? m.lead_decision!
  const title = item ? item.decision_headline : plainDecisionTitle(m.lead_decision!.decision_headline, m.lead_decision!.decision_statement)
  const spoke = item ? item.spoke_for + item.spoke_against : 0
  const href = meetingHref(m)
  const src = picture(m.video_id)
  const votes = d.yes != null && d.no != null && d.yes + d.no > 0 ? `Vote ${d.yes}–${d.no}` : null
  const result = [outcomeLabel(d.outcome), votes].filter(Boolean).join(' · ')
  const when = m.date ? day(m.date) : null
  const views = m.views ?? []
  return (
    <li className="flex w-[84%] shrink-0 snap-start flex-col overflow-hidden rounded-2xl border border-gray-200 bg-white">
      {!flipped && src && (
        <div className="aspect-video overflow-hidden">
          <img src={src} alt="" loading="lazy" className="h-full w-full object-cover" style={{ transform: 'scale(1.32)', transformOrigin: 'center top' }} />
        </div>
      )}
      <div className="flex flex-1 flex-col gap-2 p-4">
        {flipped && item ? (
          <>
            <h3 className="text-base font-semibold leading-snug text-gray-900">{title}</h3>
            <Side side="for" count={item.spoke_for} quote={item.quote_for} videoId={m.video_id} />
            <Side side="against" count={item.spoke_against} quote={item.quote_against} videoId={m.video_id} />
          </>
        ) : flipped ? (
          views.map((v, i) => (
            <div key={i}>
              <h4 className="text-sm font-bold text-gray-900">{i === 0 ? 'One view' : 'Another view'}</h4>
              <p className="text-sm text-gray-700">{v.text}</p>
            </div>
          ))
        ) : (
          <>
            <p className="text-xs text-gray-600">{[m.title, when].filter(Boolean).join(' · ')}</p>
            <h3 className="text-lg font-semibold leading-snug text-gray-900">{href ? <Link to={href}>{title}</Link> : title}</h3>
            <p className="text-sm text-gray-700">{result}</p>
            {item && (
              <p className="text-sm text-gray-700">
                {spoke > 0
                  ? `Of those who spoke: ${item.spoke_for} for, ${item.spoke_against} against`
                  : 'No one we read spoke for or against this.'}
              </p>
            )}
          </>
        )}
        <div className="mt-auto flex flex-col gap-2 pt-2">
          {(item ? spoke > 0 : views.length === 2) && (
            <button type="button" onClick={() => setFlipped(!flipped)} className="min-h-[44px] text-left text-sm font-semibold text-teal-800 underline">
              {flipped ? 'Flip back' : '⟲ What was said for and against'}
            </button>
          )}
          {WAITING.test(outcomeLabel(d.outcome) ?? '') && (
            <button type="button" onClick={() => setAsked(true)} className="min-h-[44px] rounded-lg bg-teal-700 text-sm font-semibold text-white">
              {asked ? 'Mock-up only: nothing was saved' : 'Tell me when this comes back'}
            </button>
          )}
          <div className="flex gap-2">
            <Link to={comingUpHref} className="flex min-h-[44px] flex-1 items-center justify-center rounded-lg border border-gray-300 text-sm font-semibold text-gray-900">
              Next meetings
            </Link>
            {href && <Send lines={[`${placeName}${when ? ` · ${when}` : ''}`, title, result]} href={href} />}
          </div>
        </div>
      </div>
    </li>
  )
}

export default function TownSwipe({ meetings, placeName, jurisdictionId, comingUpHref }: {
  meetings: MeetingCard[]
  placeName: string
  jurisdictionId: string
  comingUpHref: string
}) {
  const track = useRef<HTMLUListElement>(null)
  const [at, setAt] = useState(0)
  const cards = meetings.filter((m) => m.lead_item || m.lead_decision).slice(0, 6)
  if (cards.length === 0) return null
  const total = cards.length + 1 // the last card is the email
  const step = () => (track.current?.firstElementChild?.clientWidth ?? 0) + 12
  const go = (i: number) => track.current?.scrollTo({ left: i * step(), behavior: 'smooth' })

  return (
    <section className="mb-8 md:hidden" aria-label={`Recent meetings in ${placeName}`} data-testid="town-swipe">
      <div className="flex items-baseline justify-between">
        <h2 className="text-lg font-bold text-gray-900">
          {placeName}: {cards.length} recent meetings
        </h2>
        <span className="text-sm text-gray-600">{at + 1} of {total}</span>
      </div>
      <p className="mt-1 text-xs text-gray-600">{NEUTRAL_LINE}</p>
      <ul
        ref={track}
        onScroll={() => track.current && setAt(Math.min(total - 1, Math.round(track.current.scrollLeft / step())))}
        className="mt-2 flex snap-x snap-mandatory gap-3 overflow-x-auto overscroll-x-contain pb-2 [scrollbar-width:none]"
      >
        {cards.map((m) => (
          <Card key={m.meeting_id ?? m.video_id} meeting={m} placeName={placeName} comingUpHref={comingUpHref} />
        ))}
        <li className="flex w-[84%] shrink-0 snap-start flex-col justify-center gap-3 rounded-2xl border-2 border-teal-700 bg-teal-50 p-4">
          <h3 className="text-lg font-semibold text-gray-900">You’ve seen {cards.length} recent meetings in {placeName}</h3>
          <p className="text-sm text-gray-700">Get the next ones by email, once a week.</p>
          <NewsletterSignup jurisdictionId={jurisdictionId} placeName={placeName} showEditionLink={false} />
        </li>
      </ul>
      {at < total - 1 && (
        <button type="button" onClick={() => go(at + 1)} className="min-h-[44px] w-full rounded-lg border border-gray-300 bg-white text-sm font-semibold text-gray-900">
          Next →
        </button>
      )}
    </section>
  )
}
