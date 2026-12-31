import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Document, Page, pdfjs } from 'react-pdf'
import 'react-pdf/dist/Page/AnnotationLayer.css'
import 'react-pdf/dist/Page/TextLayer.css'
import {
  DocumentTextIcon,
  ArrowTopRightOnSquareIcon,
  ArrowDownTrayIcon,
  ArrowLeftIcon,
  MagnifyingGlassMinusIcon,
  MagnifyingGlassPlusIcon,
} from '@heroicons/react/24/outline'
import { apiBaseUrl, tracedFetch } from '../lib/api'
import {
  documentNoun,
  downloadName,
  LETTER_RATIO,
  looksLikePdf,
  PAGE_GAP,
  pagesInView,
  stepZoom,
  ZOOM_STEPS,
} from '../utils/documentViewer'
import { isSavedCopy } from '../utils/officialDocuments'

/**
 * Inline viewer for a meeting's agenda or minutes: the whole PDF as one scroll of pages, fitted to the width, with zoom
 * buttons (#5714). Only the pages near the screen are drawn, so a packet of 500 pages stays light.
 *
 * Government document hosts rarely send CORS headers, so the browser can't fetch
 * the file directly; we load it through the same-origin API proxy
 * (/document/proxy?url=…), which only serves URLs already in the warehouse.
 *
 * Not every "minutes"/"agenda" link is a PDF. We fetch the bytes once and check what they are (content type, or the
 * "%PDF" start). Anything else, and any file we can't load, shows one card with a button that opens the original.
 */

// Bundled pdf.js worker; Vite resolves this URL at build time (no CDN dependency).
pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url,
).toString()

// Stable identity so <Document> doesn't reload on every render (react-pdf warns
// when the `options` prop changes reference). The character maps are served from our own build (pdfCmaps.ts).
const PDF_OPTIONS = {
  cMapUrl: `${import.meta.env.BASE_URL}assets/pdf-cmaps/`,
  cMapPacked: true,
}

/** The empty space left of and right of a page inside the scroll area, in pixels. */
const SIDE = 8
/** A canvas wider than this is more than a phone can hold. */
const MAX_CANVAS_WIDTH = 2800

interface DocumentViewerProps {
  /** The real external document URL (proxied for same-origin fetch). */
  url: string
  /** Heading label, e.g. "Agenda" or "Minutes". */
  label: string
  /** Optional caption under the heading (e.g. the document date). */
  caption?: string
  /** Optional in-app route back to the meeting this document belongs to. */
  backHref?: string
  /** Label for the back link (defaults to "Back to meeting"). */
  backLabel?: string
  /** Called when the back link is followed, so the host modal can close. */
  onNavigateBack?: () => void
  /** Fill the height of the box it is in (the dialog), leaving room for the dialog's close button. */
  fill?: boolean
}

type DocKind = 'loading' | 'pdf' | 'other' | 'failed'

const LINK =
  'inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-stone-300 bg-white px-4 text-sm font-semibold text-[#0f766e] no-underline hover:bg-teal-50'

/**
 * A file we can't show here: why, and one button to read it where it is published. `noun` says what it is, when it isn't a
 * PDF; 'file' means the server didn't say. Without it, the file didn't load.
 */
export function OriginalOnlyCard({ url, noun }: { url: string; noun?: string }) {
  const why = !noun ? 'We couldn’t load this file here.' : noun === 'file' ? 'We can’t show this file here.' : `This is a ${noun}, so we can’t show it here.`
  return (
    <div className="flex flex-col items-center gap-3 rounded-2xl border border-stone-200 bg-stone-50 px-4 py-10 text-center" data-testid="document-original-only">
      <DocumentTextIcon aria-hidden="true" className="h-8 w-8 text-stone-400" />
      <p className="m-0 text-base text-stone-700">{why}</p>
      <a
        href={url}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full bg-[#0f766e] px-5 text-base font-bold text-white no-underline hover:bg-[#115e59]"
      >
        <ArrowTopRightOnSquareIcon aria-hidden="true" className="h-5 w-5" />
        {isSavedCopy(url) ? 'Open the copy archive.org saved' : 'Open the original'}
      </a>
      <p className="m-0 text-sm text-stone-600">It opens in a new tab.</p>
    </div>
  )
}

/** "Page 3 of 12" and the zoom buttons. */
export function PdfToolbar({ page, pages, zoom, onZoom }: { page: number; pages: number; zoom: number; onZoom: (direction: 1 | -1) => void }) {
  const button =
    'inline-flex h-11 w-11 items-center justify-center rounded-full border border-stone-300 bg-white text-stone-700 hover:bg-stone-50 disabled:cursor-not-allowed disabled:opacity-40'
  return (
    <div className="mb-2 flex items-center justify-between gap-3" data-testid="document-toolbar">
      <p className="m-0 text-sm font-medium tabular-nums text-stone-700" aria-live="polite">
        {pages ? `Page ${page} of ${pages}` : 'Loading the pages…'}
      </p>
      <div className="flex gap-2">
        <button type="button" aria-label="Zoom out" title="Zoom out" className={button} disabled={zoom <= ZOOM_STEPS[0]} onClick={() => onZoom(-1)}>
          <MagnifyingGlassMinusIcon aria-hidden="true" className="h-5 w-5" />
        </button>
        <button type="button" aria-label="Zoom in" title="Zoom in" className={button} disabled={zoom >= ZOOM_STEPS[ZOOM_STEPS.length - 1]} onClick={() => onZoom(1)}>
          <MagnifyingGlassPlusIcon aria-hidden="true" className="h-5 w-5" />
        </button>
      </div>
    </div>
  )
}

/** Every page keeps its place in the scroll; only the pages from `first` to `last` are drawn. */
export function PdfPages({
  heights,
  width,
  first,
  last,
  onRatio,
}: {
  heights: number[]
  width: number
  first: number
  last: number
  onRatio: (page: number, ratio: number) => void
}) {
  const screen = typeof window === 'undefined' ? 1 : window.devicePixelRatio || 1
  const sharpness = width ? Math.max(1, Math.min(screen, 2, MAX_CANVAS_WIDTH / width)) : 1
  return (
    <>
      {heights.map((height, i) => {
        const page = i + 1
        return (
          <div
            key={page}
            data-page={page}
            className="relative mx-auto overflow-hidden bg-white shadow-sm"
            style={{ width, height, marginTop: i ? PAGE_GAP : 0 }}
          >
            {width > 0 && page >= first && page <= last && (
              <Page
                pageNumber={page}
                width={width}
                devicePixelRatio={sharpness}
                renderAnnotationLayer
                renderTextLayer
                loading={<div className="p-4 text-center text-sm text-stone-500">Loading page {page}…</div>}
                onLoadSuccess={(p) => onRatio(page, p.originalHeight / p.originalWidth)}
              />
            )}
          </div>
        )
      })}
    </>
  )
}

function PdfScroll({ file, fill, onFail }: { file: { data: Uint8Array }; fill: boolean; onFail: () => void }) {
  const scrollRef = useRef<HTMLDivElement>(null)
  const keepTop = useRef<number | null>(null)
  const [numPages, setNumPages] = useState(0)
  const [ratios, setRatios] = useState<Record<number, number>>({})
  const [box, setBox] = useState({ width: 0, height: 0 })
  const [scrollTop, setScrollTop] = useState(0)
  const [zoom, setZoom] = useState(1)

  useEffect(() => {
    const el = scrollRef.current
    if (!el) return
    const measure = () => setBox({ width: el.clientWidth, height: el.clientHeight })
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  const width = box.width ? Math.max(0, Math.floor((box.width - 2 * SIDE) * zoom)) : 0
  const heights = useMemo(
    () => Array.from({ length: numPages }, (_, i) => Math.round(width * (ratios[i + 1] ?? ratios[1] ?? LETTER_RATIO))),
    [numPages, width, ratios],
  )
  const view = pagesInView(heights, scrollTop, box.height || 800)

  // Zooming keeps the reader at the same place in the file.
  useLayoutEffect(() => {
    const el = scrollRef.current
    if (!el || keepTop.current === null) return
    el.scrollTop = keepTop.current
    keepTop.current = null
    setScrollTop(el.scrollTop)
  }, [zoom])

  const onZoom = (direction: 1 | -1) => {
    const next = stepZoom(zoom, direction)
    keepTop.current = (scrollRef.current?.scrollTop ?? 0) * (next / zoom)
    setZoom(next)
  }

  // A link inside the PDF (a packet's contents list) may point at a page that isn't drawn yet.
  const goToPage = ({ pageNumber }: { pageNumber: number }) => {
    scrollRef.current?.querySelector(`[data-page="${pageNumber}"]`)?.scrollIntoView({ block: 'start' })
  }

  return (
    <div className={fill ? 'flex min-h-0 flex-1 flex-col' : 'flex flex-col'}>
      <PdfToolbar page={view.current} pages={numPages} zoom={zoom} onZoom={onZoom} />
      <div
        ref={scrollRef}
        onScroll={(e) => setScrollTop(e.currentTarget.scrollTop)}
        tabIndex={0}
        role="region"
        aria-label="Pages"
        data-testid="document-pages"
        className={`w-full min-w-0 overflow-auto overscroll-contain rounded-xl bg-stone-100 py-2 [scrollbar-gutter:stable] ${fill ? 'min-h-[240px] flex-1' : 'max-h-[75vh]'}`}
      >
        <Document
          file={file}
          options={PDF_OPTIONS}
          onLoadSuccess={(pdf) => setNumPages(pdf.numPages)}
          onLoadError={onFail}
          onPassword={onFail}
          onItemClick={goToPage}
          externalLinkTarget="_blank"
          externalLinkRel="noopener noreferrer"
          loading={<div className="px-4 py-12 text-center text-sm text-stone-600">Loading the file…</div>}
          error={<div className="px-4 py-12 text-center text-sm text-stone-600">We couldn’t load this file here.</div>}
        >
          <PdfPages
            heights={heights}
            width={width}
            first={view.first}
            last={view.last}
            onRatio={(page, ratio) => setRatios((r) => (r[page] === ratio ? r : { ...r, [page]: ratio }))}
          />
        </Document>
      </div>
    </div>
  )
}

export default function DocumentViewer({
  url,
  label,
  caption,
  backHref,
  backLabel = 'Back to meeting',
  onNavigateBack,
  fill = false,
}: DocumentViewerProps) {
  const [kind, setKind] = useState<DocKind>('loading')
  const [pdfData, setPdfData] = useState<Uint8Array | null>(null)
  const [noun, setNoun] = useState('file')

  // Same-origin proxy URL; the proxy validates `url` against the warehouse.
  const fileUrl = useMemo(
    () => `${apiBaseUrl}/document/proxy?url=${encodeURIComponent(url)}`,
    [url],
  )

  // Fetch the bytes once and decide how to show them: a PDF goes to react-pdf, anything else to the card.
  useEffect(() => {
    const stop = new AbortController()
    let cancelled = false
    setKind('loading')
    setPdfData(null)
    tracedFetch(fileUrl, { signal: stop.signal })
      .then(async (resp) => {
        if (!resp.ok) throw new Error(`proxy returned ${resp.status}`)
        const contentType = resp.headers.get('content-type') ?? ''
        const bytes = new Uint8Array(await resp.arrayBuffer())
        if (cancelled) return
        if (contentType.toLowerCase().includes('pdf') || looksLikePdf(bytes)) {
          setPdfData(bytes)
          setKind('pdf')
        } else {
          setNoun(documentNoun(contentType))
          setKind('other')
        }
      })
      .catch(() => {
        if (!cancelled) setKind('failed')
      })
    return () => {
      cancelled = true
      stop.abort()
    }
  }, [fileUrl])

  // Stable identity for react-pdf's `file` prop. pdf.js transfers (detaches) the
  // buffer to its worker on load, so this must NOT change reference per render or
  // it would reload from a detached buffer.
  const pdfFile = useMemo(() => (pdfData ? { data: pdfData } : null), [pdfData])
  const cantShow = kind === 'failed' || kind === 'other'

  return (
    <div
      className={fill ? 'flex h-full min-h-0 flex-col p-3 sm:p-5' : 'mb-6 min-w-0 rounded-2xl border border-stone-200 bg-white p-4 sm:p-5'}
      data-testid="document-viewer"
    >
      {backHref && (
        <Link
          to={backHref}
          onClick={onNavigateBack}
          className={`mb-2 inline-flex min-h-[44px] w-fit items-center gap-1.5 text-sm font-medium text-stone-600 hover:text-stone-900 ${fill ? 'mr-12' : ''}`}
        >
          <ArrowLeftIcon aria-hidden="true" className="h-4 w-4" />
          {backLabel}
        </Link>
      )}
      <div className={`mb-3 flex flex-wrap items-center justify-between gap-x-3 gap-y-2 ${fill ? 'min-h-[44px] pr-12' : ''}`}>
        <h2 className="m-0 flex min-w-0 flex-wrap items-center gap-x-2 text-lg font-bold text-stone-900">
          <DocumentTextIcon aria-hidden="true" className="h-5 w-5 shrink-0 text-[#0f766e]" />
          {label}
          {caption && <span className="text-sm font-normal text-stone-600">{caption}</span>}
        </h2>
        {!cantShow && (
          <div className="flex flex-wrap gap-2">
            <a href={url} target="_blank" rel="noopener noreferrer" className={LINK}>
              <ArrowTopRightOnSquareIcon aria-hidden="true" className="h-4 w-4" />
              {isSavedCopy(url) ? 'Open at archive.org' : 'Open original'}
            </a>
            <a href={fileUrl} download={downloadName(label, caption)} className={LINK}>
              <ArrowDownTrayIcon aria-hidden="true" className="h-4 w-4" />
              Download
            </a>
          </div>
        )}
      </div>

      {kind === 'loading' && (
        <div className="rounded-xl bg-stone-100 px-4 py-12 text-center text-sm text-stone-600" role="status">Loading the file…</div>
      )}
      {cantShow && <OriginalOnlyCard url={url} noun={kind === 'other' ? noun : undefined} />}
      {kind === 'pdf' && pdfFile && <PdfScroll key={fileUrl} file={pdfFile} fill={fill} onFail={() => setKind('failed')} />}
    </div>
  )
}
