"use client"

import { authHeaders } from '@/lib/auth'
import { Copy as CopyIcon, RotateCcw } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useAuthProtection } from '@/hooks/useAuthProtection'
import PageLoader from '@/components/PageLoader'

export default function MJPromptPage() {
  const { isLoading, isAuthenticated } = useAuthProtection()
  const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL || ""
  const [options, setOptions] = useState<{
    versions:string[];styles:string[];qualities:string[];ratios:string[];
    defaultVersion:string;defaultStyle:string;defaultQuality:string;defaultRatio:string;
    stylesByVersion: Record<string, string[]>;
  }|null>(null)
  const [prompt, setPrompt] = useState("")
  const [negative, setNegative] = useState("")
  const [version, setVersion] = useState("")
  const [isVersionOpen, setIsVersionOpen] = useState(false)
  const [style, setStyle] = useState("")
  const [isStyleOpen, setIsStyleOpen] = useState(false)
  const [quality, setQuality] = useState("")
  const [isQualityOpen, setIsQualityOpen] = useState(false)
  const [ratio, setRatio] = useState("")
  const [isRatioOpen, setIsRatioOpen] = useState(false)
  const [chaos, setChaos] = useState(0)
  const [stylize, setStylize] = useState(100)
  const [weird, setWeird] = useState(0)
  const [exp, setExp] = useState(1)
  const [sref, setSref] = useState("")
  const [sw, setSw] = useState(0)
  const [oref, setOref] = useState("")
  const [ow, setOw] = useState(0)
  const [preview, setPreview] = useState("")
  const [error, setError] = useState<string| null>(null)
  const [tile, setTile] = useState(false)
  const [toast, setToast] = useState<{ message: string; key: number } | null>(null)

  useEffect(() => {
    const run = async () => {
      try {
        const r = await fetch(`${apiBase}/api/img/mj/options`, { headers: { ...authHeaders() } })
        if (!r.ok) throw new Error('Не удалось загрузить опции')
        const j = await r.json(); setOptions(j)
        setVersion(j.defaultVersion || j.versions[0])
        setStyle(j.defaultStyle || j.styles[0])
        setQuality(j.defaultQuality || j.qualities[0])
        setRatio(j.defaultRatio || j.ratios[0])
        // Load saved user prefs
        try{
          const pr = await fetch(`${apiBase}/api/img/mj/prefs`, { headers: { ...authHeaders() } })
          if (pr.ok){
            const p = await pr.json()
            if (p.version) setVersion(p.version)
            if (p.style!=null) setStyle(p.style)
            if (p.quality) setQuality(p.quality)
            if (p.ratio) setRatio(p.ratio)
            if (typeof p.chaos==='number') setChaos(p.chaos)
            if (typeof p.stylize==='number') setStylize(p.stylize)
            if (typeof p.weird==='number') setWeird(p.weird)
            if (typeof p.exp==='number') setExp(p.exp)
            if (typeof p.tile==='boolean') setTile(p.tile)
            if (typeof p.sref==='string') setSref(p.sref)
            if (typeof p.sw==='number') setSw(p.sw)
            if (typeof p.oref==='string') setOref(p.oref)
            if (typeof p.ow==='number') setOw(p.ow)
            if (typeof p.negative==='string') setNegative(p.negative)
            if (typeof p.prompt==='string' && !prompt){ setPrompt(p.prompt) }
          }
        }catch{}
      } catch (e) { setError((e as Error).message) }
    }
    run()
  }, [apiBase, prompt])

  const resetAll = () => {
    setPrompt(""); setNegative("");
    if (options){ setVersion(options.versions[0]); setStyle(options.styles[0]); setQuality(options.qualities[0]); setRatio(options.ratios[0]) }
    setChaos(0); setStylize(100); setWeird(0); setExp(1);
    setSref(""); setSw(0); setOref(""); setOw(0); setPreview(""); setError(null)
  }

  const buildPreview = async () => {
    try {
      setError(null)
      const text = buildPreviewText()
      setPreview(text)
      // smooth scroll to bottom to show the preview
      try {
        requestAnimationFrame(() => {
          window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'smooth' })
        })
      } catch {}
      // Optionally ping API for validation (non-blocking)
      fetch(`${apiBase}/api/img/mj/prompt/preview`, {
        method: 'POST', headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify({ prompt, negative: negative || undefined, version, style, quality, ratio, chaos, stylize, weird, exp, sref: sref || undefined, sw, oref: oref || undefined, ow, tile })
      }).catch(()=>{})
    } catch (e) { setError((e as Error).message) }
  }

  const buildPreviewText = (): string => {
    const parts: string[] = []
    parts.push((prompt || '').trim())
    ;(negative || '').split(',').map(x=>x.trim()).filter(Boolean).forEach(n=> parts.push(`--no ${n}`))
    if (version) {
      if (version.startsWith('niji')) parts.push(`--${version}`)
      else parts.push(`--v ${version}`)
    }
    if (style && style !== '-') parts.push(`--style ${style}`)
    parts.push(`--quality ${quality}`)
    parts.push(`--ar ${ratio}`)
    parts.push(`--chaos ${chaos}`)
    parts.push(`--stylize ${stylize}`)
    parts.push(`--weird ${weird}`)
    parts.push(`--exp ${exp}`)
    if (tile) parts.push(`--tile`)
    if (sref) parts.push(`--sref ${sref}`)
    if (sref && sw) parts.push(`--sw ${sw}`)
    if (oref) parts.push(`--oref ${oref}`)
    if (oref && ow) parts.push(`--ow ${ow}`)
    return parts.join(' ').trim()
  }

  const copyTextToClipboard = async (text: string): Promise<boolean> => {
    try {
      await navigator.clipboard.writeText(text)
      return true
    } catch {
      try {
        const ta = document.createElement('textarea')
        ta.value = text
        ta.style.position = 'fixed'
        ta.style.opacity = '0'
        ta.style.pointerEvents = 'none'
        document.body.appendChild(ta)
        ta.focus()
        ta.select()
        const ok = document.execCommand('copy')
        document.body.removeChild(ta)
        return ok
      } catch {
        return false
      }
    }
  }

  const copyPreview = async () => {
    const ok = await copyTextToClipboard(preview)
    if (ok) setToast({ message: 'Промпт скопирован', key: Date.now() })
  }

  const closeWebapp = () => {
    try { (window as unknown as { Telegram?: { WebApp?: { close?: () => void } } }).Telegram?.WebApp?.close?.(); return } catch {}
    try { window.close() } catch {}
  }

  // copyAndClose removed (not used anymore)

  if (isLoading || !isAuthenticated) {
    return <PageLoader />
  }

  return (
    <main className="p-6 space-y-3 pb-40 screen-root" data-screen="root">
      <h1 className="text-xl font-semibold">Генератор запроса</h1>
      {toast && (
        <Toast key={toast.key} message={toast.message} onDone={()=> setToast(null)} />
      )}
      {error && <div className="text-red-600 text-sm">{error}</div>}
      {!options && <div className="text-sm text-gray-500">Загрузка опций…</div>}
      {options && (
        <div className="space-y-3">
          <div className="space-y-2 card p-3" data-role="card">
            <label className="block text-base font-semibold mb-1">Промпт</label>
            <textarea value={prompt} onChange={(e)=>setPrompt(e.target.value)} rows={4} placeholder="Введите промпт" className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm placeholder-[#6E7A88] focus:outline-none focus:ring-2 focus:ring-cyan-400" />
            {/* Summary chips like on screenshots */}
            <div className="flex flex-wrap gap-2 pt-2">
              {(negative || '').split(',').map(x=>x.trim()).filter(Boolean).map((n, idx)=> (
                <button key={`neg-${idx}`} className="px-3 py-1 btn--primary text-sm rounded-full" disabled>{`--no ${n}`}</button>
              ))}
              <button className="px-3 py-1 btn--primary text-sm rounded-full" disabled>{version.startsWith('niji') ? `--${version}` : `--v ${version || (options?.versions[0] || '')}`}</button>
              {style && style !== '-' && (
                <button className="px-3 py-1 btn--primary text-sm rounded-full" disabled>{`--style ${style}`}</button>
              )}
              <button className="px-3 py-1 btn--primary text-sm rounded-full" disabled>--quality {quality || (options?.qualities[0] || '')}</button>
              <button className="px-3 py-1 btn--primary text-sm rounded-full" disabled>--ar {ratio || (options?.ratios[0] || '')}</button>
              <button className="px-3 py-1 btn--primary text-sm rounded-full" disabled>--chaos {chaos}</button>
              <button className="px-3 py-1 btn--primary text-sm rounded-full" disabled>--stylize {stylize}</button>
              <button className="px-3 py-1 btn--primary text-sm rounded-full" disabled>--weird {weird}</button>
              <button className="px-3 py-1 btn--primary text-sm rounded-full" disabled>--exp {exp}</button>
              {tile && <button className="px-3 py-1 btn--primary text-sm rounded-full" disabled>--tile</button>}
              {sref && <button className="px-3 py-1 btn--primary text-sm rounded-full" disabled>--sref {sref}</button>}
              {sref && sw ? (<button className="px-3 py-1 btn--primary text-sm rounded-full" disabled>--sw {sw}</button>) : null}
              {oref && <button className="px-3 py-1 btn--primary text-sm rounded-full" disabled>--oref {oref.split(',')[0]}</button>}
              {oref && ow ? (<button className="px-3 py-1 btn--primary text-sm rounded-full" disabled>--ow {ow}</button>) : null}
            </div>
          </div>
          <div className="space-y-2 card p-3" data-role="card">
            <label className="block text-sm">Исключения (--no)</label>
            <textarea value={negative} onChange={(e)=>setNegative(e.target.value)} rows={2} placeholder="Введите исключения" className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm placeholder-[#6E7A88] focus:outline-none focus:ring-2 focus:ring-cyan-400" />
          </div>
          <div className="space-y-3 card p-3" data-role="card">
            <div className="space-y-2">
              <label className="block text-sm">Версия</label>
              <div className="relative">
                <button type="button" onClick={()=>setIsVersionOpen(v=>!v)} className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm text-left focus:outline-none focus:ring-2 focus:ring-cyan-400 flex items-center justify-between">
                  <span>{version || options.versions[0]}</span>
                  <span className={`opacity-70 transition-transform ${isVersionOpen?'rotate-180':''}`}>
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M7 10l5 5 5-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
                  </span>
                </button>
                {isVersionOpen && (
                  <ul className="absolute z-10 mt-1 w-full max-h-60 overflow-auto bg-[#0E131A] border border-white/10 rounded-md shadow-lg scrollbar-dropdown">
                    {options.versions.map(v=> (
                      <li key={v}>
                        <button type="button" onClick={()=>{ setVersion(v); setIsVersionOpen(false) }} className={`w-full text-left px-3 py-2 text-sm hover:bg-white/5 ${version===v?'bg-white/10':''}`}>{v}</button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
            <div className="space-y-2">
              <label className="block text-sm">Стиль</label>
              <div className="relative">
                <button type="button" onClick={()=>setIsStyleOpen(v=>!v)} className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm text-left focus:outline-none focus:ring-2 focus:ring-cyan-400 flex items-center justify-between">
                  <span>{style || options.styles[0]}</span>
                  <span className={`opacity-70 transition-transform ${isStyleOpen?'rotate-180':''}`}>
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M7 10l5 5 5-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
                  </span>
                </button>
                {isStyleOpen && (
                  <ul className="absolute z-10 mt-1 w-full max-h-60 overflow-auto bg-[#0E131A] border border-white/10 rounded-md shadow-lg scrollbar-dropdown">
                    {(options.stylesByVersion?.[version] || options.styles).map(v=> (
                      <li key={v}>
                        <button type="button" onClick={()=>{ setStyle(v); setIsStyleOpen(false) }} className={`w-full text-left px-3 py-2 text-sm hover:bg-white/5 ${style===v?'bg-white/10':''}`}>{v}</button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
            <div className="space-y-2">
              <label className="block text-sm">Качество</label>
              <div className="relative">
                <button type="button" onClick={()=>setIsQualityOpen(v=>!v)} className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm text-left focus:outline-none focus:ring-2 focus:ring-cyan-400 flex items-center justify-between">
                  <span>{quality || options.qualities[0]}</span>
                  <span className={`opacity-70 transition-transform ${isQualityOpen?'rotate-180':''}`}>
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M7 10l5 5 5-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
                  </span>
                </button>
                {isQualityOpen && (
                  <ul className="absolute z-10 mt-1 w-full max-h-60 overflow-auto bg-[#0E131A] border border-white/10 rounded-md shadow-lg scrollbar-dropdown">
                    {options.qualities.map(v=> (
                      <li key={v}>
                        <button type="button" onClick={()=>{ setQuality(v); setIsQualityOpen(false) }} className={`w-full text-left px-3 py-2 text-sm hover:bg-white/5 ${quality===v?'bg-white/10':''}`}>{v}</button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
            <div className="space-y-2">
              <label className="block text-sm">Соотношение сторон</label>
              <div className="relative">
                <button type="button" onClick={()=>setIsRatioOpen(v=>!v)} className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm text-left focus:outline-none focus:ring-2 focus:ring-cyan-400 flex items-center justify-between">
                  <span>{ratio || options.ratios[0]}</span>
                  <span className={`opacity-70 transition-transform ${isRatioOpen?'rotate-180':''}`}>
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M7 10l5 5 5-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
                  </span>
                </button>
                {isRatioOpen && (
                  <ul className="absolute z-10 mt-1 w-full max-h-60 overflow-auto bg-[#0E131A] border border-white/10 rounded-md shadow-lg scrollbar-dropdown">
                    {options.ratios.map(v=> (
                      <li key={v}>
                        <button type="button" onClick={()=>{ setRatio(v); setIsRatioOpen(false) }} className={`w-full text-left px-3 py-2 text-sm hover:bg-white/5 ${ratio===v?'bg-white/10':''}`}>{v}</button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </div>
          <div className="space-y-3 card p-3" data-role="card">
            <div className="space-y-2">
              <label className="block text-sm">Хаос (--chaos): {chaos}</label>
              <input type="range" min={0} max={100} value={chaos} onChange={(e)=>setChaos(parseInt(e.target.value))} className="w-full" />
            </div>
            <div className="space-y-2">
              <label className="block text-sm">Стилизация (--stylize): {stylize}</label>
              <input type="range" min={0} max={1000} value={stylize} onChange={(e)=>setStylize(parseInt(e.target.value))} className="w-full" />
            </div>
            <div className="space-y-2">
              <label className="block text-sm">Необычность (--weird): {weird}</label>
              <input type="range" min={0} max={3000} value={weird} onChange={(e)=>setWeird(parseInt(e.target.value))} className="w-full" />
            </div>
            <div className="space-y-2">
              <label className="block text-sm">Эстетика (--exp): {exp}</label>
              <input type="range" min={1} max={100} value={exp} onChange={(e)=>setExp(parseInt(e.target.value))} className="w-full" />
            </div>
          </div>
          <div className="space-y-3 card p-3" data-role="card">
                <label className="block text-sm">Референс стиля (--sref)</label>
            <input value={sref} onChange={(e)=>setSref(e.target.value)} className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm placeholder-[#6E7A88] focus:outline-none focus:ring-2 focus:ring-cyan-400" placeholder="https://..." />
                <label className={`block text-sm ${!sref? 'opacity-50':''}`}>Опорная сила (--sw): {sw}</label>
            <input type="range" min={0} max={1000} value={sw} disabled={!sref} onChange={(e)=>setSw(parseInt(e.target.value))} className="w-full disabled:opacity-50" />
              </div>
          <div className="space-y-3 card p-3" data-role="card">
                <label className="block text-sm">Референс объекта (--oref)</label>
            <input value={oref} onChange={(e)=>setOref(e.target.value)} className="w-full p-3 bg-[#0E131A] border border-white/10 rounded-md shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] text-sm placeholder-[#6E7A88] focus:outline-none focus:ring-2 focus:ring-cyan-400" placeholder="https://a..., https://b..." />
                <label className={`block text-sm ${!oref? 'opacity-50':''}`}>Опорная сила (--ow): {ow}</label>
            <input type="range" min={0} max={1000} value={ow} disabled={!oref} onChange={(e)=>setOw(parseInt(e.target.value))} className="w-full disabled:opacity-50" />
              </div>
          <div className="space-y-2 card p-3" data-role="card">
            <div className="flex items-center gap-2">
              <input id="tile" type="checkbox" checked={tile} onChange={(e)=>setTile(e.target.checked)} />
              <label htmlFor="tile" className="text-sm">Бесшовный режим (--tile)</label>
            </div>
          </div>
          {preview && (
            <div className="card p-3 space-y-2" data-role="card">
              <div className="flex items-center justify-between">
              <div className="font-semibold">Итоговый промпт</div>
                <button onClick={copyPreview} title="Скопировать" aria-label="Скопировать" className="p-1.5 rounded btn--secondary">
                  <CopyIcon size={16} />
                </button>
              </div>
              <pre className="whitespace-pre-wrap text-sm">{preview}</pre>
            </div>
          )}
          <div>
            <button onClick={resetAll} className="w-full px-4 py-2 btn--secondary inline-flex items-center justify-center gap-2" style={{ borderRadius: 6 }}><RotateCcw size={16} /> <span>Сбросить параметры</span></button>
          </div>
        </div>
      )}
      {/* Bottom fixed action */}
      <div className="fixed left-0 right-0 bottom-0 p-3 bg-[#0E131Acc] backdrop-blur border-t border-white/10 safe-area-bar" style={{ bottom: 'env(safe-area-content-bottom, 0px)' }}>
        <div className="space-y-2">
          <button onClick={buildPreview} className="w-full py-2.5 btn--primary text-lg font-bold" style={{ borderRadius: 6 }}>Показать промпт</button>
          <button onClick={closeWebapp} className="w-full py-2.5 btn--primary text-lg font-bold" style={{ borderRadius: 12 }}>Закрыть окно</button>
        </div>
      </div>
    </main>
  )
}

// Top toast with circular timer (same as /text)
function Toast({ message, onDone, inline }: { message: string; onDone: ()=>void; inline?: boolean }){
  const [progress, setProgress] = useState(1)
  useEffect(()=>{
    const total = 3000
    let raf = 0
    const start = performance.now()
    const tick = (now: number)=>{
      const t = Math.min(1, (now - start) / total)
      setProgress(1 - t)
      if (t < 1) raf = requestAnimationFrame(tick)
      else onDone()
    }
    raf = requestAnimationFrame(tick)
    return ()=> cancelAnimationFrame(raf)
  },[onDone])
  const radius = 10
  const circumference = 2 * Math.PI * radius
  const dash = progress * circumference
  return (
    <div className={`${inline? '' : 'fixed left-0 right-0 top-0 z-50 px-6 mt-3'}`}>
      <div className={`mx-auto ${inline? '' : 'max-w-lg'} flex items-center justify-between gap-3 px-3 py-2 rounded-md border border-cyan-400 bg-cyan-500/20 backdrop-blur shadow`}>
        <div className="text-sm text-cyan-200">{message}</div>
        <svg width="28" height="28" viewBox="0 0 24 24">
          <circle cx="12" cy="12" r={radius} stroke="rgba(59,211,219,0.25)" strokeWidth="2" fill="none" />
          <circle cx="12" cy="12" r={radius} stroke="rgb(34,211,238)" strokeWidth="2" fill="none" strokeLinecap="round" strokeDasharray={`${dash} ${circumference}`} transform="rotate(-90 12 12)" />
        </svg>
      </div>
    </div>
  )
}
