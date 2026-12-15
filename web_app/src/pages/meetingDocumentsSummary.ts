/**
 * Plain-language label for the agendas/minutes count on the place page.
 *
 * The API's `meeting_count` only counts meetings that have at least one scraped
 * document (agenda or minutes). It does NOT count recorded meetings. To avoid
 * misleading residents who can see recordings in the edition (issue #3558), the
 * header says "agendas or minutes on file" and uses document_count — the total
 * number of documents — as the primary number.
 */
export function agendaOrMinutesSummary(documentCount: number): string {
  if (documentCount === 1) return '1 agenda or minutes on file'
  return `${documentCount.toLocaleString()} agendas or minutes on file`
}
