import { Link } from 'react-router-dom'

/** The tag line, word for word as the footer and the brand page have it (owner, 2026-12-26). */
export const TAG_LINE = 'A nonprofit, nonpartisan navigator for your local government.'

/**
 * The nonprofit line with the link to our mission, in a pale strip under the header on Home (#5516).
 *
 * Owner, 2026-12-28: the dark strip above the logo was "not in the right location". All three prototypes draw it
 * here: pale mint, dark teal words, under the header, and it scrolls away with the page (the header alone stays).
 * The footer carries the same line and link on every page.
 */
export default function MissionStrip() {
  return (
    // A labelled section: it sits between the header and the main content, so without one a screen reader moving by
    // landmarks would pass it by.
    <section aria-label="Who runs this site" data-testid="mission-strip" className="border-b border-[#ccfbf1] bg-[#f0fdfa] text-[#115e59]">
      <div className="mx-auto flex max-w-[1280px] items-center justify-between gap-3 px-4 sm:justify-center sm:gap-5">
        <p className="m-0 min-w-0 py-2 text-sm font-bold leading-snug sm:text-[15px]">{TAG_LINE}</p>
        {/* The same page and section as the footer's link. A 44 px target; the rule beside it is the link's own edge. */}
        <Link
          to="/about#impact"
          data-testid="mission-strip-link"
          className="inline-flex min-h-11 flex-none items-center gap-1 whitespace-nowrap border-l border-[#99f6e4] pl-3 text-sm font-bold text-[#115e59] underline-offset-4 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0f766e] sm:pl-5 sm:text-[15px]"
        >
          Our mission <span aria-hidden="true">→</span>
        </Link>
      </div>
    </section>
  )
}
