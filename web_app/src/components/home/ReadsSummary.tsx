import HowCalculated from '../stance/HowCalculated'

/**
 * #3077: the plain-words line over a topic map that says what the checked meeting reads show for the place (or the county
 * under the pointer), with the ⓘ that says what was read, what a side is, the source and what isn't read yet (#2597, #2708).
 */
export default function ReadsSummary({ text, basis }: { text: string; basis: string }) {
  return (
    <p className="basis-full text-sm leading-snug text-stone-800 [text-wrap:pretty]" data-reads-headline="" aria-live="polite">
      {text} <HowCalculated caption={{ basis }} />
    </p>
  )
}
