// Initialize OpenTelemetry browser tracing ONCE, before anything else renders.
import './instrumentation'
import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AuthProvider } from './contexts/AuthContext'
import { LocationProvider } from './contexts/LocationContext'
import ScrollToTop from './components/ScrollToTop'
import App from './App'
import { LoadingStatusProvider } from './components/loading/LoadingStatus'
import './index.css'
import { installExtensionConsoleNoiseFilter } from './utils/filterExtensionConsoleNoise'
import { installStaleDeployReload } from './utils/staleDeploy'
import { track } from './lib/analytics'
import { listenForInstallPrompt } from './lib/installPrompt'

installExtensionConsoleNoiseFilter()
// A tab open across a deploy asks for lazy chunks the deploy removed: reload once (#936).
installStaleDeployReload()

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // #3542: public data changes only when a rebuild is published, so a fetched answer stays fresh for an hour
      // and is kept for two (gcTime must outlast staleTime, or an unmounted query is dropped and fetched again).
      // Admin and live views set their own staleTime or poll while a job runs.
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
      retry: 1,
      staleTime: 60 * 60 * 1000,
      gcTime: 2 * 60 * 60 * 1000,
    },
  },
})

// #2323: the reader added the site to their phone (the installable web app); a conversion in GA.
window.addEventListener('appinstalled', () => track('add_to_home_screen'))
// #2367: keep the install prompt for the "Add to your phone" button.
listenForInstallPrompt()

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      {/* react-router 7: the v7_* future flags are the default behaviour and the prop is gone */}
      <BrowserRouter>
        <ScrollToTop />
        <AuthProvider>
          <LocationProvider>
            {/* #3687: one spoken loading status, and one visible line, for every loader on the page. */}
            <LoadingStatusProvider>
              <App />
            </LoadingStatusProvider>
          </LocationProvider>
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
)
