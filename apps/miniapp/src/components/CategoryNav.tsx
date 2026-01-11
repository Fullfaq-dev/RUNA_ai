'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { Video, Image, MessageSquare } from 'lucide-react'
import { hapticFeedbackSelectionChanged } from '@telegram-apps/sdk'

const categories = [
  { name: 'Видео', path: '/video', icon: Video },
  { name: 'Картинки', path: '/image', icon: Image },
  { name: 'Текст', path: '/text', icon: MessageSquare },
]

export default function CategoryNav() {
  const pathname = usePathname()

  return (
    <div className="fixed bottom-[80px] left-0 right-0 z-40 px-4 pb-2">
      <div className="flex gap-2 overflow-x-auto no-scrollbar py-2 justify-center">
        {categories.map((cat) => {
          const isActive = pathname.startsWith(cat.path)
          return (
            <Link
              key={cat.path}
              href={cat.path}
              onClick={() => {
                if (!isActive && hapticFeedbackSelectionChanged.isAvailable()) {
                  hapticFeedbackSelectionChanged()
                }
              }}
              className={`flex items-center gap-2 px-4 py-2.5 rounded-xl backdrop-blur-md border transition-all whitespace-nowrap ${
                isActive
                  ? 'bg-[var(--accent-pink)]/20 border-[var(--accent-pink)]/50 text-[var(--accent-pink)]'
                  : 'bg-black/40 border-white/10 text-gray-400 hover:bg-white/10'
              }`}
            >
              <cat.icon size={16} />
              <span className="text-sm font-medium">{cat.name}</span>
            </Link>
          )
        })}
      </div>
    </div>
  )
}