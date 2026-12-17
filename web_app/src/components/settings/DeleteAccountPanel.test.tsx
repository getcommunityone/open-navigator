// #4294: the delete account panel asks first, says what goes and what stays, and never claims success on an error.
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { DeleteAccountView, WHAT_GOES, WHAT_STAYS } from './DeleteAccountPanel'

const noop = () => {}
const render = (p: { asking?: boolean; busy?: boolean; error?: boolean } = {}) =>
  renderToStaticMarkup(
    <DeleteAccountView asking={p.asking ?? false} busy={p.busy ?? false} error={p.error ?? false} onAsk={noop} onKeep={noop} onDelete={noop} />,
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
    const html = render({ asking: true, error: true })
    expect(html).toContain('role="alert"')
    expect(html).toContain('nothing was changed')
    expect(html).toContain('mailto:')
  })
})
