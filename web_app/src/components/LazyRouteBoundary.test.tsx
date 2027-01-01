import { readFileSync } from 'node:fs'
import type { ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import LazyRouteBoundary from './LazyRouteBoundary'

/** The boundary as React drives it, without a browser: an error, then new props from the next page. */
function mounted(path: string) {
  const boundary = new LazyRouteBoundary({ name: 'this page', resetKey: path, children: `page ${path}` })
  boundary.setState = (next) => {
    boundary.state = { ...boundary.state, ...(next as object) }
  }
  const go = (to: string) => {
    const before = boundary.props
    ;(boundary as { props: typeof before }).props = { ...before, resetKey: to, children: `page ${to}` }
    boundary.componentDidUpdate(before)
  }
  const fail = (error: Error) => {
    boundary.state = { ...boundary.state, ...LazyRouteBoundary.getDerivedStateFromError(error) }
  }
  return { boundary, go, fail, html: () => renderToStaticMarkup(boundary.render() as ReactElement) }
}

describe('LazyRouteBoundary (#5947)', () => {
  it('shows the next page after one that failed', () => {
    const page = mounted('/meetings')
    page.fail(new Error('the network dropped'))
    expect(page.html()).toContain('role="alert"')
    page.go('/meetings') // the same page again: still the message, so a page that always throws can't loop
    expect(page.html()).toContain('role="alert"')
    page.go('/decisions')
    expect(page.html()).toContain('page /decisions')
    expect(page.html()).not.toContain('role="alert"')
  })

  it('leaves a page that works, and a reload on its way, alone', () => {
    const page = mounted('/meetings')
    const state = page.boundary.state
    page.go('/decisions')
    expect(page.boundary.state).toBe(state)
    page.fail(new Error('an old file'))
    page.boundary.state = { ...page.boundary.state, reloading: true }
    page.go('/meetings')
    expect(page.boundary.state).toMatchObject({ failed: true, reloading: true })
  })

  it('is told the path by the layout, and is not remounted by it', () => {
    const layout = readFileSync(new URL('./Layout.tsx', import.meta.url), 'utf8')
    expect(layout).toMatch(/<LazyRouteBoundary name="this page" resetKey=\{routerLocation\.pathname\}>/)
  })
})
