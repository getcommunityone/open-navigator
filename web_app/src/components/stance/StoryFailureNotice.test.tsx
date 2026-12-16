import { isValidElement, type ReactElement, type ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import StoryFailureNotice from './StoryFailureNotice'

/** Every element in a rendered tree (the component has no hooks, so calling it returns its tree). */
function elements(node: ReactNode): ReactElement<Record<string, unknown>>[] {
  if (!isValidElement(node)) return Array.isArray(node) ? node.flatMap(elements) : []
  const el = node as ReactElement<{ children?: ReactNode }>
  return [el as ReactElement<Record<string, unknown>>, ...elements(el.props.children)]
}

describe('StoryFailureNotice (#1694)', () => {
  it('renders nothing for a single failure (the screen keeps its own Try again)', () => {
    expect(renderToStaticMarkup(<StoryFailureNotice failed={['job-claims']} onRetry={() => {}} />)).toBe('')
    expect(renderToStaticMarkup(<StoryFailureNotice failed={[]} onRetry={() => {}} />)).toBe('')
  })

  it('says how many parts failed, with one Try again that retries them all', () => {
    const html = renderToStaticMarkup(<StoryFailureNotice failed={['job-claims', 'decisions']} onRetry={() => {}} />)
    expect(html).toContain('role="alert"')
    expect(html).toContain('2 parts of this story could not be loaded right now.')
    expect(html.match(/<button/g)).toHaveLength(1)

    const onRetry = vi.fn()
    const buttons = elements(StoryFailureNotice({ failed: ['job-claims', 'decisions'], onRetry })).filter((e) => e.type === 'button')
    expect(buttons).toHaveLength(1)
    ;(buttons[0]!.props.onClick as () => void)()
    expect(onRetry).toHaveBeenCalledTimes(1)
  })
})
