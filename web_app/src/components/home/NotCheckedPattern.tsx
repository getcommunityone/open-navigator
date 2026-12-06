import { NOT_CHECKED } from './readingKey'

/**
 * The "not checked yet" fill (#2038): a light neutral with a diagonal hatch, drawn as an SVG pattern, so it can never be
 * read as plum ("Spoke, no side") or as a side. Put once inside each map's `<svg>`; fills refer to it as `NOT_CHECKED.fill`.
 */
export default function NotCheckedPattern() {
  return (
    <defs>
      <pattern id={NOT_CHECKED.id} width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <rect width="5" height="5" fill={NOT_CHECKED.base} />
        <rect width="1.3" height="5" fill={NOT_CHECKED.stripe} />
      </pattern>
    </defs>
  )
}
