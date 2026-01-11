"use client"

import { authHeaders, getUserData } from '@/lib/auth'
import { useEffect, useState, useCallback, useMemo } from 'react'
import { useAnalytics } from '@/lib/analytics' // eslint-disable-line @typescript-eslint/no-unused-vars
import { Star, User, Edit, Zap } from 'lucide-react'

type Profile = {
  id: string
  avatarUrl?: string | null
  name?: string | null
  username?: string | null
  firstName?: string | null
  lastName?: string | null
  balance: number
  followersCount: number
  followingCount: number
  postsCount: number
  freeRequestsRemaining?: number
}

export default function ProfilePage() {
  const { events } = useAnalytics()
  const [me, setMe] = useState<Profile | null>(null)
  const [historyTab, setHistoryTab] = useState<'credit'|'debit'>('debit')
  const [history, setHistory] = useState<Array<{modality:string;cost_cents:number;created_at:string}>>([])
  const [showTopup, setShowTopup] = useState(false)
  const [topupAmount, setTopupAmount] = useState<number | ''>('')
  const [error, setError] = useState<string | null>(null)

  // DEBUG: Логирование перерендеров
  console.log('🔄 [DEBUG] ProfilePage render:', {
    meId: me?.id,
    historyTab,
    historyLength: history.length,
    showTopup,
    topupAmount,
    error
  })
  
  // Получаем tg_id из сохраненных данных пользователя
  const userData = useMemo(() => getUserData(), [])
  const tgId = userData?.tg_id

  // Используем тот же принцип что в auth.ts - относительные пути для proxy
  const buildUrl = useCallback((path: string) => {
    const p = path.startsWith('/') ? path : `/${path}`
    return p  // Всегда возвращаем относительный путь для работы через Next.js proxy
  }, [])

  console.log('DEBUG: будем использовать buildUrl вместо apiBase')

  const loadProfile = useCallback(async () => {
    console.log('🚀 [DEBUG] loadProfile called in ProfilePage')
    const url = buildUrl('/api/me/')
    console.log('DEBUG: fetching URL =', url)
    const r = await fetch(url, { headers: { ...authHeaders() } })
    console.log('📡 [DEBUG] API response in ProfilePage:', { ok: r.ok })
    if (!r.ok) throw new Error('Failed to load profile')
    const j = await r.json(); setMe(j)
    return j as Profile
  }, [buildUrl])

  const loadHistory = useCallback(async (userId: string, type: 'credit'|'debit') => {
    const r = await fetch(buildUrl(`/api/usage/history/${userId}?type=${type}`))
    if (r.ok) setHistory(await r.json())
  }, [buildUrl])

  useEffect(() => {
    const run = async () => {
      try {
        const p = await loadProfile()
        if (p) await loadHistory(p.id, historyTab)
      } catch (e) { setError((e as Error).message) }
    }
    run()
  }, [loadProfile, loadHistory, historyTab])

  const onChangeTab = useCallback(async (tab: 'credit'|'debit') => {
    setHistoryTab(tab)
    if (me) await loadHistory(me.id, tab)
  }, [me, loadHistory])

  const doTopup = useCallback(async () => {
    try {
      if (!me || topupAmount === '' || topupAmount <= 0) return
      const r = await fetch(buildUrl(`/api/usage/topup/${me.id}`), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ amount: topupAmount }) })
      if (!r.ok) throw new Error('Topup failed')
      setShowTopup(false); setTopupAmount('')

      // Отправляем событие аналитики при пополнении баланса
      events.balanceToppedUp(topupAmount)

      await loadProfile(); await loadHistory(me.id, historyTab)
    } catch (e) { setError((e as Error).message) }
  }, [me, topupAmount, buildUrl, events, loadProfile, loadHistory, historyTab])

	return (
		<main className="min-h-screen pb-24 pt-6">
			<div className="max-w-screen-sm mx-auto px-6 space-y-4">
				{!tgId && <p className="text-sm text-gray-400">Загрузка данных пользователя...</p>}
				{!me && !error && tgId && <p className="text-sm text-gray-400">Загрузка профиля...</p>}
				{error && <div className="p-4 rounded-lg bg-red-500/10 border border-red-500/20 text-red-400">{error}</div>}
				
				{me && (
					<>
						{/* Profile Card */}
						<div className="card p-6 space-y-4">
							<div className="flex items-start gap-4">
								{me.avatarUrl ? (
									<img
										src={me.avatarUrl}
										alt="avatar"
										className="w-20 h-20 rounded-full object-cover ring-4 ring-cyan-500/30 shadow-[0_0_25px_rgba(6,182,212,0.5)]"
									/>
								) : (
									<div className="w-20 h-20 rounded-full bg-cyan-500 flex items-center justify-center text-black text-2xl font-bold shadow-[0_0_25px_rgba(6,182,212,0.6)]">
										{me.name?.split(' ').map(w => w[0]).join('').toUpperCase() || me.username?.[0]?.toUpperCase() || 'U'}
									</div>
								)}
								<div className="flex-1">
									<h2 className="text-xl font-bold text-cyan-300">{me.name || 'User'}</h2>
									{me.username && <p className="text-sm text-gray-400">@{me.username}</p>}
									<div className="mt-2 flex items-center gap-2">
										<div className="px-3 py-1 rounded-full bg-cyan-500/20 backdrop-blur-sm text-cyan-400 text-xs font-semibold shadow-[0_0_12px_rgba(6,182,212,0.3)]">
											<div className="flex items-center gap-1">
												<Zap className="w-3 h-3" />
												{me.balance} токенов
											</div>
										</div>
									</div>
								</div>
							</div>

							{/* Stats */}
							<div className="grid grid-cols-3 gap-4 pt-4 border-t border-white/10">
								<div className="text-center">
									<div className="text-2xl font-bold text-cyan-400">{me.postsCount}</div>
									<div className="text-xs text-gray-400 mt-1">Постов</div>
								</div>
								<div className="text-center">
									<div className="text-2xl font-bold text-cyan-400">{me.followersCount}</div>
									<div className="text-xs text-gray-400 mt-1">Подписчиков</div>
								</div>
								<div className="text-center">
									<div className="text-2xl font-bold text-cyan-400">{me.followingCount}</div>
									<div className="text-xs text-gray-400 mt-1">Подписок</div>
								</div>
							</div>

							{/* Actions */}
							<div className="flex gap-3 pt-2">
								<button
									onClick={()=>setShowTopup(true)}
									className="flex-1 px-4 py-2.5 rounded-xl btn--primary text-sm font-semibold"
								>
									Пополнить баланс
								</button>
								<button className="px-4 py-2.5 rounded-xl btn--secondary text-sm font-semibold">
									Подписка
								</button>
							</div>
						</div>
					</>
				)}

				{/* Pricing Plan */}
				{me && (
					<div className="card p-3">
						<div className="flex items-center justify-between mb-2">
							<div className="flex items-center gap-2">
								<Star className="w-5 h-5 text-[var(--accent-cyan)]" />
								<span className="text-sm font-semibold">Тарифный план</span>
							</div>
							<div className="flex items-center gap-1 px-2 py-0.5 rounded-full bg-[var(--glass-bg)] backdrop-blur-[8px] border border-[var(--glass-border)]">
								<span className="text-xs">🎁</span>
								<span className="text-xs font-semibold">FREE</span>
							</div>
						</div>
						
						<div className="flex items-center gap-2 text-xs">
							<User className="w-5 h-5" />
							<span>Доступно запросов</span>
							<div className="ml-auto flex items-center gap-1 text-lg">
								{me.freeRequestsRemaining || 0} <Edit className="w-4 h-4" />
							</div>
						</div>
					</div>
				)}

				{/* Usage History */}
						{me && (
			<div className="card p-3">
          <div className="flex gap-2 mb-3">
            <button onClick={()=>onChangeTab('debit')} className={`px-3 py-1 rounded text-sm ${historyTab==='debit'?'btn--primary':'btn--secondary'}`}>Траты</button>
            <button onClick={()=>onChangeTab('credit')} className={`px-3 py-1 rounded text-sm ${historyTab==='credit'?'btn--primary':'btn--secondary'}`}>Пополнения</button>
          </div>
				<div className="max-h-80 overflow-auto divide-y divide-white/10">
					{history.map((h, i)=> (
						<div key={i} className="text-sm flex items-center justify-between py-2">
							<span>{h.modality}</span>
							<span className="font-medium">{h.cost_cents}</span>
							<span className="text-tertiary">{new Date(h.created_at).toLocaleString()}</span>
						</div>
					))}
            {history.length===0 && <div className="text-xs text-tertiary">Нет записей</div>}
          </div>
        </div>
      )}
   </div>

  {showTopup && (
			<div className="fixed inset-0 z-50">
				<div className="absolute inset-0 bg-black/60 backdrop-blur-sm" />
				<div className="absolute inset-x-0 bottom-0 p-4 sm:mx-auto sm:max-w-md bg-[rgba(15,23,40,0.6)] backdrop-blur-xl border border-white/20 shadow-lg rounded-t-2xl space-y-3">
					<div className="font-semibold">Пополнить баланс</div>
					<input type="number" min={1} value={topupAmount} onChange={(e)=>setTopupAmount(e.target.value===''?'':parseInt(e.target.value))} className="w-full p-3 input text-sm placeholder-[#6E7A88]" placeholder="Сумма в токенах" />
					<div className="flex gap-2">
						{[100,500,1000].map(v=> <button key={v} onClick={()=>setTopupAmount(v)} className="px-3 py-1 rounded btn--secondary text-sm">{v}</button>)}
					</div>
					<div className="flex gap-2">
						<button onClick={()=>setShowTopup(false)} style={{ borderRadius: 6 }} className="px-4 py-2 btn--secondary">Отмена</button>
						<button onClick={doTopup} style={{ borderRadius: 6 }} className="px-4 py-2 btn--primary">Сохранить</button>
					</div>
				</div>
			</div>
		)}
    </main>
  )
}
