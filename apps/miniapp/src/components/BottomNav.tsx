"use client"

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'

export default function BottomNav() {
  const pathname = usePathname()
  const [showGenerateMenu, setShowGenerateMenu] = useState(false)
  
  const isActive = (path: string) => pathname.startsWith(path)

  return (
    <>
      {/* Меню генерации */}
      <AnimatePresence>
        {showGenerateMenu && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm"
            onClick={() => setShowGenerateMenu(false)}
          >
            <motion.div
              initial={{ opacity: 0, y: 20, scale: 0.95 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 20, scale: 0.95 }}
              transition={{ type: "spring", stiffness: 300, damping: 25 }}
              className="absolute bottom-20 left-1/2 -translate-x-1/2 w-64 bg-black/60 backdrop-blur-2xl border border-white/[0.08] rounded-2xl shadow-[0_0_60px_rgba(6,182,212,0.5),0_0_100px_rgba(6,182,212,0.3)] p-2"
            >
              <Link href="/image/generate" onClick={() => setShowGenerateMenu(false)} className="flex items-center gap-3 p-3 rounded-xl hover:bg-white/10 transition-colors">
                <div className="w-10 h-10 rounded-xl bg-cyan-500 flex items-center justify-center shadow-[0_0_15px_rgba(6,182,212,0.5)]">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                    <rect x="3" y="3" width="18" height="18" rx="2" stroke="white" strokeWidth="2.5"/>
                    <circle cx="8.5" cy="8.5" r="1.5" fill="white"/>
                    <path d="M21 15L16 10L5 21" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/>
                  </svg>
                </div>
                <span className="text-white font-semibold">Картинка</span>
              </Link>
              <Link href="/video/generate" onClick={() => setShowGenerateMenu(false)} className="flex items-center gap-3 p-3 rounded-xl hover:bg-white/10 transition-colors">
                <div className="w-10 h-10 rounded-xl bg-cyan-500 flex items-center justify-center shadow-[0_0_15px_rgba(6,182,212,0.5)]">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                    <path d="M23 7L16 12L23 17V7Z" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/>
                    <rect x="1" y="5" width="15" height="14" rx="2" stroke="white" strokeWidth="2.5"/>
                  </svg>
                </div>
                <span className="text-white font-semibold">Видео</span>
              </Link>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Bottom Navigation */}
      <motion.nav
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: "easeOut" }}
        className="fixed left-0 right-0 safe-area-bar z-50 px-4 pb-4 bottom-[-2vh]"
      >
        <div className="relative bg-black/70 backdrop-blur-[40px] rounded-3xl border border-white/[0.08] shadow-[0_0_50px_rgba(6,182,212,0.4),0_0_80px_rgba(6,182,212,0.2),0_4px_24px_rgba(0,0,0,0.3)] flex justify-around items-center h-14 max-w-screen-sm mx-auto px-4 overflow-hidden">
          {/* Лента */}
          <Link
            href="/feed"
            prefetch={false}
            className={`relative z-10 flex items-center justify-center w-10 h-10 rounded-lg transition-all duration-300 ${
              isActive('/feed')
                ? 'bg-cyan-500/20 text-cyan-400 shadow-[0_0_12px_rgba(6,182,212,0.5)]'
                : 'text-gray-400 hover:text-cyan-300 hover:bg-white/10'
            }`}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M4 6C4 4.89543 4.89543 4 6 4H9C10.1046 4 11 4.89543 11 6V9C11 10.1046 10.1046 11 9 11H6C4.89543 11 4 10.1046 4 9V6Z" fill="currentColor"/>
              <path d="M13 6C13 4.89543 13.8954 4 15 4H18C19.1046 4 20 4.89543 20 6V9C20 10.1046 19.1046 11 18 11H15C13.8954 11 13 10.1046 13 9V6Z" fill="currentColor"/>
              <path d="M4 15C4 13.8954 4.89543 13 6 13H9C10.1046 13 11 13.8954 11 15V18C11 19.1046 10.1046 20 9 20H6C4.89543 20 4 19.1046 4 18V15Z" fill="currentColor"/>
              <path d="M13 15C13 13.8954 13.8954 13 15 13H18C19.1046 13 20 13.8954 20 15V18C20 19.1046 19.1046 20 18 20H15C13.8954 20 13 19.1046 13 18V15Z" fill="currentColor"/>
            </svg>
          </Link>

          {/* Диалоги */}
          <Link
            href="/text"
            prefetch={false}
            className={`relative z-10 flex items-center justify-center w-10 h-10 rounded-lg transition-all duration-300 ${
              isActive('/text')
                ? 'bg-cyan-500/20 text-cyan-400 shadow-[0_0_12px_rgba(6,182,212,0.5)]'
                : 'text-gray-400 hover:text-cyan-300 hover:bg-white/10'
            }`}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M21 15C21 15.5304 20.7893 16.0391 20.4142 16.4142C20.0391 16.7893 19.5304 17 19 17H7L3 21V5C3 4.46957 3.21071 3.96086 3.58579 3.58579C3.96086 3.21071 4.46957 3 5 3H19C19.5304 3 20.0391 3.21071 20.4142 3.58579C20.7893 3.96086 21 4.46957 21 5V15Z" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/>
            </svg>
          </Link>

          {/* Генерация + */}
          <button
            onClick={() => setShowGenerateMenu(!showGenerateMenu)}
            className="relative z-10 flex items-center justify-center w-10 h-10 rounded-lg bg-cyan-500 text-black shadow-[0_0_20px_rgba(6,182,212,0.6)] hover:shadow-[0_0_30px_rgba(6,182,212,0.8)] transition-all hover:scale-105 active:scale-95"
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M12 5V19M5 12H19" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
            </svg>
          </button>

          {/* Профиль */}
          <Link
            href="/profile"
            prefetch={false}
            className={`relative z-10 flex items-center justify-center w-10 h-10 rounded-lg transition-all duration-300 ${
              isActive('/profile')
                ? 'bg-cyan-500/20 text-cyan-400 shadow-[0_0_12px_rgba(6,182,212,0.5)]'
                : 'text-gray-400 hover:text-cyan-300 hover:bg-white/10'
            }`}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
              <circle cx="12" cy="8" r="4" fill="currentColor"/>
              <path d="M6 21C6 17.6863 8.68629 15 12 15C15.3137 15 18 17.6863 18 21" stroke="currentColor" strokeWidth="3" strokeLinecap="round"/>
            </svg>
          </Link>

          {/* Настройки */}
          <Link
            href="/settings"
            prefetch={false}
            className={`relative z-10 flex items-center justify-center w-10 h-10 rounded-lg transition-all duration-300 ${
              isActive('/settings')
                ? 'bg-cyan-500/20 text-cyan-400 shadow-[0_0_12px_rgba(6,182,212,0.5)]'
                : 'text-gray-400 hover:text-cyan-300 hover:bg-white/10'
            }`}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
              <circle cx="12" cy="12" r="3" stroke="currentColor" strokeWidth="2"/>
              <path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 010 2.83 2 2 0 01-2.83 0l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-2 2 2 2 0 01-2-2v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83 0 2 2 0 010-2.83l.06-.06a1.65 1.65 0 00.33-1.82 1.65 1.65 0 00-1.51-1H3a2 2 0 01-2-2 2 2 0 012-2h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 010-2.83 2 2 0 012.83 0l.06.06a1.65 1.65 0 001.82.33H9a1.65 1.65 0 001-1.51V3a2 2 0 012-2 2 2 0 012 2v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 0 2 2 0 010 2.83l-.06.06a1.65 1.65 0 00-.33 1.82V9a1.65 1.65 0 001.51 1H21a2 2 0 012 2 2 2 0 01-2 2h-.09a1.65 1.65 0 00-1.51 1z" stroke="currentColor" strokeWidth="2"/>
            </svg>
          </Link>
        </div>
      </motion.nav>
    </>
  )
}