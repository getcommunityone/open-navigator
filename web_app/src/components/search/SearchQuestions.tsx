import { useQuery } from '@tanstack/react-query'
import api from '../../lib/api'

interface Question {
  question_id: string
  canonical_text: string
  discussion_meeting_count: number
}

/** The questions the most recorded meetings discussed, everywhere we cover. A plain ranking, not a trend. */
const top = (questions: Question[]) =>
  [...questions].sort((a, b) => b.discussion_meeting_count - a.discussion_meeting_count).slice(0, 5)

/**
 * The words a question is about ("Should we build bike lanes and paths?" → "bike lanes"). Search finds words in
 * records; it can only match a question itself to a few decisions, so filtering by the question finds nothing in
 * most places.
 */
const questionWords = (question: string) =>
  question
    .replace(/^should .*?\b(allow|build|use|award|fund|require|ban|expand|adopt|create|add|raise|cut)\s+/i, '')
    .replace(/^(new|more|the|a|an|automated)\s+/i, '')
    .replace(/\s+and paths\b/i, '')
    .replace(/\?\s*$/, '')

/** What home's search offers before a search (`/search` keeps its own `SearchStart`). */
export default function SearchQuestions({ onPick }: { onPick: (words: string) => void }) {
  const { data } = useQuery<Question[]>({
    queryKey: ['search-start-questions'],
    queryFn: async () => (await api.get('/policy-question/')).data,
    staleTime: 60 * 60_000,
  })
  const questions = top(data ?? [])
  if (questions.length === 0) return null
  return (
    <section className="mb-6" aria-labelledby="search-start-h" data-testid="search-start">
      <h2 id="search-start-h" className="text-base font-semibold text-gray-900">
        Most discussed questions across the country
      </h2>
      <div className="mt-2 flex flex-wrap gap-2">
        {questions.map((q) => (
          <button
            key={q.question_id}
            type="button"
            onClick={() => onPick(questionWords(q.canonical_text))}
            className="inline-flex min-h-[44px] items-center rounded-full border border-gray-300 bg-white px-4 text-left text-sm font-medium text-gray-900 hover:border-teal-700 hover:bg-teal-50"
          >
            {q.canonical_text}
          </button>
        ))}
      </div>
    </section>
  )
}
