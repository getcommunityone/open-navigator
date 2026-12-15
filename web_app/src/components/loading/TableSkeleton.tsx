import Bar from './Bar'
import { LoadingLine, OwnStatus, useLoadingLine } from './LoadingStatus'
import { loadingText } from './words'

interface Props {
  /** What is loading, in plain words: "the batch jobs". */
  what: string
  /** The real table's headings. */
  columns: { head: string; align?: 'right' }[]
  /** The rows' fixed names, only where the code knows them before any data (a pipeline's stages). */
  rowNames?: string[]
  /** How many rows to hold when there are no fixed names. */
  rows?: number
  /** The real table's grid classes, so the columns line up when it arrives. */
  gridClass: string
  /** The real row's height (px). */
  rowHeight?: number
  className?: string
}

/** A table on its way: its real headings and any fixed row names, with one bar in every other cell. */
export default function TableSkeleton({ what, columns, rowNames, rows = 6, gridClass, rowHeight = 44, className = '' }: Props) {
  const text = loadingText(what)
  const { showLine, ownStatus } = useLoadingLine({ text })
  const count = rowNames?.length ?? rows
  return (
    <div className={`ld-box${className ? ` ${className}` : ''}`} aria-busy="true" data-loading="">
      <OwnStatus show={ownStatus} text={text} />
      <div className="ld-table-head ld-in">{showLine ? <LoadingLine show text={text} /> : <Bar width="180px" />}</div>
      <div className={`${gridClass} ld-table-cols ld-in`}>
        {columns.map((c) => (
          <div key={c.head} style={{ textAlign: c.align }}>
            {c.head}
          </div>
        ))}
      </div>
      {Array.from({ length: count }, (_, r) => (
        <div key={r} className={`${gridClass} ld-table-row ld-in`} style={{ minHeight: rowHeight }}>
          {columns.map((c, i) =>
            i === 0 && rowNames ? (
              <div key={c.head} className="ld-row-name">
                {rowNames[r]}
              </div>
            ) : (
              <div key={c.head} style={{ display: 'flex', justifyContent: c.align === 'right' ? 'flex-end' : undefined }}>
                <Bar width={c.align === 'right' ? '32px' : i === 0 ? '70%' : i === 1 ? '56px' : '100%'} />
              </div>
            ),
          )}
        </div>
      ))}
    </div>
  )
}
