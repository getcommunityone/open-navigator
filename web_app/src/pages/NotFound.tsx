import { PLAIN_NAMES } from '../utils/plainNames'
import { Link } from 'react-router-dom';
import { HomeIcon, MagnifyingGlassIcon, DocumentTextIcon, MapIcon } from '@heroicons/react/24/outline';
import SiteHeader from '../components/SiteHeader';
import FindMyTown from '../components/home/FindMyTown';
import { useDocumentTitle } from '../utils/useDocumentTitle';

export default function NotFound() {
  useDocumentTitle('Page Not Found');
  return (
    <>
    <SiteHeader />
    <main id="main-content" tabIndex={-1} className="min-h-screen page-bg bg-gradient-to-b from-teal-50/40 to-[#fafaf9] px-4 py-6 sm:py-10 focus:outline-none">
      <div className="mx-auto max-w-2xl w-full">
        {/* Heading & Message */}
        <div className="mb-5 text-center sm:mb-6">
          <span className="inline-block rounded-full bg-teal-50 px-3 py-1 text-sm font-bold tracking-wider text-[#0f766e] ring-1 ring-inset ring-teal-700/20">
            404
          </span>
          <h1 className="mt-2 text-2xl font-bold tracking-tight text-gray-900 sm:text-3xl">
            Page Not Found
          </h1>
          <p className="mt-2 text-base text-gray-600">
            Sorry, we couldn’t find that page. It may have been moved, deleted, or never existed.
          </p>
        </div>

        {/* Town Lookup */}
        <div className="mb-5 rounded-xl border border-gray-200 bg-white p-4 shadow-sm sm:mb-6 sm:p-6">
          <FindMyTown />
        </div>

        {/* Quick Links */}
        <div className="rounded-xl border border-gray-200 bg-white p-4 shadow-sm sm:p-6">
          <h2 className="mb-3 text-base font-semibold text-gray-900 sm:mb-4">
            Try one of these popular pages:
          </h2>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 sm:gap-3">
            <Link
              to="/"
              className="flex items-center rounded-lg border border-gray-200 p-3 transition-colors hover:border-[#0f766e] hover:bg-teal-50/60 group"
            >
              <HomeIcon className="mr-3 h-5 w-5 shrink-0 text-teal-700/80 group-hover:text-[#0f766e]" aria-hidden="true" />
              <div className="text-left">
                <div className="text-sm font-semibold text-gray-900 group-hover:text-teal-800">Find your town</div>
                <div className="text-xs text-gray-600">Enter your ZIP code on the home page</div>
              </div>
            </Link>

            <Link
              to="/search"
              className="flex items-center rounded-lg border border-gray-200 p-3 transition-colors hover:border-[#0f766e] hover:bg-teal-50/60 group"
            >
              <MagnifyingGlassIcon className="mr-3 h-5 w-5 shrink-0 text-teal-700/80 group-hover:text-[#0f766e]" aria-hidden="true" />
              <div className="text-left">
                <div className="text-sm font-semibold text-gray-900 group-hover:text-teal-800">Search</div>
                <div className="text-xs text-gray-600">Find what you need</div>
              </div>
            </Link>

            <Link
              to="/explore"
              className="flex items-center rounded-lg border border-gray-200 p-3 transition-colors hover:border-[#0f766e] hover:bg-teal-50/60 group"
            >
              <MapIcon className="mr-3 h-5 w-5 shrink-0 text-teal-700/80 group-hover:text-[#0f766e]" aria-hidden="true" />
              <div className="text-left">
                <div className="text-sm font-semibold text-gray-900 group-hover:text-teal-800">Take action</div>
                <div className="text-xs text-gray-600">Learn, decide, and act</div>
              </div>
            </Link>

            <Link
              to="/data-explorer"
              className="flex items-center rounded-lg border border-gray-200 p-3 transition-colors hover:border-[#0f766e] hover:bg-teal-50/60 group"
            >
              <DocumentTextIcon className="mr-3 h-5 w-5 shrink-0 text-teal-700/80 group-hover:text-[#0f766e]" aria-hidden="true" />
              <div className="text-left">
                <div className="text-sm font-semibold text-gray-900 group-hover:text-teal-800">{PLAIN_NAMES.explore}</div>
                <div className="text-xs text-gray-600">Explore the numbers</div>
              </div>
            </Link>
          </div>
        </div>

        {/* Additional Help */}
        <div className="mt-4 text-center text-sm text-gray-600 sm:mt-5">
          <p>
            Need help? Check out our{' '}
            <a
              href="https://www.communityone.com/docs"
              className="font-semibold text-teal-700 underline underline-offset-2 hover:text-teal-900"
            >
              documentation
            </a>{' '}
            or{' '}
            <Link
              to="/chat"
              className="font-semibold text-teal-700 underline underline-offset-2 hover:text-teal-900"
            >
              contact support
            </Link>
            .
          </p>
        </div>
      </div>
    </main>
    </>
  );
}
