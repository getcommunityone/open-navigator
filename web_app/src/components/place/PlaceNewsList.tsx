// A town's news stories (#4219): the newsroom's headline, its name and the date, linked to the newsroom's own page.
// A story from the place's own news site also links to the Internet Archive's saved copy (#4916).
import type { NewsItem } from '../../api/news'
import { newsDate } from '../stance/NewsBlock'

export default function PlaceNewsList({ items, heading: Heading = 'h2' }: { items: NewsItem[]; heading?: 'h2' | 'h3' }) {
  return (
    <ul className="divide-y divide-gray-200" data-testid="place-news">
      {items.map((n) => (
        <li key={n.news_story_id} className="py-4">
          <p className="text-sm font-semibold text-teal-800">
            {[n.publisher, newsDate(n.story_at, n.story_at_precision)].filter(Boolean).join(' · ')}
          </p>
          <Heading className="mt-0.5 text-lg font-bold leading-snug text-gray-900">
            {/* A pasted story can have only a search for its headline (#3199): that is never shown as the story itself. */}
            {n.url_kind === 'search' ? (
              n.title
            ) : (
              <a href={n.url} target="_blank" rel="noopener noreferrer" className="hover:underline">
                {n.title}
              </a>
            )}
          </Heading>
          {n.url_kind === 'search' && (
            <a href={n.url} target="_blank" rel="noopener noreferrer" className="text-sm font-semibold text-teal-800 underline">
              Search for this story
            </a>
          )}
          {/* A story from the place's own news site (#4916): the Internet Archive's copy of the page that listed it. */}
          {n.archive_url && (
            <a
              href={n.archive_url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm font-semibold text-teal-800 underline"
              data-testid="news-archive-link"
            >
              Saved copy at the Internet Archive
            </a>
          )}
        </li>
      ))}
    </ul>
  )
}
