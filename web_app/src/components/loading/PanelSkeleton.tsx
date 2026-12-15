import Bar from './Bar'
import { LoadingLine, OwnStatus, useLoadingLine } from './LoadingStatus'
import { loadingText } from './words'

const WIDTHS = ['90%', '70%', '45%']

interface Props {
  /** What is loading, in plain words: "the votes". */
  what: string
  /** The finished panel's height (px), so nothing below moves when it arrives. */
  minHeight: number
  /** Bars inside; 0 for a chart (never a chart shape, which would read as data). */
  lines?: number
  className?: string
}

/** One panel or chart on its way. */
export default function PanelSkeleton({ what, minHeight, lines = 3, className = '' }: Props) {
  const text = loadingText(what)
  const { showLine, ownStatus } = useLoadingLine({ text })
  return (
    <div className={`ld-box ld-pad ld-in${className ? ` ${className}` : ''}`} style={{ minHeight }} aria-busy="true" data-loading="">
      <OwnStatus show={ownStatus} text={text} />
      {Array.from({ length: lines }, (_, i) => (
        <Bar key={i} width={WIDTHS[i % WIDTHS.length]} />
      ))}
      <LoadingLine show={showLine} text={text} className="ld-chip" />
    </div>
  )
}
