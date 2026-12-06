interface Props {
  /** The one short status line above the map, or null for none (#2038). */
  status: string | null
}

/**
 * Above a topic story's map (#2038): at most one short status line, such as "Officials’ readings not checked yet". The
 * scope label and the proposition read live in "How to read this map".
 */
export default function ReadingScope({ status }: Props) {
  if (!status) return null
  return (
    <p className="stance-note topic-reading-scope" data-testid="reading-scope" role="status">
      {status}
    </p>
  )
}
