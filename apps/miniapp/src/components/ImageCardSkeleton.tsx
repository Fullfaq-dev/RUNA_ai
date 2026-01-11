import React from 'react'

export default function ImageCardSkeleton() {
  return (
    <div role="status" className="card w-full p-4 border border-white/10 rounded-xl shadow-xs animate-pulse md:p-6">
        <div className="flex items-center justify-center aspect-square w-full bg-white/10 rounded-xl animate-pulse mb-4 sm:mb-6">
            <svg className="w-11 h-11 text-white/20" aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="24" height="24" fill="none" viewBox="0 0 24 24">
                <rect width="18" height="18" x="3" y="3" rx="2" ry="2" stroke="currentColor" strokeWidth="2" />
                <circle cx="9" cy="9" r="2" stroke="currentColor" strokeWidth="2" />
                <path stroke="currentColor" strokeWidth="2" d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21" />
            </svg>
            <span className="sr-only">Loading...</span>
        </div>
        <div className="h-2.5 bg-white/10 rounded-full w-48 mb-4"></div>
        <div className="h-2 bg-white/10 rounded-full mb-2.5"></div>
        <div className="h-2 bg-white/10 rounded-full mb-2.5"></div>
        <div className="h-2 bg-white/10 rounded-full"></div>
        <span className="sr-only">Loading...</span>
    </div>
  )
}
