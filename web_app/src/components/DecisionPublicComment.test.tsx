// #854: a decision's own public comment block. Test-only rows: nothing here is served.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { DecisionPublicCommentView, type DecisionStanceOneResponse } from './DecisionPublicComment'

const item = {
  event_decision_id: '101',
  headline: 'Approve the rezoning',
  jurisdiction_name: 'Testville',
  state_code: 'AL',
  speakers_for: 5,
  speakers_against: 2,
  speakers_question: 1,
  speakers_neutral: 0,
  speakers_total: 8,
  net_support: 3,
}

const render = (props: Parameters<typeof DecisionPublicCommentView>[0]) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <DecisionPublicCommentView {...props} />
    </MemoryRouter>,
  )

describe('DecisionPublicCommentView', () => {
  it('says "No public comment recorded" when the decision has no row, with no bar', () => {
    const html = render({ data: { available: true, item: null } })
    expect(html).toContain('No public comment recorded.')
    expect(html).toContain('data-no-public-comment')
    expect(html).not.toContain('Against ← → For')
  })

  it('says so when a row has no speakers, rather than draw an empty bar', () => {
    const data: DecisionStanceOneResponse = {
      available: true,
      item: { ...item, speakers_for: 0, speakers_against: 0, speakers_question: 0, speakers_total: 0, net_support: 0 },
    }
    expect(render({ data })).toContain('No public comment recorded.')
  })

  it('draws one bar with a takeaway title, the legend and the real counts', () => {
    const html = render({ data: { available: true, item }, place: 'Testville, Alabama', stateCode: 'AL' })
    expect(html).toContain('More speakers spoke for than against on this decision · Testville, Alabama')
    expect(html).toContain('2 against, 5 for, 1 asked a question, 0 no side')
    for (const label of ['Asked a question', 'Against', 'For']) expect(html.toLowerCase()).toContain(label.toLowerCase())
    expect(html).toContain('/decision-stance?state=AL')
    expect(html).not.toContain('No public comment recorded')
  })

  it('does not claim silence when the mart is unpublished or the load failed', () => {
    const unpublished = render({ data: { available: false, item: null } })
    expect(unpublished).toContain('isn&#x27;t published yet')
    expect(unpublished).not.toContain('No public comment recorded')
    const failed = render({ isError: true })
    expect(failed).toContain('can&#x27;t be loaded right now')
    expect(failed).not.toContain('No public comment recorded')
  })

  it('renders nothing while loading', () => {
    expect(render({ isLoading: true })).toBe('')
  })
})
