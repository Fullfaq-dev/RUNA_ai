'use client'

import Image from 'next/image'
import { useEffect, useState } from 'react'

export default function SplashScreen() {
  const [show, setShow] = useState(true)

  // Animation for the glow effect
  // We'll use inline styles for the dynamic glow animation to keep it self-contained.
  // The goal is an "aurora borealis" style effect: organic, shifting, non-uniform.

  return (
    <div
      className="fixed inset-0 z-[9999] flex items-center justify-center bg-black overflow-hidden"
      style={{
        opacity: show ? 1 : 0,
        transition: 'opacity 0.5s ease-out',
        pointerEvents: show ? 'auto' : 'none'
      }}
    >
      <div className="relative w-[35vw] h-[35vw] max-w-[300px] max-h-[300px] flex items-center justify-center">
        {/* Aurora Glow Effect - Positioned behind */}
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[180%] h-[180%] -z-10 pointer-events-none">
          {/* Layer 1: Deep pulsing base for contrast */}
          <div
            className="absolute inset-0"
            style={{
              background: 'radial-gradient(circle, #0044ff 0%, transparent 70%)',
              filter: 'blur(30px)',
              opacity: 0.7,
              animation: 'pulse-deep 3s infinite ease-in-out'
            }}
          />
  
          {/* Layer 2: Fast moving neon colors (Cyan/Green/Blue/Purple) - Primary Motion */}
          <div
            className="absolute inset-0"
            style={{
              background: 'linear-gradient(120deg, #00ffff, #39ff14, #0099ff, #9d00ff, #00ffff)',
              backgroundSize: '300% 300%',
              filter: 'blur(35px)',
              opacity: 0.9,
              animation: 'aurora-shift 5s infinite linear, aurora-colors 4s infinite ease-in-out'
            }}
          />
  
          {/* Layer 3: Counter-movement for shimmer and interference */}
          <div
            className="absolute inset-0"
            style={{
              background: 'linear-gradient(240deg, #39ff14, #0099ff, #9d00ff, #00ffff, #39ff14)',
              backgroundSize: '300% 300%',
              filter: 'blur(30px)',
              opacity: 0.7,
              mixBlendMode: 'screen',
              animation: 'aurora-shift-reverse 7s infinite linear, aurora-colors 5s infinite ease-in-out'
            }}
          />
        </div>
        
        {/* Image */}
        <div className="relative z-10 w-full h-full">
          <Image
            src="/logo_pre-min.png"
            alt="Loading..."
            fill
            className="object-contain"
            priority
          />
        </div>
      </div>

      <style jsx>{`
        @keyframes aurora-shift {
          0% {
            transform: rotate(0deg) scale(1);
            border-radius: 60% 40% 30% 70% / 60% 30% 70% 40%;
          }
          50% {
            transform: rotate(180deg) scale(1.2);
            border-radius: 30% 60% 70% 40% / 50% 60% 30% 60%;
          }
          100% {
            transform: rotate(360deg) scale(1);
            border-radius: 60% 40% 30% 70% / 60% 30% 70% 40%;
          }
        }
        @keyframes aurora-shift-reverse {
          0% {
            transform: rotate(360deg) scale(1.1);
            border-radius: 40% 60% 70% 30% / 40% 70% 30% 60%;
          }
          50% {
            transform: rotate(180deg) scale(1);
            border-radius: 70% 30% 30% 70% / 60% 40% 60% 40%;
          }
          100% {
            transform: rotate(0deg) scale(1.1);
            border-radius: 40% 60% 70% 30% / 40% 70% 30% 60%;
          }
        }
        @keyframes aurora-colors {
          0% {
            background-position: 0% 50%;
          }
          50% {
            background-position: 100% 50%;
          }
          100% {
            background-position: 0% 50%;
          }
        }
        @keyframes pulse-deep {
          0% {
            transform: scale(0.9);
            opacity: 0.5;
          }
          50% {
            transform: scale(1.1);
            opacity: 0.8;
          }
          100% {
            transform: scale(0.9);
            opacity: 0.5;
          }
        }
      `}</style>
    </div>
  )
}