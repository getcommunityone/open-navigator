/**
 * The story pages are lazy route chunks (App.tsx). A drill from the home map starts the chunk fetch as soon as the pointer is
 * over the map (and again at the click), so the zoom and the download overlap and the switch never lands on the route's
 * "Loading Data story…" fallback (#2125). Each loader runs once; a failed one may be tried again.
 */
import type { ComponentType } from 'react'

const settled: { data: ComponentType | null; topic: ComponentType<{ slug: string }> | null } = { data: null, topic: null }

export const loadDataStory = () =>
  import('../pages/DataStory').then((m) => {
    settled.data = m.default
    return m
  })
export const loadTopicStory = () =>
  import('../pages/TopicStory').then((m) => {
    settled.topic = m.default as ComponentType<{ slug: string }>
    return m
  })

/**
 * The page component once its chunk is in, else null. A lazy() component still suspends for a beat on its first render even
 * with the module already fetched, which put the route's loading fallback on screen after a drill; the route renders this
 * directly when it exists and falls back to the lazy one only on a cold load.
 */
export function loadedStoryPage(): typeof settled {
  return settled
}

let started: Promise<unknown> | null = null

/** Starts fetching the story page chunks (idempotent). Resolves when both are in; never rejects. */
export function preloadStoryRoutes(): Promise<unknown> {
  if (!started) {
    started = Promise.all([loadDataStory(), loadTopicStory()]).catch(() => {
      started = null
    })
  }
  return started
}
