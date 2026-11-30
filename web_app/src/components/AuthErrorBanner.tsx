import { XMarkIcon, XCircleIcon } from '@heroicons/react/24/outline'
import { useAuth } from '../contexts/AuthContext'

/** The "Sign-in failed" banner for an OAuth `?error=` the callback sent back (#1577). Rendered by Layout and by the home page, which sits outside Layout. */
export default function AuthErrorBanner() {
  const { authError, clearAuthError } = useAuth()
  if (!authError) return null
  return (
    <div role="alert" className="bg-red-50 border-l-4 border-red-500 p-4 m-4">
      <div className="flex items-start">
        <div className="flex-shrink-0">
          <XCircleIcon className="h-5 w-5 text-red-500" aria-hidden="true" />
        </div>
        <div className="ml-3 flex-1">
          <p className="text-sm font-medium text-red-800">Sign-in failed</p>
          <p className="mt-1 text-sm text-red-700">{authError}</p>
        </div>
        <div className="ml-auto pl-3">
          <button
            type="button"
            onClick={clearAuthError}
            className="inline-flex rounded-md bg-red-50 p-1.5 text-red-500 hover:bg-red-100 focus:outline-none focus:ring-2 focus:ring-red-600 focus:ring-offset-2 focus:ring-offset-red-50"
          >
            <span className="sr-only">Dismiss</span>
            <XMarkIcon className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
      </div>
    </div>
  )
}
