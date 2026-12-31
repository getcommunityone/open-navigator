import { useEffect } from 'react'
import { Navigate, useParams } from 'react-router-dom'
import { howItWorksMovedTo } from '../utils/howItWorksMoved'

/** `/how-it-works` and its guides, taken off the site (#5845, owner 2026-12-30): old links still land somewhere useful. */
export default function HowItWorksMoved() {
  const { guide = '' } = useParams()
  const to = howItWorksMovedTo(guide)
  const docs = 'docs' in to ? to.docs : null
  useEffect(() => {
    if (docs) window.location.replace(docs)
  }, [docs])
  if ('page' in to) return <Navigate to={to.page} replace />
  return (
    <p className="mx-auto max-w-3xl px-4 py-10">
      This page has moved: <a href={to.docs} className="font-medium text-teal-800 underline">How we use AI and public records</a>
    </p>
  )
}
