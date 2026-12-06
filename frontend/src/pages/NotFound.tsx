import { Link } from 'react-router-dom'
import { Compass } from 'lucide-react'

export default function NotFound() {
  return (
    <div className="grid min-h-screen place-items-center bg-navy-50 px-6">
      <div className="max-w-md text-center">
        <Compass className="mx-auto h-10 w-10 text-navy-300" aria-hidden />
        <h1 className="mt-4 text-3xl font-bold tracking-tight text-navy-900">Page not found</h1>
        <p className="mt-2 text-sm leading-relaxed text-navy-500">
          That link does not exist — it may have been renamed, or the address was typed wrong. Your
          books are safe.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          <Link to="/" className="btn-primary">
            Go to dashboard
          </Link>
          <Link to="/contact" className="btn-ghost">
            Tell us what broke
          </Link>
        </div>
        <p className="mt-8 text-xs text-navy-500">Error 404</p>
      </div>
    </div>
  )
}
