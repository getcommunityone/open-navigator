import { describe, expect, it } from 'vitest'
import type { UpcomingItem } from '../api/topicUpcoming'
import { onAgenda, sentencePlace } from './dataCenterComingUp'

const item = (upcoming_id: string, match_basis: UpcomingItem['match_basis']) => ({ upcoming_id, match_basis }) as UpcomingItem

describe('Coming up on the data center page (#4355)', () => {
  it('lists agendas, notices and hosted events, and leaves out places that only discussed it before', () => {
    const items = [item('a', 'agenda_text'), item('b', 'place_discussed_before'), item('c', 'official_notice'), item('d', 'hosted_by_org')]
    expect(onAgenda({ items }).map((i) => i.upcoming_id)).toEqual(['a', 'c', 'd'])
    expect(onAgenda(undefined)).toEqual([])
  })

  it('names the place as a sentence does', () => {
    expect(sentencePlace('National')).toBe('the country')
    expect(sentencePlace('Alabama')).toBe('Alabama')
  })
})
