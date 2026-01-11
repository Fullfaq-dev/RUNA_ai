"use client"

import { authHeaders } from '@/lib/auth'
import { useEffect, useState } from 'react'
import Image from 'next/image'

type Post = {
  id: string
  user: {
    id: string
    username: string
    avatarUrl: string | null
  }
  contentType: 'text' | 'image' | 'video'
  caption: string | null
  mediaUrl: string | null
  likesCount: number
  commentsCount: number
  isLiked: boolean
  createdAt: string
}

export default function FeedPage() {
  const [posts, setPosts] = useState<Post[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadFeed = async () => {
    try {
      setLoading(true)
      const r = await fetch('/api/feed/', { headers: { ...authHeaders() } })
      if (!r.ok) throw new Error('Failed to load feed')
      const data = await r.json()
      setPosts(data)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  const handleLike = async (postId: string) => {
    try {
      const r = await fetch(`/api/posts/${postId}/like`, {
        method: 'POST',
        headers: { ...authHeaders() }
      })
      if (r.ok) {
        setPosts(posts.map(p => 
          p.id === postId 
            ? { ...p, isLiked: !p.isLiked, likesCount: p.isLiked ? p.likesCount - 1 : p.likesCount + 1 }
            : p
        ))
      }
    } catch (e) {
      console.error('Like error:', e)
    }
  }

  useEffect(() => {
    loadFeed()
  }, [])

  return (
    <main className="min-h-screen pb-24 pt-4">
      {/* Feed Content */}
      <div className="max-w-screen-sm mx-auto px-4">
        {loading && (
          <div className="flex justify-center items-center py-12">
            <div className="animate-spin rounded-full h-8 w-8 border-2 border-cyan-400 border-t-transparent"></div>
          </div>
        )}

        {error && (
          <div className="p-4 m-4 rounded-lg bg-red-500/10 border border-red-500/20 text-red-400">
            {error}
          </div>
        )}

        {!loading && posts.length === 0 && (
          <div className="text-center py-12 px-4">
            <div className="text-6xl mb-4">🎨</div>
            <h3 className="text-xl font-semibold text-cyan-400 mb-2">Пока нет постов</h3>
            <p className="text-gray-400">Создайте свой первый пост или подпишитесь на других пользователей</p>
          </div>
        )}

        {/* Posts Grid */}
        <div className="grid gap-4 p-4">
          {posts.map((post) => (
            <article
              key={post.id}
              className="card overflow-hidden hover:scale-[1.01] transition-all duration-200"
            >
              {/* User Header */}
              <div className="flex items-center gap-3 p-4">
                {post.user.avatarUrl ? (
                  <Image
                    src={post.user.avatarUrl}
                    alt={post.user.username}
                    width={40}
                    height={40}
                    className="rounded-full object-cover ring-2 ring-cyan-500/30 shadow-[0_0_12px_rgba(6,182,212,0.3)]"
                  />
                ) : (
                  <div className="w-10 h-10 rounded-full bg-cyan-500 flex items-center justify-center text-black font-bold shadow-[0_0_15px_rgba(6,182,212,0.5)]">
                    {post.user.username[0]?.toUpperCase() || 'U'}
                  </div>
                )}
                <div className="flex-1">
                  <div className="font-semibold text-cyan-300">@{post.user.username}</div>
                  <div className="text-xs text-gray-500">
                    {new Date(post.createdAt).toLocaleDateString('ru-RU')}
                  </div>
                </div>
                <button className="px-3 py-1 rounded-full text-xs font-semibold bg-cyan-500/20 text-cyan-400 hover:bg-cyan-500/30 transition-all backdrop-blur-sm shadow-[0_0_10px_rgba(6,182,212,0.3)]">
                  Подписаться
                </button>
              </div>

              {/* Media Content */}
              {post.contentType === 'image' && post.mediaUrl && (
                <div className="relative w-full aspect-square bg-black/30 backdrop-blur-sm">
                  <Image 
                    src={post.mediaUrl} 
                    alt={post.caption || 'Post image'}
                    fill
                    className="object-contain"
                  />
                </div>
              )}

              {post.contentType === 'video' && post.mediaUrl && (
                <div className="relative w-full aspect-video bg-black/30 backdrop-blur-sm">
                  <video 
                    src={post.mediaUrl} 
                    controls 
                    className="w-full h-full"
                    preload="metadata"
                  />
                </div>
              )}

              {/* Caption */}
              {post.caption && (
                <div className="px-4 py-3 text-sm text-gray-300">
                  {post.caption}
                </div>
              )}

              {/* Actions */}
              <div className="flex items-center gap-6 px-4 pb-4 pt-2 border-t border-white/5">
                <button 
                  onClick={() => handleLike(post.id)}
                  className={`flex items-center gap-2 transition-all ${
                    post.isLiked 
                      ? 'text-cyan-400' 
                      : 'text-gray-400 hover:text-cyan-300'
                  }`}
                >
                  <svg 
                    width="20" 
                    height="20" 
                    viewBox="0 0 24 24" 
                    fill={post.isLiked ? 'currentColor' : 'none'}
                    stroke="currentColor"
                    strokeWidth="2"
                    className={post.isLiked ? 'drop-shadow-[0_0_8px_rgba(6,182,212,0.8)]' : ''}
                  >
                    <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z" />
                  </svg>
                  <span className="text-sm font-medium">{post.likesCount}</span>
                </button>

                <button className="flex items-center gap-2 text-gray-400 hover:text-cyan-300 transition-colors">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
                  </svg>
                  <span className="text-sm font-medium">{post.commentsCount}</span>
                </button>

                <button className="ml-auto text-gray-400 hover:text-cyan-300 transition-colors">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8" />
                    <polyline points="16 6 12 2 8 6" />
                    <line x1="12" y1="2" x2="12" y2="15" />
                  </svg>
                </button>
              </div>
            </article>
          ))}
        </div>
      </div>
    </main>
  )
}