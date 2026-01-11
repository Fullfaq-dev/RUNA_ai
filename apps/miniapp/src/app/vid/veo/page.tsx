"use client"
export const dynamic = "force-dynamic"

import { authHeaders } from '@/lib/auth'
import { useEffect, useState } from 'react'
import { useAuthProtection } from '@/hooks/useAuthProtection'
import PageLoader from '@/components/PageLoader'

type VeoModel = { id: string; name: string; priceTokens: number; durations: string[]; aspects: string[] }

// Вспомогательные функции для работы с моделями
const isVeo2 = (name: string) => /veo\s*2/i.test(name)
const normalizeDurationByModel = (dur: string, list: VeoModel[], mId: string) => {
	const m = list.find(x=> x.id===mId)
	if (!m) return dur
	return isVeo2(m.name) ? "5s" : "8s"
}
const normalizeAspect = (a: string) => (a === "9:16" || a === "16:9") ? a : "9:16"

export default function VeoPage() {
	const { isLoading, isAuthenticated } = useAuthProtection()
	const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL || ""
	const [models, setModels] = useState<VeoModel[]>([])
	const [modelId, setModelId] = useState("")
	const [duration, setDuration] = useState("")
	const [aspect, setAspect] = useState("")
	const [isModelsOpen, setIsModelsOpen] = useState(false)
	const [isDurationOpen, setIsDurationOpen] = useState(false)
	const [isAspectOpen, setIsAspectOpen] = useState(false)
	const [error, setError] = useState<string | null>(null)

	useEffect(() => {
		const run = async () => {
			try {
				const r = await fetch(`${apiBase}/api/vid/veo/models`, { headers: { ...authHeaders() } })
				if (!r.ok) throw new Error('Не удалось загрузить модели')
				const j = await r.json()
				// Оставляем только перечисленные модели
				const allow = new Set(["Veo 2","Veo 3","Veo 3 Fast"]) 
				const filtered: VeoModel[] = (j.models || []).filter((m: VeoModel)=> allow.has(m.name))
				setModels(filtered)
				if (filtered.length) {
					// Дефолты: Veo 3 и 16:9
					const defaultModel = filtered.find(m=> /veo\s*3$/i.test(m.name)) || filtered[0]
					setModelId(defaultModel.id)
					setDuration(isVeo2(defaultModel.name) ? "5s" : "8s")
					setAspect("16:9")
				}
				// Попытка подгрузить сохранённые настройки
				try {
					const pr = await fetch(`${apiBase}/api/vid/veo/preferences`, { headers: { ...authHeaders() } })
					if (pr.ok) {
						const p = await pr.json()
						if (p.modelId) setModelId(p.modelId)
						if (p.duration) setDuration(normalizeDurationByModel(p.duration, filtered, p.modelId))
						if (p.aspect) setAspect(normalizeAspect(p.aspect))
					}
				} catch {}
			} catch (e) { setError((e as Error).message) }
		}
		run()
	}, [apiBase])

	// Клэмпим продолжительность и аспект при смене модели
	useEffect(() => {
		const m = models.find((x)=> x.id === modelId)
		if (!m) return
		const d = isVeo2(m.name) ? (duration === '8s' ? '8s' : '5s') : '8s'
		if (duration !== d) setDuration(d)
		if (aspect !== "9:16" && aspect !== "16:9") setAspect("16:9")
	}, [modelId, models, duration, aspect])

	const closeWebapp = () => {
		try { (window as unknown as { Telegram?: { WebApp?: { close?: () => void } } }).Telegram?.WebApp?.close?.(); return } catch {}
		try { window.close() } catch {}
	}

	const save = async () => {
		try {
			setError(null)
			const r = await fetch(`${apiBase}/api/vid/veo/preferences`, { method: 'POST', headers: { 'Content-Type': 'application/json', ...authHeaders() }, body: JSON.stringify({ modelId, duration, aspect }) })
			if (!r.ok) throw new Error('Ошибка сохранения настроек')
			await new Promise((res)=> setTimeout(res, 500))
			closeWebapp()
		} catch (e) { setError((e as Error).message) }
	}

	if (isLoading || !isAuthenticated) {
		return <PageLoader />
	}

	return (
		<main className="p-6 space-y-3 pb-24 screen-root" data-screen="root">
			<h1 className="text-xl font-semibold">
				<span>Veo:</span>
				<span className="ml-1 text-cyan-300">настройки модели</span>
			</h1>
			{error && <div className="text-red-600 text-sm">{error}</div>}
			<div className="grid grid-cols-1 md:grid-cols-2 gap-4">
				<div className="space-y-3 card p-3" data-role="card">
					<div className="mb-3">
						<label className="block text-base font-semibold mb-2">Модель</label>
						<div className="relative">
							<button type="button" onClick={()=>setIsModelsOpen(v=>!v)} className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm text-left focus:outline-none focus:ring-2 focus:ring-cyan-400 flex items-center justify-between">
								<span>{models.find(m=>m.id===modelId)?.name || 'Выберите модель'}</span>
								<span className={`opacity-70 transition-transform ${isModelsOpen?'rotate-180':''}`}>
									<svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M7 10l5 5 5-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
								</span>
							</button>
						{isModelsOpen && (
								<ul className="absolute z-10 mt-1 w-full max-h-60 overflow-auto bg-[#0E131A] border border-white/10 rounded-md shadow-lg scrollbar-dropdown">
								{models.map(m=> (
										<li key={m.id}>
										<button type="button" onClick={async ()=>{ 
											setModelId(m.id); setIsModelsOpen(false)
											// immediately persist on change
											try{ await fetch(`${apiBase}/api/vid/veo/preferences`, { method: 'POST', headers: { 'Content-Type': 'application/json', ...authHeaders() }, body: JSON.stringify({ modelId: m.id, duration: isVeo2(m.name)? '5s':'8s', aspect }) }) }catch{}
										}} className={`w-full text-left px-3 py-2 text-sm hover:bg-white/5 ${modelId===m.id?'bg-white/10':''}`}>{m.name}</button>
										</li>
									))}
								</ul>
							)}
						</div>
					</div>
					<div className="space-y-2 mb-3">
						<label className="block text-sm">Продолжительность</label>
						<div className="relative">
							<button type="button" onClick={()=>setIsDurationOpen(v=>!v)} className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm text-left focus:outline-none focus:ring-2 focus:ring-cyan-400 flex items-center justify-between">
								<span>{duration || (models.find(m=>m.id===modelId) && (isVeo2(models.find(m=>m.id===modelId)!.name) ? '5s' : '8s'))}</span>
								<span className={`opacity-70 transition-transform ${isDurationOpen?'rotate-180':''}`}>
									<svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M7 10l5 5 5-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
								</span>
							</button>
							{isDurationOpen && (
								<ul className="absolute z-10 mt-1 w-full max-h-60 overflow-auto bg-[#0E131A] border border-white/10 rounded-md shadow-lg scrollbar-dropdown">
									{(isVeo2(models.find(m=>m.id===modelId)?.name || '') ? ['5s','8s'] : ['8s']).map(d=> (
										<li key={d}>
											<button type="button" onClick={async ()=>{ setDuration(d); setIsDurationOpen(false); try{ await fetch(`${apiBase}/api/vid/veo/preferences`, { method: 'POST', headers: { 'Content-Type': 'application/json', ...authHeaders() }, body: JSON.stringify({ modelId, duration: d, aspect }) }) }catch{} }} className={`w-full text-left px-3 py-2 text-sm hover:bg-white/5 ${duration===d?'bg-white/10':''}`}>{d}</button>
										</li>
									))}
								</ul>
							)}
						</div>
					</div>
					<div className="space-y-2 mb-3">
						<label className="block text-sm">Соотношение сторон</label>
						<div className="relative">
							<button type="button" onClick={()=>setIsAspectOpen(v=>!v)} className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm text-left focus:outline-none focus:ring-2 focus:ring-cyan-400 flex items-center justify-between">
								<span>{aspect || '9:16'}</span>
								<span className={`opacity-70 transition-transform ${isAspectOpen?'rotate-180':''}`}>
									<svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M7 10l5 5 5-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
								</span>
							</button>
							{isAspectOpen && (
								<ul className="absolute z-10 mt-1 w-full max-h-60 overflow-auto bg-[#0E131A] border border-white/10 rounded-md shadow-lg scrollbar-dropdown">
									{['9:16','16:9'].map(a=> (
										<li key={a}>
											<button type="button" onClick={async ()=>{ setAspect(a); setIsAspectOpen(false); try{ await fetch(`${apiBase}/api/vid/veo/preferences`, { method: 'POST', headers: { 'Content-Type': 'application/json', ...authHeaders() }, body: JSON.stringify({ modelId, duration, aspect: a }) }) }catch{} }} className={`w-full text-left px-3 py-2 text-sm hover:bg-white/5 ${aspect===a?'bg-white/10':''}`}>{a}</button>
										</li>
									))}
								</ul>
							)}
						</div>
					</div>
				</div>
			</div>
			<div className="fixed left-0 right-0 bottom-0 p-3 bg-[#0E131Acc] backdrop-blur border-t border-white/10 safe-area-bar" style={{ bottom: 'env(safe-area-content-bottom, 0px)' }}>
				<button onClick={save} style={{ borderRadius: 6 }} className="w-full py-2.5 btn--primary text-lg font-bold">Сохранить и закрыть</button>
			</div>
		</main>
	)
}
