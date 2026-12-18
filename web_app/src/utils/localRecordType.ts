/** A local record's type for its label (#4427): "resolution" → "Resolution"; none → "Local decision", not "Legislation". */
export function localRecordType(legType: string | null | undefined): string {
  const t = legType?.trim()
  return t ? t.charAt(0).toUpperCase() + t.slice(1) : 'Local decision'
}
