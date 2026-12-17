import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import DollarAsk, { askQuiet, askSeen, DollarAskView, keepAskQuiet, markAskSeen, PAYPAL_DONATE_URL, ZEFFY_FORM_URL } from './DollarAsk'

const base = { action: 'add_public_hearing', topic: 'data-centers', stateCode: 'AL', onDismiss: () => {} }

function store(): Pick<Storage, 'getItem' | 'setItem'> {
  const m = new Map<string, string>()
  return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => void m.set(k, v) }
}

describe('DollarAsk (#4224)', () => {
  it('asks for $1 a year with the reason, a link to our Zeffy form and a way to say no', () => {
    const html = renderToStaticMarkup(<DollarAskView {...base} />)
    expect(html).toContain('Did this help?')
    expect(html).toContain('small nonprofit')
    expect(html).toContain('Give $1 a year')
    expect(html).toContain(`href="${ZEFFY_FORM_URL}"`)
    expect(html).toContain('Use PayPal')
    expect(html).toContain(`href="${PAYPAL_DONATE_URL}"`)
    expect(html).toContain('Not now')
    expect(html).toContain('change to $0')
  })

  it('shows no amount other than the $1 ask and the $0 tip', () => {
    const amounts = renderToStaticMarkup(<DollarAskView {...base} />).match(/\$\d+/g) ?? []
    expect([...new Set(amounts)].sort()).toEqual(['$0', '$1'])
  })

  it('is shown only on a page about a state where we may ask (#4339)', () => {
    const ask = (stateCode: string | null) => renderToStaticMarkup(<DollarAsk action="" topic="" stateCode={stateCode} />)
    expect(ask('AL')).toContain('Give $1 a year')
    for (const s of ['GA', 'CA', null]) expect(ask(s)).toBe('')
  })

  it('says the gift repeats', () => {
    expect(renderToStaticMarkup(<DollarAskView {...base} />)).toContain('repeats every year until you stop it')
  })

  it('stays away 90 days after a no and a year after a press to give (#4288)', () => {
    const day = 24 * 60 * 60 * 1000
    const s = store()
    expect(askQuiet(0, s)).toBe(false)
    keepAskQuiet('no', 0, s)
    expect([askQuiet(89 * day, s), askQuiet(90 * day, s)]).toEqual([true, false])
    keepAskQuiet('gave', 0, s)
    expect([askQuiet(364 * day, s), askQuiet(365 * day, s)]).toEqual([true, false])
    const blocked = { getItem: () => { throw new Error('blocked') }, setItem: () => { throw new Error('blocked') } }
    expect(askQuiet(0, blocked)).toBe(false)
    expect(() => keepAskQuiet('no', 0, blocked)).not.toThrow()
  })

  it('takes its own question when it ends a page', () => {
    expect(renderToStaticMarkup(<DollarAskView {...base} lead="Was this page useful?" />)).toContain('Was this page useful?')
  })

  it('is asked once per visit, and blocked storage breaks nothing', () => {
    const s = store()
    expect(askSeen(s)).toBe(false)
    markAskSeen(s)
    expect(askSeen(s)).toBe(true)
    const blocked = { getItem: () => { throw new Error('blocked') }, setItem: () => { throw new Error('blocked') } }
    expect(askSeen(blocked)).toBe(false)
    expect(() => markAskSeen(blocked)).not.toThrow()
    expect(askSeen(null)).toBe(false)
  })
})
