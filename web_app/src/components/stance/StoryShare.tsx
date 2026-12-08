import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { buildStoryShareUrl } from '../../lib/storyShareUrl'
import { track } from '../../lib/analytics'

/** Copy `text`: the async clipboard where there is one, otherwise a selected, off-screen text input. */
async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    /* fall through to the selected input */
  }
  try {
    const input = document.createElement('input')
    input.value = text
    input.setAttribute('readonly', '')
    input.style.position = 'fixed'
    input.style.opacity = '0'
    document.body.appendChild(input)
    input.select()
    const ok = document.execCommand('copy')
    document.body.removeChild(input)
    return ok
  } catch {
    return false
  }
}

/**
 * The story bar's one Share control (#1697). It opens the device's share sheet where there is one and otherwise copies the
 * address, saying "Link copied". The address is the story's place and screen only; nothing about the reader is sent anywhere.
 */
export default function StoryShare({ title, text }: { title: string; text?: string }) {
  const { pathname, search } = useLocation()
  const [note, setNote] = useState('')
  const timer = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(timer.current), [])

  const say = (m: string) => {
    setNote(m)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setNote(''), 2500)
  }

  const onShare = async () => {
    const url = buildStoryShareUrl(window.location.origin, pathname, search)
    if (typeof navigator.share === 'function') {
      try {
        await navigator.share(text ? { title, text, url } : { title, url })
        track('share', { method: 'native', content_type: 'story' })
        return
      } catch (e) {
        if ((e as { name?: string })?.name === 'AbortError') return
        // Any other failure: fall back to copying.
      }
    }
    const copied = await copyText(url)
    if (copied) track('share', { method: 'copy', content_type: 'story' })
    say(copied ? 'Link copied' : 'Could not copy the link')
  }

  return (
    <>
      <button type="button" className="story-share" aria-label="Share this story" title="Share this story" data-testid="story-share" onClick={onShare}>
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M4 12v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7" />
          <path d="M12 16V4" />
          <path d="m7 9 5-5 5 5" />
        </svg>
        <span className="story-share-label" aria-hidden="true">Share</span>
      </button>
      <span className="story-share-note" role="status" aria-live="polite" data-testid="story-share-note">
        {note}
      </span>
    </>
  )
}
