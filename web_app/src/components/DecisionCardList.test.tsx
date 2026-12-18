import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import DecisionCardList, { decisionCardLens } from './DecisionCardList'
import { DISPUTED_DEFINITION, decisionListTitle, defaultDecisionSort } from '../utils/decisionSort'

// Static render: the query never runs, so the list is in its loading state; the heading and the definition line
// render above it either way.
const render = (props: Parameters<typeof DecisionCardList>[0]) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <DecisionCardList {...props} />
      </MemoryRouter>
    </QueryClientProvider>,
  )

describe('DecisionCardList disputed rule (#4567)', () => {
  it('says what disputed means while the list is on Most disputed', () => {
    const html = render({ title: (sort) => decisionListTitle(sort, null, 'AL') })
    expect(html).toContain('data-testid="disputed-definition"')
    expect(html).toContain(DISPUTED_DEFINITION)
    expect(html).toContain('Most disputed decisions in the past two years in AL')
  })

  it('a scoped list opens on Most recent, lists every decision and shows no definition', () => {
    const html = render({ meetingId: 7, title: (sort) => decisionListTitle(sort, 'Budget', '') })
    expect(html).not.toContain('disputed-definition')
    expect(html).toContain('Decisions on Budget')
  })

  it('opens unscoped lists on Most disputed and scoped ones on Most recent', () => {
    expect(defaultDecisionSort({})).toBe('contested')
    expect(defaultDecisionSort({ topicIds: [] })).toBe('contested')
    expect(defaultDecisionSort({ topicIds: [51] })).toBe('recent')
    expect(defaultDecisionSort({ causeId: 'health' })).toBe('recent')
    expect(defaultDecisionSort({ questionId: 'q1' })).toBe('recent')
    expect(defaultDecisionSort({ meetingId: 0 })).toBe('recent')
  })

  it('titles say what the sort lists', () => {
    expect(decisionListTitle('contested', 'Housing', 'GA')).toBe('Disputed decisions on Housing in the past two years in GA')
    expect(decisionListTitle('recent', 'Housing', 'GA')).toBe('Decisions on Housing in GA')
    expect(decisionListTitle('interesting', null, '')).toBe('Decisions')
  })

  it('cards say "Disputed decisions" only on the disputed sort (review of #4581)', () => {
    expect(decisionCardLens('contested').label).toBe('Disputed decisions')
    expect(decisionCardLens('recent').label).toBe('Decision')
    expect(decisionCardLens('interesting').label).not.toMatch(/disputed/i)
  })
})
