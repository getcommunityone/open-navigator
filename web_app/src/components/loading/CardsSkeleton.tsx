import Bar from './Bar'
import { LoadingLine, OwnStatus, useLoadingLine } from './LoadingStatus'
import { loadingText } from './words'

interface Props {
  /** What is loading, in plain words: "the meetings". */
  what: string
  count?: number
  /** The real card's height (px), so nothing below moves when the cards arrive. */
  height: number
  /** The real list's grid classes. */
  gridClass: string
  /** The real cards lead with a picture. */
  picture?: boolean
}

/** A list of cards on its way, in the list's own grid. */
export default function CardsSkeleton({ what, count = 6, height, gridClass, picture = false }: Props) {
  const text = loadingText(what)
  const { showLine, ownStatus } = useLoadingLine({ text })
  return (
    <div className={gridClass} aria-busy="true" data-loading="">
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="ld-box ld-pad ld-in" style={{ height }}>
          {i === 0 && <OwnStatus show={ownStatus} text={text} />}
          {picture && <span className="ld-picture" aria-hidden="true" />}
          <Bar width="90%" />
          <Bar width="70%" />
          <Bar width="45%" />
          {i === 0 && <LoadingLine show={showLine} text={text} className="ld-chip" />}
        </div>
      ))}
    </div>
  )
}
