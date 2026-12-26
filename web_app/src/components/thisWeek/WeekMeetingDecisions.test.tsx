// Test-only meetings: nothing here is served.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { EditionLine } from '../../api/editions'
import WeekMeetingDecisions from './WeekMeetingDecisions'

const draw = (lineCount: number) => {
  const client = new QueryClient()
  client.setQueryData(['this-week', 'meeting-decisions', 'vid'], [
    { event_decision_id: '1', headline: 'First' },
    { event_decision_id: '2', headline: 'Second' },
  ])
  const meetings = [{ source_id: 'vid', decision_count: lineCount, title: 'Board' } as EditionLine]
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <WeekMeetingDecisions meetings={meetings} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('WeekMeetingDecisions (#5386, #5103)', () => {
  it('counts the rows it lists', () => {
    const html = draw(2)
    expect(html).toContain('2 decisions')
    expect(html.match(/href="\/decisions\//g)).toHaveLength(2)
  })

  it('shows nothing when the rows disagree with the meeting line', () => {
    expect(draw(3)).toBe('')
  })
})
