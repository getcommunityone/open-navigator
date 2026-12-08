// One model's concept at /design-lab/:model/:concept (#2034). Never linked from the site; noindex.
import { Suspense, useEffect } from 'react'
import { useParams } from 'react-router-dom'
import { labPage } from './registry'

export default function DesignLabRoute() {
  const { model = '', concept = '' } = useParams()
  useEffect(() => {
    const meta = document.createElement('meta')
    meta.name = 'robots'
    meta.content = 'noindex, nofollow'
    document.head.appendChild(meta)
    return () => meta.remove()
  }, [])
  const Page = labPage(model, concept)
  if (!Page) return <p className="p-8">No “{concept}” concept from {model} yet.</p>
  return (
    <Suspense fallback={<p className="p-8">Loading…</p>}>
      <Page />
    </Suspense>
  )
}
