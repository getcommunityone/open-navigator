// The signed-in reader's follows. Signed out there are none, and nothing is asked of the server.
import { useQuery } from '@tanstack/react-query'
import { useAuth } from '../../contexts/AuthContext'
import { fetchMyFollows, followKeys, type FollowItem } from '../../lib/follows'

export interface ReaderFollows {
  signedIn: boolean
  follows: FollowItem[]
  pending: boolean
  failed: boolean
}

export function useReaderFollows(): ReaderFollows {
  const { isAuthenticated, isLoading } = useAuth()
  const q = useQuery({
    queryKey: followKeys.list(),
    queryFn: () => fetchMyFollows(),
    enabled: isAuthenticated,
    retry: 1,
    staleTime: 30_000,
  })
  return {
    signedIn: isAuthenticated,
    follows: isAuthenticated ? (q.data ?? []) : [],
    pending: isLoading || (isAuthenticated && q.isPending),
    failed: isAuthenticated && q.isError,
  }
}
