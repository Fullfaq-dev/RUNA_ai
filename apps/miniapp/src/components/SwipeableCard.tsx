'use client'

import { useState, useRef, useEffect, ReactNode } from 'react'

interface SwipeAction {
  label: string
  icon: string | ReactNode
  color: string
  onClick: () => void
}

interface SwipeableCardProps {
  children: ReactNode
  actions: SwipeAction[]
  onSwipe?: (direction: 'left' | 'right') => void
}

export default function SwipeableCard({ children, actions, onSwipe }: SwipeableCardProps) {
  const [offset, setOffset] = useState(0)
  const [isDragging, setIsDragging] = useState(false)
  const [startX, setStartX] = useState(0)
  const containerRef = useRef<HTMLDivElement>(null)
  const actionsWidth = actions.length * 80 // 80px per action

  useEffect(() => {
    // Reset offset when actions change
    setOffset(0)
  }, [actions])

  const handleTouchStart = (e: React.TouchEvent) => {
    setIsDragging(true)
    setStartX(e.touches[0].clientX - offset)
  }

  const handleTouchMove = (e: React.TouchEvent) => {
    if (!isDragging) return
    
    const currentX = e.touches[0].clientX
    const diff = currentX - startX
    
    // Allow swipe only to the left (negative values)
    if (diff <= 0 && diff >= -actionsWidth) {
      setOffset(diff)
    }
  }

  const handleTouchEnd = () => {
    setIsDragging(false)
    
    // Snap to open or closed position
    if (offset < -actionsWidth / 2) {
      setOffset(-actionsWidth)
      onSwipe?.('left')
    } else {
      setOffset(0)
      onSwipe?.('right')
    }
  }

  const handleMouseDown = (e: React.MouseEvent) => {
    setIsDragging(true)
    setStartX(e.clientX - offset)
    e.preventDefault()
  }

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDragging) return
    
    const currentX = e.clientX
    const diff = currentX - startX
    
    if (diff <= 0 && diff >= -actionsWidth) {
      setOffset(diff)
    }
  }

  const handleMouseUp = () => {
    setIsDragging(false)
    
    if (offset < -actionsWidth / 2) {
      setOffset(-actionsWidth)
      onSwipe?.('left')
    } else {
      setOffset(0)
      onSwipe?.('right')
    }
  }

  const handleActionClick = (action: SwipeAction) => {
    action.onClick()
    // Close swipe after action
    setOffset(0)
  }

  return (
    <div 
      ref={containerRef}
      className="relative overflow-hidden"
      onMouseLeave={() => {
        if (isDragging) {
          handleMouseUp()
        }
      }}
    >
      {/* Actions behind */}
      <div className="absolute inset-y-0 right-0 flex">
        {actions.map((action, index) => (
          <button
            key={index}
            onClick={() => handleActionClick(action)}
            className={`w-20 flex flex-col items-center justify-center gap-1 ${action.color} text-white transition-all`}
            style={{
              opacity: Math.min(1, Math.abs(offset) / actionsWidth),
            }}
          >
            <span className="text-xl flex items-center justify-center">
              {typeof action.icon === 'string' ? action.icon : action.icon}
            </span>
            <span className="text-xs font-medium">{action.label}</span>
          </button>
        ))}
      </div>

      {/* Swipeable content */}
      <div
        className="relative bg-black"
        style={{
          transform: `translateX(${offset}px)`,
          transition: isDragging ? 'none' : 'transform 0.3s cubic-bezier(0.4, 0, 0.2, 1)',
          cursor: isDragging ? 'grabbing' : 'grab',
        }}
        onTouchStart={handleTouchStart}
        onTouchMove={handleTouchMove}
        onTouchEnd={handleTouchEnd}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
      >
        {children}
      </div>
    </div>
  )
}