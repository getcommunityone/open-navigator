import type { ReactNode } from 'react'
import { useMediaQuery } from '../../hooks/useMediaQuery'

/** Under this width the home story card is one column with the map right under the headline (#1690, HomeV9.tsx). */
export const HOME_CARD_PHONE_QUERY = '(max-width: 767px)'

/**
 * The parts of a home story card, in the order they are drawn (#1763; WCAG 2.4.3 / technique C27).
 * Under 768px: headline (eyebrow, h1) and the one context sentence, then the map, then Start, then the
 * rest (counts, hint). HomeV9.tsx sets that order. At 768px and wider: the text
 * column (headline and rest together), then the map, as before. The query is read on the first render
 * (`useMediaQuery`), so the map is built once, in its final place. The text wrappers are `display: contents` on a
 * phone (HomeV9.tsx), so their children are the card's own flex items.
 */
export default function HomeStoryCardBody({ head, rest, map, textKey }: { head: ReactNode; rest: ReactNode; map: ReactNode; textKey: string }) {
  const phone = useMediaQuery(HOME_CARD_PHONE_QUERY)
  if (phone) {
    return (
      <>
        <div className="home-story-text" key={`${textKey}:head`}>
          {head}
        </div>
        {map}
        <div className="home-story-text is-rest" key={`${textKey}:rest`}>
          {rest}
        </div>
      </>
    )
  }
  return (
    <>
      <div className="home-story-text" key={textKey}>
        {head}
        {rest}
      </div>
      {map}
    </>
  )
}
