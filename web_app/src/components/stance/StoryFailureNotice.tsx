import { failureNoticeText } from '../../utils/storyLoadFailures'

interface Props {
  /** The parts whose load failed (dataset keys). The notice shows only when there are at least two. */
  failed: readonly string[]
  /** Retries every failed part at once. */
  onRetry: () => void
}

/** One notice at the top of a story when two or more of its parts failed to load (#1694), with one "Try again". */
export default function StoryFailureNotice({ failed, onRetry }: Props) {
  const text = failureNoticeText(failed)
  if (!text) return null
  return (
    <div className="stance-failure-notice" role="alert">
      <span>{text}</span>{' '}
      <button type="button" className="folio-btn" onClick={onRetry}>
        Try again
      </button>
    </div>
  )
}
