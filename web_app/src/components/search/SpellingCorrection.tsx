// #4141: when the typed query matched nothing, the API searched the nearest real spelling instead
// (`corrected_query`, with the typed words in `corrected_from`). Say so, so the reader knows which words the
// results are for. Renders nothing when the query was searched as typed.
export function SpellingCorrection({
  correctedQuery,
  correctedFrom,
}: {
  correctedQuery?: string | null
  correctedFrom?: string | null
}) {
  if (!correctedQuery) return null
  return (
    <p className="mt-1 text-sm text-gray-700" role="status">
      Showing results for <span className="font-semibold">“{correctedQuery}”</span>
      {correctedFrom ? <>. Nothing matched “{correctedFrom}”.</> : '.'}
    </p>
  )
}
