import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { QuestionScreen, VerdictScreen, type VoteState } from './StoryVoteScreens'
import type { StoryScope, StoryScreen } from '../../utils/dataStory'

const question = {
  id: 1,
  slug: 'data-centers',
  text: 'Should your town welcome more data centers?',
  place_text: 'Should {place} welcome more data centers?',
  options: [
    { id: 'yes', label: 'Yes' },
    { id: 'no', label: 'No' },
  ],
}

const vote: VoteState = {
  question: question as unknown as VoteState['question'],
  loading: false,
  failed: false,
  onRetryLoad: vi.fn(),
  before: null,
  after: null,
  pending: null,
  error: null,
  onAnswer: vi.fn(),
}

const scope: StoryScope = {
  stateCode: 'AL',
  stateName: 'Alabama',
  city: 'Tuscaloosa',
}

const makeScreen = (id: string): StoryScreen => ({
  id,
  eyebrow: 'Your take',
  kind: 'question',
  data: {},
} as unknown as StoryScreen)

describe('StoryVoteScreens accessibility (#4782)', () => {
  it('links QuestionScreen stance buttons to the question heading via aria-describedby', () => {
    const out = renderToStaticMarkup(
      <MemoryRouter>
        <QuestionScreen
          screen={makeScreen('q1')}
          index={0}
          text={{ headline: 'Should your town welcome more data centers?' } as never}
          scope={scope}
          vote={vote}
          active
          nextLabel="Next"
          onNext={vi.fn()}
        />
      </MemoryRouter>,
    )
    expect(out).toContain('id="story-h-q1"')
    expect(out).toContain('aria-describedby="story-h-q1"')
    expect(out.match(/aria-describedby="story-h-q1"/g)).toHaveLength(2)
  })

  it('links VerdictScreen stance buttons to the question statement via aria-describedby', () => {
    const out = renderToStaticMarkup(
      <MemoryRouter>
        <VerdictScreen
          screen={makeScreen('v1')}
          index={1}
          text={{ headline: 'After reading' } as never}
          scope={scope}
          vote={vote}
          active
          nextLabel={null}
          onNext={vi.fn()}
          results={undefined}
          resultsFailed={false}
          fresh={false}
          links={{ dataCenters: '/data-centers', decisions: '/decisions' }}
        />
      </MemoryRouter>,
    )
    expect(out).toContain('id="story-q-v1"')
    expect(out).toContain('aria-describedby="story-q-v1"')
    expect(out.match(/aria-describedby="story-q-v1"/g)).toHaveLength(2)
  })
})
