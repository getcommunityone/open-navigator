// #3244: one notice at /obituaries/:slug, with service details, share buttons and a "Reuse this notice" drawer.
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import PageSkeleton from '../components/loading/PageSkeleton'
import { fetchObituary, htmlEmbed, jsonLink, placeLine, plainTextCopy, type PublicObituary } from '../api/obituaries'
import { LicenseBadge, LicenseNote } from './ObituaryDirectoryPage'

function CopyBlock({ label, text }: { label: string; text: string }) {
  const [done, setDone] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text)
      setDone(true)
    } catch {
      setDone(false)
    }
  }
  return (
    <div className="space-y-1" data-obit-copy={label}>
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-gray-900">{label}</span>
        <button className="rounded border border-gray-300 px-3 py-1 text-sm" onClick={copy} type="button">
          {done ? 'Copied' : 'Copy'}
        </button>
      </div>
      <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded bg-gray-50 p-2 text-xs text-gray-800">{text}</pre>
    </div>
  )
}

export function ReuseDrawer({ o, origin }: { o: PublicObituary; origin: string }) {
  return (
    <details className="card" data-obit-reuse="">
      <summary className="cursor-pointer font-semibold text-gray-900">Reuse this notice</summary>
      <div className="mt-3 space-y-4">
        <p className="text-sm text-gray-700">
          Free to copy under {o.license_type === 'CC0' ? 'CC0 (no credit needed, though it is kind)' : 'CC BY 4.0 (keep the credit line)'}.{' '}
          <Link className="underline" to="/obituaries/open-data">
            More on reuse
          </Link>
        </p>
        <CopyBlock label="Plain text with credit" text={plainTextCopy(o)} />
        <CopyBlock label="HTML embed" text={htmlEmbed(o)} />
        <CopyBlock label="JSON API link" text={jsonLink(o, origin)} />
      </div>
    </details>
  )
}

export function ShareButtons({ o }: { o: PublicObituary }) {
  const u = encodeURIComponent(o.url)
  const t = encodeURIComponent(`Obituary of ${o.full_name}`)
  const cls = 'rounded border border-gray-300 px-3 py-1 text-sm underline'
  return (
    <div className="flex flex-wrap gap-2" data-obit-share="">
      <a className={cls} href={`https://www.facebook.com/sharer/sharer.php?u=${u}`} rel="noreferrer" target="_blank">
        Share on Facebook
      </a>
      <a className={cls} href={`mailto:?subject=${t}&body=${u}`}>
        Email
      </a>
    </div>
  )
}

export function NoticeView({ o, origin }: { o: PublicObituary; origin: string }) {
  const place = placeLine(o)
  const s = o.service_details
  const safeLive = s?.livestream_url && /^https?:\/\//i.test(s.livestream_url) ? s.livestream_url : null
  return (
    <div className="mx-auto max-w-3xl space-y-4 p-4">
      <p className="text-sm">
        <Link className="underline" to="/obituaries">
          All obituaries
        </Link>
      </p>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-bold text-gray-900">{o.full_name}</h1>
        <LicenseBadge type={o.license_type} url={o.license_url} />
      </div>
      <p className="text-sm text-gray-600">
        {o.birth_date ? `Born ${o.birth_date} · ` : ''}Died {o.death_date}
        {o.age != null ? ` · Age ${o.age}` : ''}
        {place ? ` · ${place}` : ''}
      </p>
      <div className="whitespace-pre-line text-gray-900" data-obit-text="">
        {o.obituary_text}
      </div>
      {s && (
        <section className="card space-y-1 text-sm" data-obit-service="">
          <h2 className="font-semibold text-gray-900">Service</h2>
          {s.date && <p>Date: {s.date}</p>}
          {s.time && <p>Time: {s.time}</p>}
          {s.location_name && <p>Place: {s.location_name}</p>}
          {s.address && <p>Address: {s.address}</p>}
          {safeLive && (
            <p>
              <a className="underline" href={safeLive} rel="noreferrer" target="_blank">
                Watch the livestream
              </a>
            </p>
          )}
        </section>
      )}
      <p className="text-xs text-gray-600" data-obit-attribution="">
        {o.attribution}
      </p>
      <ShareButtons o={o} />
      <ReuseDrawer o={o} origin={origin} />
      <LicenseNote />
    </div>
  )
}

export default function ObituaryNoticePage() {
  const { slug = '' } = useParams()
  const [o, setO] = useState<PublicObituary | null>(null)
  const [state, setState] = useState<'loading' | 'missing' | 'error' | 'ok'>('loading')
  useEffect(() => {
    const ctl = new AbortController()
    setState('loading')
    fetchObituary(slug, ctl.signal)
      .then((d) => {
        setO(d)
        setState('ok')
      })
      .catch((e) => {
        if (ctl.signal.aborted) return
        setState(e?.response?.status === 404 ? 'missing' : 'error')
      })
    return () => ctl.abort()
  }, [slug])
  if (state === 'ok' && o) return <NoticeView o={o} origin={window.location.origin} />
  return (
    <div className="mx-auto max-w-3xl space-y-3 p-4">
      <p className="text-sm">
        <Link className="underline" to="/obituaries">
          All obituaries
        </Link>
      </p>
      {state === 'loading' ? (
        <PageSkeleton what="the notice" />
      ) : (
        <p role="alert" className="text-sm text-gray-700">
          {state === 'missing' ? 'We have no published notice at this address.' : "We couldn't load this notice."}
        </p>
      )}
    </div>
  )
}
