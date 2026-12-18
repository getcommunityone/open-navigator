// #4294: the delete account panel asks first, says what goes and what stays, and never claims success on an error.
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { DeleteAccountView, deleteProblem, WHAT_GOES, WHAT_STAYS, type DeleteProblem } from './DeleteAccountPanel'

const noop = () => {}
const render = (p: { asking?: boolean; busy?: boolean; problem?: DeleteProblem } = {}) =>
  renderToStaticMarkup(
    <DeleteAccountView asking={p.asking ?? false} busy={p.busy ?? false} problem={p.problem ?? null} onAsk={noop} onKeep={noop} onDelete={noop} />,
  )

describe('DeleteAccountView', () => {
  it('says what goes and what stays before anything can be deleted', () => {
    const html = render()
    expect(html).toContain(WHAT_GOES)
    expect(html).toContain(WHAT_STAYS)
    expect(html).not.toContain('Yes, delete my account')
  })

  it('asks before deleting, with a way to keep the account', () => {
    const html = render({ asking: true })
    expect(html).toContain('This can&#x27;t be undone')
    expect(html).toContain('Yes, delete my account')
    expect(html).toContain('Keep my account')
  })

  it('shows it is working, and blocks both buttons meanwhile', () => {
    const html = render({ asking: true, busy: true })
    expect(html).toContain('Deleting…')
    expect(html.match(/aria-disabled="true"/g)).toHaveLength(2)
  })

  it('on an error says nothing was changed and how to reach us', () => {
    const html = render({ asking: true, problem: 'unchanged' })
    expect(html).toContain('role="alert"')
    expect(html).toContain('nothing was changed')
    expect(html).toContain('mailto:')
  })

  it('never says nothing was changed unless the API said so', () => {
    expect(deleteProblem({ response: { status: 503 } })).toBe('unchanged')
    for (const error of [{ response: { status: 401 } }, { response: { status: 504 } }, new Error('timeout'), null]) {
      expect(deleteProblem(error)).toBe('unknown')
    }
    const html = render({ asking: true, problem: 'unknown' })
    expect(html).toContain('tell whether your account was deleted')
    expect(html).not.toContain('nothing was changed')
  })
})
