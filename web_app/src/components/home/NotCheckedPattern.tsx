import { NOT_CHECKED } from './readingKey'

/**
 * The "not checked yet" fill (#2038): a light neutral with a diagonal hatch, drawn as an SVG pattern, so it can never be
 * read as plum ("Spoke, no side") or as a side. Put once inside each map's `<svg>`; fills refer to it as `NOT_CHECKED.fill`.
 * `period` is the stripe spacing in the svg's own units (a map whose boxes are small draws a finer hatch).
 */
export default function NotCheckedPattern({ period = 5 }: { period?: number }) {
  return (
    <defs>
      <pattern id={NOT_CHECKED.id} width={period} height={period} patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <rect width={period} height={period} fill={NOT_CHECKED.base} />
        <rect width={period * 0.26} height={period} fill={NOT_CHECKED.stripe} />
      </pattern>
    </defs>
  )
}
