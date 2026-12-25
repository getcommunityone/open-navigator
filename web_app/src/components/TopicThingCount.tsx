import { useQuery } from '@tanstack/react-query'
import InlineSkeleton from './loading/InlineSkeleton'
import HowCalculated from './stance/HowCalculated'
import type { TopicThing } from '../utils/topicThings'

/**
 * A topic tile's one big number (#5250): how many of the thing itself we hold. These counts are kept by state, so on a
 * town's page the words name the state they cover. With no answer it falls back to the topic's description.
 */
export default function TopicThingCount({ thing, stateCode, stateName, blurb }: { thing: TopicThing; stateCode?: string; stateName: string | null; blurb: string }) {
  const q = useQuery({ queryKey: thing.queryKey(stateCode), queryFn: () => thing.load(stateCode), staleTime: 10 * 60_000, retry: 1 })
  if (q.isPending) {
    return (
      <p className="stories-count" aria-busy="true">
        <span className="stories-count-num"><InlineSkeleton width="4ch" /></span>
      </p>
    )
  }
  const data = q.data as never
  const n = q.isError ? null : thing.count(data, stateCode)
  if (n == null) return <p className="stance-lede">{blurb}</p>
  const where = stateName ? ` in ${stateName}` : ''
  const years = thing.years?.(data)
  return (
    <p className="stories-count" data-testid="story-thing-count">
      {n > 0 ? (
        <>
          <span className="stories-count-num">{n.toLocaleString('en-US')}</span>{' '}
          <span className="stories-count-words">
            {n === 1 ? thing.one : thing.many}
            {where}
            {years ? `, ${years}` : ''}
          </span>
        </>
      ) : (
        <span className="stories-count-words">
          No {thing.many} on our list{where}
        </span>
      )}{' '}
      <span className="stories-count-how">
        <HowCalculated caption={{ basis: thing.how }} />
      </span>
      <span className="stories-count-source">{thing.source}</span>
    </p>
  )
}
