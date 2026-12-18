import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import StoryShortcuts from './StoryShortcuts'
import { SHORTCUT_SCREENS } from '../../utils/storyShortcuts'
import { TOPIC_STORY_SCREENS } from '../../utils/topicStoryScreens'
import { STORIES } from '../../utils/dataStory'

vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }), useSavedLocation: () => null }))

const render = (ids: string[], active = 0) =>
  renderToStaticMarkup(
    <StoryShortcuts screens={ids.map((id) => ({ id }))} active={active} onJump={() => {}} stateCode={null} city={null} onApply={() => {}} onAskPlace={() => {}} />,
  )

describe('StoryShortcuts (#4256)', () => {
  it('shows a shortcut only for a screen the story has; Near me always', () => {
    const html = render(['overview', 'next-steps', 'recap'])
    for (const word of ['Overview', 'Near me', 'Take action']) expect(html).toContain(`>${word}<`)
    expect(html).not.toContain('Coming up')
    expect(html).not.toContain('Sources')
  })

  it('names the open one to a screen reader', () => {
    expect(render(['overview', 'upcoming', 'said', 'next-steps'], 1)).toMatch(/<button type="button" aria-current="step" data-shortcut="upcoming">/)
  })

  it('every shortcut opens a screen that both kinds of story really have', () => {
    const topic = TOPIC_STORY_SCREENS.map((s) => s.id as string)
    const data = STORIES['data-centers']!.screens.map((s) => s.id as string)
    for (const s of SHORTCUT_SCREENS.filter((x) => x.id !== 'near-me')) {
      expect(s.screens.some((id) => topic.includes(id)), `topic story: ${s.id}`).toBe(true)
      expect(s.screens.some((id) => data.includes(id)), `data story: ${s.id}`).toBe(true)
    }
  })
})
