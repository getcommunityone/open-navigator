import { readFileSync } from 'node:fs'
import { renderToString } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import CardsSkeleton from './CardsSkeleton'
import InlineSkeleton from './InlineSkeleton'
import LoadError from './LoadError'
import { LoadingLine, LoadingStatusProvider } from './LoadingStatus'
import PageSkeleton from './PageSkeleton'
import PanelSkeleton from './PanelSkeleton'
import Spinner from './Spinner'
import TableSkeleton from './TableSkeleton'
import { createLoadingStore } from './loadingStore'
import { busyProps, loadErrorText, loadingText } from './words'

/** The words between the tags. */
const text = (h: string) => [...h.matchAll(/>([^<]*)</g)].map((m) => m[1]).join('')

const COLS = [{ head: 'Stage' }, { head: 'Failed', align: 'right' as const }]
const KIT: [string, React.ReactNode][] = [
  ['table', <TableSkeleton key="t" what="the batch jobs" gridClass="grid" columns={COLS} />],
  ['cards', <CardsSkeleton key="c" what="the meetings" gridClass="grid" height={200} picture />],
  ['panel', <PanelSkeleton key="p" what="the votes" minHeight={120} />],
  ['page', <PageSkeleton key="g" what="this page" />],
  ['inline', <InlineSkeleton key="i" />],
]

describe('the loading kit (#3687)', () => {
  it.each(KIT)('%s: busy, marked as loading, and holds no number', (_, ui) => {
    const h = renderToString(ui)
    expect(h).toContain('aria-busy="true"')
    expect(h).toContain('data-loading')
    expect(text(h)).not.toMatch(/\d/)
  })

  it.each(KIT.filter(([k]) => k !== 'inline'))('%s: one status of its own with no provider, none under one, and no visible line yet', (_, ui) => {
    const alone = renderToString(ui)
    expect(alone.match(/role="status"/g)).toHaveLength(1)
    expect(alone).not.toContain('data-loading-line')
    // Under the provider only its own region is a status, and it is empty on the first paint.
    const inApp = renderToString(<LoadingStatusProvider>{ui}</LoadingStatusProvider>)
    expect(inApp.match(/role="status"/g)).toHaveLength(1)
    expect(inApp).toMatch(/role="status" data-loading-status=""><\/div>/)
  })

  it('a table shows its real headings and the row names it is given, and nothing else', () => {
    const h = renderToString(<TableSkeleton what="the batch jobs" gridClass="grid" columns={COLS} rowNames={['Discover', 'Videos']} />)
    expect(text(h)).toBe('Loading the batch jobs…StageFailedDiscoverVideos')
  })

  it('a page shows its title only when it is given one', () => {
    expect(renderToString(<PageSkeleton what="this page" />)).not.toContain('<h1')
    expect(renderToString(<PageSkeleton what="this page" title="Batch jobs" />)).toContain('Batch jobs</h1>')
  })

  it('a chart on its way has no bars, which would read as data', () => {
    expect(renderToString(<PanelSkeleton what="the chart" minHeight={300} lines={0} />)).not.toContain('ld-bar')
  })

  it('a failure is an alert with Try again, and is not loading', () => {
    const h = renderToString(<LoadError what="the batch jobs" onRetry={() => {}} />)
    expect(h).toContain('role="alert"')
    expect(text(h)).toBe('The batch jobs could not be loaded right now.Try again')
    expect(h).not.toContain('data-loading')
    expect(renderToString(<LoadError what="the batch jobs" />)).not.toContain('Try again')
  })
})

describe('the spinner', () => {
  it('turns only for readers who allow motion, and is hidden from screen readers', () => {
    const h = renderToString(<Spinner />)
    expect(h).toContain('motion-safe:animate-spin')
    expect(h).not.toMatch(/(?<!motion-safe:)animate-spin/)
    expect(h).toContain('aria-hidden="true"')
    expect(text(h)).toBe('')
    // .folio * sets border-radius: 0 !important, which made it a turning square on the story pages.
    expect(h).toContain('!rounded-full')
  })
  it('comes with the words, never before them', () => {
    expect(renderToString(<LoadingLine show text="Loading the votes…" />)).toContain('data-loading-spinner')
    expect(renderToString(<LoadingLine show={false} text="Loading the votes…" />)).toBe('')
    for (const [, ui] of KIT) expect(renderToString(ui)).not.toContain('data-loading-spinner')
  })
})

describe('the words', () => {
  it('say what is loading, and what failed, in one plain sentence', () => {
    expect(loadingText('the batch jobs')).toBe('Loading the batch jobs…')
    expect(loadErrorText('the batch jobs')).toBe('The batch jobs could not be loaded right now.')
    expect(loadErrorText('Georgia’s meetings')).toBe('Georgia’s meetings could not be loaded right now.')
  })
  it('a busy button keeps its own classes and cannot be pressed again', () => {
    expect(busyProps(true, 'btn')).toEqual({ 'aria-busy': true, disabled: true, className: 'btn ld-busy' })
    expect(busyProps(false, 'btn')).toEqual({ 'aria-busy': undefined, disabled: false, className: 'btn' })
  })
})

describe('which loader speaks', () => {
  it('the first one in, then the next when it leaves, then none', () => {
    const s = createLoadingStore()
    let changes = 0
    const off = s.subscribe(() => changes++)
    const leaveMap = s.add('map', 'Loading the meetings…')
    const leaveNews = s.add('news', 'Loading the news…')
    expect(s.holder()?.id).toBe('map')
    leaveMap()
    expect(s.holder()?.id).toBe('news')
    leaveNews()
    expect(s.holder()).toBeNull()
    expect(changes).toBe(4)
    off()
    s.add('late', 'x')
    expect(changes).toBe(4)
  })
  it('leaving twice is harmless, even when the same loader is back (StrictMode)', () => {
    const s = createLoadingStore()
    const leave = s.add('map', 'a')
    leave()
    s.add('map', 'a')
    leave()
    expect(s.holder()?.id).toBe('map')
  })
})

describe('reduced motion', () => {
  it('drops the sweep and the fade, and keeps the 200ms wait so a fast load never flashes', () => {
    const css = readFileSync(new URL('./loading.css', import.meta.url), 'utf8')
    const reduced = css.slice(css.indexOf('@media (prefers-reduced-motion: reduce)'))
    expect(reduced).toMatch(/\.ld-box::after,\s*\.map-skeleton::after \{\s*content: none;/)
    expect(reduced).toMatch(/\.ld-in,\s*\[data-ld-inline\]::before \{\s*animation: ld-in 1ms linear 200ms both;/)
  })
})
