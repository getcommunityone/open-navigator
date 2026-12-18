import type { CSSProperties } from 'react'
import './loading.css'

/** One number or word on its way: a still bar, about as wide as what will replace it. */
export default function InlineSkeleton({ width = '2ch' }: { width?: string }) {
  return <span data-ld-inline="" data-loading="" aria-busy="true" aria-hidden="true" style={{ '--ld-w': width } as CSSProperties} />
}
