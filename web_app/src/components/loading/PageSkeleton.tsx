import Bar from './Bar'
import { LoadingLine, OwnStatus, useLoadingLine } from './LoadingStatus'
import { loadingText } from './words'

interface Props {
  /** What is loading, in plain words: "the story for Georgia". */
  what: string
  /** The page's real title, only when it is already known. */
  title?: string
}

/** A whole page on its way: its title (or a bar where it goes), then one box. */
export default function PageSkeleton({ what, title }: Props) {
  const text = loadingText(what)
  const { showLine, ownStatus } = useLoadingLine({ text })
  return (
    <div className="ld-page ld-in" aria-busy="true" data-loading="">
      <OwnStatus show={ownStatus} text={text} />
      {title ? <h1 className="ld-page-title">{title}</h1> : <Bar width="min(45%, 420px)" title />}
      <div className="ld-page-line">
        <LoadingLine show={showLine} text={text} />
      </div>
      <div className="ld-box ld-pad">
        <Bar width="90%" />
        <Bar width="70%" />
        <Bar width="45%" />
      </div>
    </div>
  )
}
