'use client'

import { usePathname, useRouter } from 'next/navigation'
import { MessageSquare, Cpu, Cog } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'
import { useDrag } from '@use-gesture/react'
import { useRef, useEffect, useState } from 'react'
import CategoryNav from '@/components/CategoryNav'

const tabs = [
  {
    id: 'models',
    label: 'Модели',
    path: '/text/models',
    icon: Cpu
  },
  {
    id: 'settings',
    label: 'Настройки',
    path: '/text/models/settings',
    icon: Cog
  },
  {
    id: 'dialogs',
    label: 'Диалоги',
    path: '/text',
    icon: MessageSquare
  }
]

export default function TextTabsLayout({
  children,
}: {
  children: React.ReactNode
}) {
  const router = useRouter()
  const pathname = usePathname()
  const containerRef = useRef<HTMLDivElement>(null)
  
  // Determine active tab index
  let activeIndex = 2 // Default to dialogs
  if (pathname.includes('/text/models/settings')) {
    activeIndex = 1
  } else if (pathname.includes('/text/models')) {
    activeIndex = 0
  }
  
  // Direction for animation
  // Calculate direction synchronously to avoid render lag
  const prevIndex = useRef(activeIndex)
  const direction = activeIndex > prevIndex.current ? 1 : -1

  useEffect(() => {
    prevIndex.current = activeIndex
  }, [activeIndex])

  const bind = useDrag(({ active, movement: [mx], direction: [xDir], cancel }) => {
    if (active && Math.abs(mx) > 50) {
      if (xDir > 0 && activeIndex > 0) {
        // Swipe Right -> Go to previous tab
        router.push(tabs[activeIndex - 1].path)
        cancel()
      } else if (xDir < 0 && activeIndex < tabs.length - 1) {
        // Swipe Left -> Go to next tab
        router.push(tabs[activeIndex + 1].path)
        cancel()
      }
    }
  }, {
    axis: 'x',
    filterTaps: true,
  })

  return (
    <div className="min-h-screen bg-black text-[var(--text-primary)] flex flex-col">
      {/* Navigation Toggle */}
      <div className="px-4 pt-[calc(16px+1vh)] pb-3 flex justify-center z-10 relative">
        <div className="card p-1 inline-flex gap-1 relative">
          {/* Animated Background */}
          <motion.div
            className="absolute top-1 bottom-1 rounded-lg bg-[var(--accent-cyan)]/20 shadow-[0_0_12px_rgba(6,182,212,0.3)]"
            initial={false}
            animate={{
              x: `${activeIndex * 100}%`,
              width: '33.33%' // 3 tabs
            }}
            transition={{ type: "spring", stiffness: 300, damping: 30 }}
            style={{ left: 4, width: 'calc(33.33% - 4px)' }}
          />

          {tabs.map((tab) => {
            const isActive = pathname === tab.path || (tab.path === '/text' && pathname === '/text')
            const Icon = tab.icon
            
            return (
              <button
                key={tab.id}
                onClick={() => router.push(tab.path)}
                className={`relative px-2 py-2 rounded-lg text-sm font-medium transition-colors z-10 w-28 flex items-center justify-center gap-2 ${
                  isActive ? 'text-white' : 'text-[var(--text-secondary)] hover:text-white'
                }`}
              >
                <Icon className="w-4 h-4" />
                {tab.label}
              </button>
            )
          })}
        </div>
      </div>

      {/* Content Area with Swipe & Animation */}
      <div
        {...bind()}
        ref={containerRef}
        className="flex-1 relative overflow-hidden touch-pan-y pb-32"
      >
        <AnimatePresence mode="wait" initial={false} custom={direction}>
          <motion.div
            key={pathname}
            custom={direction}
            variants={{
              enter: (direction: number) => ({
                x: direction > 0 ? 20 : -20,
                opacity: 0
              }),
              center: {
                x: 0,
                opacity: 1
              },
              exit: (direction: number) => ({
                x: direction < 0 ? 20 : -20,
                opacity: 0
              })
            }}
            initial="enter"
            animate="center"
            exit="exit"
            transition={{
              x: { type: "spring", stiffness: 300, damping: 30 },
              opacity: { duration: 0.2 }
            }}
            className="h-full w-full"
          >
            {children}
          </motion.div>
        </AnimatePresence>
      </div>

      <CategoryNav />
    </div>
  )
}