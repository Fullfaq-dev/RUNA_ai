"use client"
export const dynamic = "force-dynamic"

import { authHeaders } from '@/lib/auth'
import { RotateCcw } from 'lucide-react'
import { useEffect, useState } from 'react'
import CategoryNav from '@/components/CategoryNav'
import { useAuthProtection } from '@/hooks/useAuthProtection'
import PageLoader from '@/components/PageLoader'

type FluxModel = { id: string; name: string; priceTokens: number }

const ASPECTS = ["1:1", "16:9", "9:16", "3:2", "2:3", "4:5", "5:4", "3:4", "4:3"]

// Determine which parameters to show based on model
const getModelParams = (modelId: string) => {
    if (modelId === 'flux-schnell') {
        return {
            showParallel: true,
            showSeed: true,
            showCfg: true,
            showSteps: true,
            showRefStrength: true,
            showRawMode: false,
        }
    } else if (modelId === 'flux-1.1-pro-ultra') {
        return {
            showParallel: false,
            showSeed: false,
            showCfg: false,
            showSteps: false,
            showRefStrength: false,
            showRawMode: true,
        }
    }
    // Pro, Kontext models - only aspect
    return {
        showParallel: false,
        showSeed: false,
        showCfg: false,
        showSteps: false,
        showRefStrength: false,
        showRawMode: false,
    }
}

export default function FluxPage() {
	const { isLoading, isAuthenticated } = useAuthProtection()
	const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL || ""
	const [models, setModels] = useState<FluxModel[]>([])
	const [modelId, setModelId] = useState("")
	const [isModelsOpen, setIsModelsOpen] = useState(false)
	const [parallel, setParallel] = useState(1)
	const [isParallelOpen, setIsParallelOpen] = useState(false)
	const [seedRandom, setSeedRandom] = useState(true)
	const [seed, setSeed] = useState<number | "">("")
	const [aspect, setAspect] = useState(ASPECTS[0])
	const [isAspectOpen, setIsAspectOpen] = useState(false)
	const [cfg, setCfg] = useState(3.5)
	const [steps, setSteps] = useState(28)
	const [refStrength, setRefStrength] = useState(50)
	const [isRefOpen, setIsRefOpen] = useState(false)
	const [rawMode, setRawMode] = useState(false)
	const [isRawModeOpen, setIsRawModeOpen] = useState(false)
	const [error, setError] = useState<string | null>(null)

	useEffect(() => {
		const run = async () => {
			try {
				const r = await fetch(`${apiBase}/api/img/flux/models`, { headers: { ...authHeaders() } })
				if (!r.ok) throw new Error('Не удалось загрузить модели')
				const j = await r.json()
					setModels(j.models || [])
					if (j.models?.length) setModelId(prev => prev || j.models[0].id)
			} catch (e) {
				setError((e as Error).message)
			}
		}
		run()
	}, [apiBase])

	// Load saved preferences on open
	useEffect(()=>{
		const run = async ()=>{
			try{
				const r = await fetch(`${apiBase}/api/img/flux/preferences`, { headers: { ...authHeaders() } })
				if(!r.ok) return
				const p = await r.json()
				if (p.modelId) setModelId(p.modelId)
				if (typeof p.parallel === 'number') setParallel(Math.min(3, Math.max(1, p.parallel)))
				if (typeof p.seedRandom === 'boolean') setSeedRandom(p.seedRandom)
				if (p.seed != null && !isNaN(p.seed)) setSeed(Number(p.seed))
				if (p.aspect && ASPECTS.includes(p.aspect)) setAspect(p.aspect)
				if (typeof p.cfg === 'number') setCfg(p.cfg)
				if (typeof p.steps === 'number') setSteps(p.steps)
				if (typeof p.refStrength === 'number') setRefStrength(p.refStrength)
				if (typeof p.rawMode === 'boolean') setRawMode(p.rawMode)
			}catch{}
		}
		run()
	}, [apiBase])

    useEffect(()=>{
        if (!seedRandom && seed === "") setSeed(0)
    }, [seedRandom, seed])

	const resetAll = () => {
        if (models.length) setModelId(models[0].id)
		setParallel(1)
		setSeedRandom(true)
		setSeed("")
		setAspect(ASPECTS[0])
		setCfg(3.5)
		setSteps(28)
		setRefStrength(50)
		setRawMode(false)
		setError(null)
	}

    const closeWebapp = () => {
        try { (window as unknown as { Telegram?: { WebApp?: { close?: () => void } } }).Telegram?.WebApp?.close?.(); return } catch {}
        try { window.close() } catch {}
    }

    const save = async () => {
        try {
            setError(null)
			const params = getModelParams(modelId)
			const payload = {
				modelId,
				aspect,
				parallel: params.showParallel ? parallel : undefined,
				seedRandom: params.showSeed ? seedRandom : undefined,
				seed: params.showSeed && !seedRandom ? (typeof seed === 'number' ? seed : undefined) : undefined,
				cfg: params.showCfg ? cfg : undefined,
				steps: params.showSteps ? steps : undefined,
				refStrength: params.showRefStrength ? refStrength : undefined,
				rawMode: params.showRawMode ? rawMode : undefined,
			}
            const r = await fetch(`${apiBase}/api/img/flux/preferences`, { method: 'POST', headers: { 'Content-Type': 'application/json', ...authHeaders() }, body: JSON.stringify(payload) })
			if (!r.ok) throw new Error('Ошибка сохранения настроек')
            await new Promise((res)=> setTimeout(res, 500))
            closeWebapp()
		} catch (e) {
			setError((e as Error).message)
		}
	}

	const params = getModelParams(modelId)

	if (isLoading || !isAuthenticated) {
		return <PageLoader />
	}

	return (
		<>
		<main className="p-6 space-y-3 pb-32 screen-root" data-screen="root">
	           {error && <div className="text-red-600 text-sm">{error}</div>}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
				<div className="space-y-3 card p-3" data-role="card">
					<div className="mb-3">
                        <label className="block text-base font-semibold mb-2">Модель</label>
                        <div className="relative">
                            <button type="button" onClick={()=>setIsModelsOpen(v=>!v)} className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm text-left focus:outline-none focus:ring-2 focus:ring-cyan-400 flex items-center justify-between">
                                <span>{models.find(m=>m.id===modelId)?.name || 'Выберите модель'}</span>
                                <span className={`opacity-70 transition-transform ${isModelsOpen?'rotate-180':''}`}>
                                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                                        <path d="M7 10l5 5 5-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                                    </svg>
                                </span>
                            </button>
                            {isModelsOpen && (
                                <ul className="absolute z-10 mt-1 w-full max-h-60 overflow-auto bg-[#0E131A] border border-white/10 rounded-md shadow-lg scrollbar-dropdown">
                                    {models.map(m=> (
                                        <li key={m.id}>
                                            <button type="button" onClick={()=>{ setModelId(m.id); setIsModelsOpen(false) }} className={`w-full text-left px-3 py-2 text-sm hover:bg-white/5 ${modelId===m.id?'bg-white/10':''}`}>
                                                {m.name}
                                            </button>
                                        </li>
                                    ))}
                                </ul>
                            )}
                        </div>
                    </div>
                    {params.showParallel && (
                    <div className="space-y-2 mb-3">
                        <label className="block text-sm">Количество одновременных генераций</label>
                        <div className="relative">
                            <button type="button" onClick={()=>setIsParallelOpen(v=>!v)} className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm text-left focus:outline-none focus:ring-2 focus:ring-cyan-400 flex items-center justify-between">
                                <span>{parallel}</span>
                                <span className={`opacity-70 transition-transform ${isParallelOpen?'rotate-180':''}`}>
                                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                                        <path d="M7 10l5 5 5-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                                    </svg>
                                </span>
                            </button>
                            {isParallelOpen && (
                                <ul className="absolute z-10 mt-1 w-full max-h-60 overflow-auto bg-[#0E131A] border border-white/10 rounded-md shadow-lg scrollbar-dropdown">
                                    {[1,2,3].map(v=> (
                                        <li key={v}>
                                            <button type="button" onClick={()=>{ setParallel(v); setIsParallelOpen(false) }} className={`w-full text-left px-3 py-2 text-sm hover:bg-white/5 ${parallel===v?'bg-white/10':''}`}>
                                                {v}
                                            </button>
                                        </li>
                                    ))}
                                </ul>
                            )}
                        </div>
                    </div>
                    )}
                    {params.showSeed && (
                    <>
                    <div className="flex items-center gap-2 mb-3">
                        <input id="seedRandom" type="checkbox" checked={seedRandom} onChange={(e)=>setSeedRandom(e.target.checked)} />
						<label htmlFor="seedRandom" className="text-sm">Случайный seed</label>
					</div>
					<div className="space-y-2 mb-3">
                        <label className={`block text-sm ${seedRandom ? 'opacity-50':''}`}>Seed</label>
						<input type="number" min={0} max={2147483647} value={seed} disabled={seedRandom} onChange={(e)=>setSeed(e.target.value === '' ? '' : parseInt(e.target.value))} className="no-spinner w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm focus:outline-none focus:ring-2 focus:ring-cyan-400 disabled:opacity-50" />
						<input type="range" min={0} max={2147483647} step={1} value={typeof seed === 'number' ? seed : 0} disabled={seedRandom} onChange={(e)=> setSeed(parseInt(e.target.value))} className="w-full disabled:opacity-50" />
					</div>
					</>
                    )}
                    <div className="space-y-2 mb-3">
                        <label className="block text-sm">Соотношение сторон</label>
                        <div className="relative">
                            <button type="button" onClick={()=>setIsAspectOpen(v=>!v)} className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm text-left focus:outline-none focus:ring-2 focus:ring-cyan-400 flex items-center justify-between">
                                <span>{aspect}</span>
                                <span className={`opacity-70 transition-transform ${isAspectOpen?'rotate-180':''}`}>
                                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                                        <path d="M7 10l5 5 5-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                                    </svg>
                                </span>
                            </button>
                            {isAspectOpen && (
                                <ul className="absolute z-10 mt-1 w-full max-h-60 overflow-auto bg-[#0E131A] border border-white/10 rounded-md shadow-lg scrollbar-dropdown">
                                    {ASPECTS.map(a=> (
                                        <li key={a}>
                                            <button type="button" onClick={()=>{ setAspect(a); setIsAspectOpen(false) }} className={`w-full text-left px-3 py-2 text-sm hover:bg-white/5 ${aspect===a?'bg-white/10':''}`}>
                                                {a}
                                            </button>
                                        </li>
                                    ))}
                                </ul>
                            )}
                        </div>
                    </div>
                    {params.showRawMode && (
                    <div className="space-y-2 mb-3">
                        <label className="block text-sm">Raw режим</label>
                        <div className="relative">
                            <button type="button" onClick={()=>setIsRawModeOpen(v=>!v)} className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm text-left focus:outline-none focus:ring-2 focus:ring-cyan-400 flex items-center justify-between">
                                <span>{rawMode ? 'Включен' : 'Выключен'}</span>
                                <span className={`opacity-70 transition-transform ${isRawModeOpen?'rotate-180':''}`}>
                                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                                        <path d="M7 10l5 5 5-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                                    </svg>
                                </span>
                            </button>
                            {isRawModeOpen && (
                                <ul className="absolute z-10 mt-1 w-full max-h-60 overflow-auto bg-[#0E131A] border border-white/10 rounded-md shadow-lg">
                                    {[
                                        { value: true, label: 'Включен' },
                                        { value: false, label: 'Выключен' }
                                    ].map(opt => (
                                        <li key={String(opt.value)}>
                                            <button type="button" onClick={()=>{ setRawMode(opt.value); setIsRawModeOpen(false) }} className={`w-full text-left px-3 py-2 text-sm hover:bg-white/5 ${rawMode===opt.value?'bg-white/10':''}`}>
                                                {opt.label}
                                            </button>
                                        </li>
                                    ))}
                                </ul>
                            )}
                        </div>
                    </div>
                    )}
				</div>
				{(params.showCfg || params.showSteps || params.showRefStrength) && (
				<div className="space-y-3 card p-3" data-role="card">
                    {params.showCfg && (
                    <div className="space-y-2 mb-3">
                        <label className="block text-sm">Cfg Scale: {cfg.toFixed(1)}</label>
						<input type="range" min={1.0} max={4.0} step={0.1} value={cfg} onChange={(e)=>setCfg(parseFloat(e.target.value))} className="w-full" />
					</div>
                    )}
                    {params.showSteps && (
                    <div className="space-y-2 mb-3">
                        <label className="block text-sm">Decoder Inference Step: {steps}</label>
						<input type="range" min={10} max={28} value={steps} onChange={(e)=>setSteps(parseInt(e.target.value))} className="w-full" />
					</div>
                    )}
					{params.showRefStrength && (
					<div className="space-y-2 mb-3">
                        <label className="block text-sm">Сила референса</label>
                        <div className="relative">
                            <button type="button" onClick={()=>setIsRefOpen(v=>!v)} className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm text-left focus:outline-none focus:ring-2 focus:ring-cyan-400 flex items-center justify-between">
                                <span>{refStrength}%</span>
                                <span className={`opacity-70 transition-transform ${isRefOpen?'rotate-180':''}`}>
                                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                                        <path d="M7 10l5 5 5-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                                    </svg>
                                </span>
                            </button>
                            {isRefOpen && (
                                <ul className="absolute z-10 mt-1 w-full max-h-60 overflow-auto bg-[#0E131A] border border-white/10 rounded-md shadow-lg scrollbar-dropdown">
                                    {[10,25,50,75,100].map(v=> (
                                        <li key={v}>
                                            <button type="button" onClick={()=>{ setRefStrength(v); setIsRefOpen(false) }} className={`w-full text-left px-3 py-2 text-sm hover:bg-white/5 ${refStrength===v?'bg-white/10':''}`}>
                                                {v}%
                                            </button>
                                        </li>
                                    ))}
                                </ul>
                            )}
                        </div>
                    </div>
                    )}
				</div>
				)}
			</div>
			<div className="">
				<button onClick={resetAll} style={{ borderRadius: 6 }} className="w-full px-4 py-2 btn--secondary inline-flex items-center justify-center gap-2"><RotateCcw size={16} /> <span>Сбросить параметры</span></button>
            </div>
            <div className="fixed left-0 right-0 bottom-0 p-3 bg-[#0E131Acc] backdrop-blur border-t border-white/10 safe-area-bar" style={{ bottom: 'env(safe-area-content-bottom, 0px)' }}>
                <button onClick={save} style={{ borderRadius: 6 }} className="w-full py-2.5 btn--primary text-lg font-bold">Сохранить и закрыть</button>
            </div>
		</main>
		<style jsx global>{`
			input[type=number].no-spinner::-webkit-outer-spin-button,
			input[type=number].no-spinner::-webkit-inner-spin-button { -webkit-appearance: none; margin: 0; }
			input[type=number].no-spinner { -moz-appearance: textfield; }
		`}</style>
			     <CategoryNav />
		</>
	)
}
