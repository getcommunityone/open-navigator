// Follow and unfollow, the message each shows, and its Undo (#5593). The server here is a stand-in that keeps follows the way
// `api/routes/follows.py` does: a new follow starts with its email on. Every town and topic is made up for the test.
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const server = vi.hoisted(() => ({ follows: new Map<string, boolean>(), allOff: false, down: new Set<string>(), lost: new Set<string>(), sent: [] as string[] }))
const ga = vi.hoisted(() => ({ events: [] as string[] }))
vi.mock('./analytics', () => ({ track: (name: string) => ga.events.push(name) }))
vi.mock('./api', () => {
  const key = (t: string, id: string) => `${t}|${id}`
  const ask = (method: string) => {
    server.sent.push(method)
    if (server.down.has(method)) throw new Error(`${method} refused`)
  }
  /** The server did the work and its answer never came back. */
  const answer = <T,>(method: string, body: T): T => {
    if (server.lost.has(method)) throw new Error(`${method} timed out`)
    return body
  }
  const state = (t: string, id: string, created: boolean) => {
    const on = server.follows.get(key(t, id))
    return { data: { target_type: t, target_id: id, following: on !== undefined, follower_count: on === undefined ? 0 : 1, created, weekly_email: t === 'place' && on === true, topic_alerts: t === 'topic' && on === true } }
  }
  return {
    default: {
      get: async (url: string, { params }: { params?: { target_type: string; target_id: string } } = {}) => {
        if (url === '/me/email-prefs') return { data: { alert_frequency: 'weekly', all_off: server.allOff } }
        ask('GET')
        const notify = server.follows.get(key(params!.target_type, params!.target_id))
        return { data: { follows: notify === undefined ? [] : [{ target_type: params!.target_type, target_id: params!.target_id, notify }] } }
      },
      post: async (_: string, b: { target_type: string; target_id: string }) => {
        ask('POST')
        const k = key(b.target_type, b.target_id)
        const created = !server.follows.has(k)
        if (created) server.follows.set(k, b.target_type !== 'leader')
        return answer('POST', state(b.target_type, b.target_id, created))
      },
      put: async (_: string, b: { target_type: string; target_uid: string; on: boolean }) => {
        ask('PUT')
        if (!server.follows.has(key(b.target_type, b.target_uid))) throw new Error('404')
        server.follows.set(key(b.target_type, b.target_uid), b.on)
        return { data: { ...b, changed: true } }
      },
      delete: async (url: string) => {
        ask('DELETE')
        const q = new URLSearchParams(url.split('?')[1])
        server.follows.delete(key(q.get('target_type')!, q.get('target_id')!))
        return answer('DELETE', state(q.get('target_type')!, q.get('target_id')!, false))
      },
    },
  }
})

import { followKeys, pressFollow, pressUnfollow, useFollowNotify, useSubscribeWeekly, type FollowTarget } from './follows'
import { clearNotice, currentNotice, undoNotice } from './notice'

const town: FollowTarget = { type: 'place', id: 'testville_1', name: 'Testville', stateCode: 'AL' }
const topic: FollowTarget = { type: 'topic', id: 'test-topic', name: 'Test topic' }
const leader: FollowTarget = { type: 'leader', id: 'ocd-person/test-1', name: 'Pat Test Jr.' }
const TOWN = 'place|testville_1'
let qc: QueryClient
const said = () => currentNotice()!.text
const undo = () => undoNotice(currentNotice()!)
/** What the button, and the email switch beside it, show. */
const shows = (t: FollowTarget) => ({ following: qc.getQueryData(followKeys.mine(t.type, t.id)), email: qc.getQueryData(followKeys.notify(t.type as 'place', t.id)) })

beforeEach(() => {
  qc = new QueryClient()
  Object.assign(server, { allOff: false })
  server.follows.clear()
  server.down.clear()
  server.lost.clear()
  server.sent.length = 0
  ga.events.length = 0
})
afterEach(() => clearNotice())

describe('Follow', () => {
  it('says what is on now, for a town, a topic and an official', async () => {
    await pressFollow(qc, town)
    expect(said()).toBe('Following Testville. Its weekly email is on.')
    expect(shows(town)).toEqual({ following: true, email: true })
    await pressFollow(qc, topic)
    expect(said()).toMatch(/^Following .*test topic\. Its alerts are on\.$/i)
    await pressFollow(qc, leader)
    expect(said()).toBe('Following Pat Test Jr.')
  })

  it('is taken out by Undo, with the email it turned on', async () => {
    await pressFollow(qc, town)
    await undo()
    expect(server.follows.size).toBe(0)
    expect(shows(town)).toEqual({ following: false, email: false })
  })

  it('has no Undo when the reader already followed it, and changes nothing', async () => {
    server.follows.set(TOWN, false)
    await pressFollow(qc, town)
    expect(said()).toBe('You already follow Testville. Its weekly email is off.')
    expect(currentNotice()!.undo).toBeUndefined()
    expect(server.follows.get(TOWN)).toBe(false)
    expect(ga.events).toEqual([])
  })

  it('never says an email is coming to a reader who stopped all of ours', async () => {
    server.allOff = true
    await pressFollow(qc, town)
    expect(said()).toBe('Following Testville. You stopped all email from us, so its weekly email won’t come.')
  })

  it('is counted once, after the server stored it, and Undo counts nothing', async () => {
    await pressFollow(qc, town)
    expect(ga.events).toEqual(['follow', 'subscribe_town_newsletter'])
    await undo()
    await pressUnfollow(qc, topic)
    expect(ga.events).toHaveLength(2)
    server.down.add('POST')
    await expect(pressFollow(qc, town)).rejects.toThrow()
    expect(ga.events).toHaveLength(2)
  })
})

describe('the message never says something about the email that the reader has just changed', () => {
  /** What a hook gives a component, to press. */
  const hook = <T,>(use: () => T): T => {
    let given: T | undefined
    const Reader = () => ((given = use()), null)
    renderToStaticMarkup(createElement(QueryClientProvider, { client: qc }, createElement(Reader)))
    return given!
  }

  it('“is on” goes when they turn it off at the switch', async () => {
    await pressFollow(qc, town)
    hook(() => useFollowNotify('place', town.id, { enabled: true })).set(false)
    await vi.waitFor(() => expect(currentNotice()).toBeNull())
    expect(server.follows.get(TOWN)).toBe(false)
  })

  it('“is off” goes when they turn it on', async () => {
    server.follows.set(TOWN, false)
    await pressFollow(qc, town)
    expect(said()).toContain('is off')
    hook(() => useSubscribeWeekly(town.id, town.name)).mutate()
    await vi.waitFor(() => expect(currentNotice()).toBeNull())
    expect(server.follows.get(TOWN)).toBe(true)
  })
})

describe('Undo of an unfollow puts the email back as it was', () => {
  for (const on of [true, false]) {
    it(`a town whose weekly email was ${on ? 'on' : 'off'}`, async () => {
      server.follows.set(TOWN, on)
      await pressUnfollow(qc, town)
      expect(said()).toBe(on ? 'Unfollowed Testville. Its weekly email is off.' : 'Unfollowed Testville.')
      expect(server.follows.size).toBe(0)
      expect(shows(town).following).toBe(false)
      ga.events.length = 0
      await undo()
      expect(server.follows.get(TOWN)).toBe(on)
      expect(shows(town)).toEqual({ following: true, email: on })
      expect(currentNotice()).toBeNull()
      expect(ga.events).toEqual([])
    })
    it(`a topic whose alerts were ${on ? 'on' : 'off'}`, async () => {
      server.follows.set('topic|test-topic', on)
      await pressUnfollow(qc, topic)
      await undo()
      expect(server.follows.get('topic|test-topic')).toBe(on)
      expect(shows(topic)).toEqual({ following: true, email: on })
    })
  }

  it('an official, who has no email', async () => {
    server.follows.set('leader|ocd-person/test-1', false)
    await pressUnfollow(qc, leader)
    await undo()
    expect(server.follows.has('leader|ocd-person/test-1')).toBe(true)
    expect(server.sent).not.toContain('PUT')
  })

  it('uses the server’s setting, not one this page read earlier', async () => {
    server.follows.set(TOWN, false)
    qc.setQueryData(followKeys.notify('place', town.id), true)
    await pressUnfollow(qc, town)
    await undo()
    expect(server.follows.get(TOWN)).toBe(false)
  })

  it('offers no Undo when that setting can’t be read, rather than guess', async () => {
    server.follows.set(TOWN, false)
    server.down.add('GET')
    await pressUnfollow(qc, town)
    expect(server.follows.size).toBe(0)
    expect(currentNotice()!.undo).toBeUndefined()
  })

  it('leaves a follow made again somewhere else as it was set there', async () => {
    server.follows.set(TOWN, true)
    await pressUnfollow(qc, town)
    server.follows.set(TOWN, false)
    await undo()
    expect(server.follows.get(TOWN)).toBe(false)
    expect(shows(town)).toEqual({ following: true, email: false })
  })
})

describe('an Undo the server refuses', () => {
  it('of a follow: says so, and the button still reads Following', async () => {
    await pressFollow(qc, town)
    server.down.add('DELETE')
    await undo()
    expect(said()).toBe('We couldn’t undo that. You follow Testville. Its weekly email is on.')
    expect(shows(town)).toEqual({ following: true, email: true })
  })

  it('of an unfollow: says so, and the button reads Follow', async () => {
    server.follows.set(TOWN, true)
    await pressUnfollow(qc, town)
    server.down.add('POST')
    await undo()
    expect(said()).toBe('We couldn’t undo that. You don’t follow Testville.')
    expect(shows(town).following).toBe(false)
  })

  it('never leaves an email on that the reader had off: the follow comes back out', async () => {
    server.follows.set(TOWN, false)
    await pressUnfollow(qc, town)
    server.down.add('PUT')
    await undo()
    expect(server.follows.size).toBe(0)
    expect(said()).toBe('We couldn’t undo that. You don’t follow Testville.')
  })

  it('says the email is on when even that is refused, with the way to Settings', async () => {
    server.follows.set(TOWN, false)
    await pressUnfollow(qc, town)
    server.down.add('PUT').add('DELETE')
    await undo()
    expect(said()).toBe('We couldn’t undo that. You follow Testville. Its weekly email is on.')
    expect(currentNotice()!.link!.label).toBe('Settings')
    expect(shows(town)).toEqual({ following: true, email: true })
  })

  it('says to check in Settings when nothing can be read', async () => {
    server.follows.set(TOWN, true)
    await pressUnfollow(qc, town)
    server.down.add('POST').add('GET')
    await undo()
    expect(said()).toBe('We couldn’t undo that. Check whether you follow Testville in Settings.')
  })
})

describe('an Undo the server did, whose answer was lost', () => {
  for (const on of [true, false]) {
    it(`of an unfollow: the weekly email is ${on ? 'on' : 'off'} as it was, and nothing says it failed`, async () => {
      server.follows.set(TOWN, on)
      await pressUnfollow(qc, town)
      server.lost.add('POST')
      await undo()
      expect(server.follows.get(TOWN)).toBe(on)
      expect(shows(town)).toEqual({ following: true, email: on })
      expect(currentNotice()).toBeNull()
    })
  }

  it('of an unfollow, when the email can’t be turned off either: no follow is left with it on', async () => {
    server.follows.set(TOWN, false)
    await pressUnfollow(qc, town)
    server.lost.add('POST')
    server.down.add('PUT')
    await undo()
    expect(server.follows.size).toBe(0)
    expect(said()).toBe('We couldn’t undo that. You don’t follow Testville.')
  })

  it('of a follow: it is out, and nothing says it failed', async () => {
    await pressFollow(qc, town)
    server.lost.add('DELETE')
    await undo()
    expect(server.follows.size).toBe(0)
    expect(shows(town)).toEqual({ following: false, email: false })
    expect(currentNotice()).toBeNull()
  })
})

describe('while an Undo is on its way', () => {
  it('every button for the town waits for it', async () => {
    await pressFollow(qc, town)
    const going = undo()
    expect(qc.isMutating({ mutationKey: followKeys.change('place', town.id) })).toBe(1)
    expect(qc.isMutating({ mutationKey: followKeys.change('place', 'other_2') })).toBe(0)
    await going
    expect(qc.isMutating({ mutationKey: followKeys.change('place', town.id) })).toBe(0)
  })
})
