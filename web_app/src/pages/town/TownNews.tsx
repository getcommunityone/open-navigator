// The Local News tab of Your town (#4219): headlines from the newsrooms that reported them, never our own reporting.
import LoadError from '../../components/loading/LoadError'
import PanelSkeleton from '../../components/loading/PanelSkeleton'
import PlaceNewsList from '../../components/place/PlaceNewsList'
import TownFollow from '../../components/place/TownFollow'
import { usePlaceNews } from '../../hooks/usePlaceNews'
import { newsCheckedLabel } from '../../utils/newsChecked'
import { useDocumentTitle } from '../../utils/useDocumentTitle'
import { townLabel, useTown } from './TownLayout'

export default function TownNews() {
  const place = useTown()
  const { data, isPending, isError, refetch } = usePlaceNews(place.jurisdiction_id)
  useDocumentTitle(`Local news: ${townLabel(place)}`)
  const checked = newsCheckedLabel(data?.checked_at)
  return (
    <div data-testid="town-news">
      <h1 className="text-3xl font-bold text-gray-900">{place.name} in the news</h1>
      {checked && (
        <p className="mt-1 text-sm text-gray-600" data-testid="news-checked">
          {checked}
        </p>
      )}
      <p className="mt-2 text-gray-700">Each headline opens the newsroom that reported it.</p>
      {isPending && <PanelSkeleton what="the news" minHeight={240} />}
      {isError && <LoadError what="the news" onRetry={() => void refetch()} />}
      {data && data.items.length === 0 && (
        <p className="mt-4 rounded-lg border border-gray-200 bg-white p-6 text-gray-700" data-testid="no-news">
          We have no news stories for {place.name} yet.
        </p>
      )}
      {data && data.items.length > 0 && (
        <div className="mt-4">
          <PlaceNewsList items={data.items} />
        </div>
      )}
      <TownFollow place={place} kind="follow" />
    </div>
  )
}
