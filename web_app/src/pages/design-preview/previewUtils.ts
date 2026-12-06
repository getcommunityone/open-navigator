// Non-component helpers for the design preview (#2034), kept apart from parts.tsx so Fast Refresh keeps working.
import { useEffect } from 'react'
import { Cctv, HeartPulse, Receipt, Server } from 'lucide-react'
import type { TopicKey } from './previewData'

export const TOPIC_ICON: Record<TopicKey, typeof Server> = {
  'data-centers': Server,
  surveillance: Cctv,
  taxes: Receipt,
  healthcare: HeartPulse,
}

/** Keeps a preview out of search engines while it is mounted. */
export function useNoIndex(title: string) {
  useEffect(() => {
    const meta = document.createElement('meta')
    meta.name = 'robots'
    meta.content = 'noindex, nofollow'
    document.head.appendChild(meta)
    const prev = document.title
    document.title = `${title} · Design preview · CommunityOne`
    return () => {
      meta.remove()
      document.title = prev
    }
  }, [title])
}

