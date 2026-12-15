import { useCallback, useMemo } from 'react'
import { createSearchParams, useLocation, useNavigate, type SetURLSearchParams } from 'react-router-dom'
import { parseStoryPath, queryFormLocation, storyHref } from '../utils/storyPath'

/**
 * `useSearchParams` for a story page in either URL form (#2216). The params read include `state` from the path
 * (`/stories/guns/alabama` reads as `?state=AL`), so the scope readers stay as they were; a write goes to the path form,
 * with `state` in the path and every other parameter in the query string. Like `setSearchParams`, a write
 * drops the hash. Off a story page it behaves like `useSearchParams` on the current path.
 */
export function useStorySearchParams(): [URLSearchParams, SetURLSearchParams] {
  const location = useLocation()
  const navigate = useNavigate()
  const sp = useMemo(() => queryFormLocation(location.pathname, location.search).search, [location.pathname, location.search])
  const setSp = useCallback<SetURLSearchParams>(
    (next, opts) => {
      const q = createSearchParams(typeof next === 'function' ? next(new URLSearchParams(sp)) : next)
      const story = parseStoryPath(location.pathname)
      if (story) {
        navigate(storyHref(story.storyId, null, q), opts)
        return
      }
      const qs = q.toString()
      navigate(`${location.pathname}${qs ? `?${qs}` : ''}`, opts)
    },
    [sp, location.pathname, navigate],
  )
  return [sp, setSp]
}
