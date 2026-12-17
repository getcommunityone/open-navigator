import type { ReactNode } from 'react'
import { loadErrorText } from './words'
import './loading.css'

interface Props {
  /** What could not be loaded, in plain words: "the batch jobs". */
  what: string
  onRetry?: () => void
  /** Anything more a reader can use, under the button. */
  children?: ReactNode
  className?: string
}

/** A load that failed: what, and Try again. */
export default function LoadError({ what, onRetry, children, className = '' }: Props) {
  return (
    <div className={`ld-error${className ? ` ${className}` : ''}`} role="alert">
      <p>{loadErrorText(what)}</p>
      {onRetry && (
        <button type="button" className="ld-retry" onClick={onRetry}>
          Try again
        </button>
      )}
      {children}
    </div>
  )
}
