import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import PlaceControl from './PlaceControl'
import StoryShare from './StoryShare'

interface Props {
  /** The crumb link back to where the reader came from. */
  backTo: string
  backLabel: string
  /** The page title: the page's `h1` when `titleAsH1`, otherwise plain text (the challenge's `h1` is on its cover). */
  title: string
  /** What Share sends (#1938): the headline plus the site, and a short factual line. Defaults to `title`. */
  shareTitle?: string
  shareText?: string
  titleAsH1?: boolean
  /** What the scope label sits after, for example "Data Center Story". */
  scopeLead?: string
  /** Exactly what the data shows: "National", "Alabama", "Tuscaloosa, Alabama". */
  label: string
  stateCode: string | undefined
  stateName: string | null
  city: string | null
  /** The short word of the screen in view (a category, never a number). */
  current: string
  /** A sentence heading (the page's h1, its blanks are the controls); replaces the title and the Your place button. */
  heading?: ReactNode
  /** Extra controls in the bar, before "Your place" (the challenge's sound switch). */
  extra?: ReactNode
  /** The strip of progress pips along the bar's lower edge. */
  progress?: ReactNode
  /** #4256: the story's shortcuts, one row above the progress. */
  shortcuts?: ReactNode
  placeOpen: boolean
  onPlaceOpenChange: (open: boolean) => void
  onApply: (stateCode: string | null, city: string | null) => void
  /** The story's Close (×), top right (#1234): with it the bar drops the back crumb and the "Showing:" row; the title's
   *  place control is the page's place switcher and Close its one exit. */
  close?: ReactNode
  /** Why the story shows a wider place than the one asked (#1285): one line under the heading, in the sticky bar. */
  note?: ReactNode
}

/** The sticky bar above the screens: where you are, the scope label with its broaden controls, and "Your place". */
export default function ScopeBar(p: Props) {
  return (
    // `data-story-bar` (#1764): this bar carries the place and topic controls (its heading is the sentence whose blanks they
    // are). On a phone the site header leaves out its row of topic chips while a bar so marked is in the page.
    <header className="stance-top" data-story-bar={p.heading ? '' : undefined}>
      <div className="stance-top-text">
        {p.heading ? (
          <div className="stance-heading-row">{p.heading}</div>
        ) : (
          <div className="stance-crumbs">
            <Link to={p.backTo}>{p.backLabel}</Link>
            <span aria-hidden="true">·</span>
            {p.titleAsH1 ? <h1 className="stance-title">{p.title}</h1> : <span>{p.title}</span>}
          </div>
        )}
        {/* With the United States in the sentence blank, skip Showing: National (#959). Keep the back crumb and broaden controls when a place is set. */}
        {!p.close && (p.heading || p.stateName) && (
          <p className="stance-scope" data-testid="stance-scope">
            {p.heading && (
              <>
                <Link to={p.backTo}>{p.backLabel}</Link>
                {p.stateName ? ' · ' : null}
              </>
            )}
            {p.stateName ? (
              <>
                {p.scopeLead ? `${p.scopeLead} · showing:` : 'Showing:'} <b>{p.label}</b>
                {p.city && (
                  <button type="button" className="folio-link-btn" onClick={() => p.onApply(p.stateCode ?? null, null)}>
                    All of {p.stateName}
                  </button>
                )}
                <button type="button" className="folio-link-btn" onClick={() => p.onApply(null, null)}>
                  National only
                </button>
              </>
            ) : null}
          </p>
        )}
        {/* Under the headline, in its column, never beside or over it. */}
        {p.note && <div className="stance-top-note">{p.note}</div>}
      </div>
      <p className="stance-counter" data-testid="stance-current">
        {p.current}
      </p>
      {p.extra}
      {p.close && <StoryShare title={p.shareTitle ?? p.title} text={p.shareText} />}
      {p.close}
      {p.shortcuts}
      {p.progress}
      {!p.heading && <PlaceControl stateCode={p.stateCode} city={p.city} open={p.placeOpen} onOpenChange={p.onPlaceOpenChange} onApply={p.onApply} />}
    </header>
  )
}
