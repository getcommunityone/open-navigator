// Back from signing in (#5593): the follow the reader pressed before they left is sent once, as if they pressed it now.
// Called once, in App.
import { useEffect } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { useAuth } from '../contexts/AuthContext'
import { pressFollow, runFollowChange } from '../lib/follows'
import { showNotice } from '../lib/notice'
import { takeFollow } from '../lib/pendingFollow'

export function useKeptFollow(): void {
  const { user } = useAuth()
  const qc = useQueryClient()
  useEffect(() => {
    // It leaves storage as it is read, so a reload can't send it again.
    const kept = user && takeFollow()
    if (!kept) return
    runFollowChange(qc, kept, () => pressFollow(qc, kept)).catch(() =>
      showNotice({ text: `You’re signed in, but we couldn’t follow ${kept.name || 'that'}. Please press Follow again.` }),
    )
  }, [user, qc])
}
