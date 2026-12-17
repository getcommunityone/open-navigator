import { useQuery } from '@tanstack/react-query'
import { Navigate, useParams } from 'react-router-dom'
import LoadError from '../components/loading/LoadError'
import PageSkeleton from '../components/loading/PageSkeleton'
import api from '../lib/api'
import NotFound from './NotFound'

const isMissing = (error: unknown) => (error as { response?: { status?: number } } | null)?.response?.status === 404

/** `/topics/<id>`, a link search used to give (#4282): opens the topic's decision or meeting. */
export default function TopicLinkRedirect() {
  const { topicId = '' } = useParams<{ topicId: string }>()
  const { data, error, refetch } = useQuery({
    queryKey: ['event-topic-link', topicId],
    queryFn: async () => (await api.get<{ url: string }>(`/event-topic/${encodeURIComponent(topicId)}`)).data,
    retry: (count, err) => !isMissing(err) && count < 2,
  })
  if (data) return <Navigate to={data.url} replace />
  if (isMissing(error)) return <NotFound />
  if (error) return <LoadError what="this topic" onRetry={() => void refetch()} />
  return <PageSkeleton what="this topic" />
}
