/** One grey bar. Fixed widths only: a part-filled track would read as progress. */
export default function Bar({ width = '100%', title = false }: { width?: string; title?: boolean }) {
  return <span className={`ld-bar${title ? ' ld-bar--title' : ''}`} style={{ width }} aria-hidden="true" />
}
