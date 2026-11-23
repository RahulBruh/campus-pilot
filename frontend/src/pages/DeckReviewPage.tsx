import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import { ArrowUp, BarChart2, BookOpen, Brain, ChevronLeft, Lightbulb, Pencil, Plus, RotateCcw, Shuffle, Trash2 } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Empty, ErrorBox, Modal, PageLoader, Spinner } from '../components/ui'
import { del, get, patch, post } from '../lib/api'
import type { Card, Rating, ReviewQueue } from '../lib/types'

const RATINGS: { r: Rating; label: string; cls: string; icon: typeof RotateCcw }[] = [
  { r: 'again', label: 'Again', cls: 'border-red-900/70 bg-red-950/40 text-red-300 hover:bg-red-950/70', icon: RotateCcw },
  { r: 'hard', label: 'Hard', cls: 'border-amber-800/70 bg-amber-950/40 text-amber-300 hover:bg-amber-950/70', icon: BarChart2 },
  { r: 'good', label: 'Good', cls: 'border-lime-800/70 bg-lime-950/40 text-lime-300 hover:bg-lime-950/70', icon: BarChart2 },
  { r: 'easy', label: 'Easy', cls: 'border-emerald-800/70 bg-emerald-950/40 text-emerald-300 hover:bg-emerald-950/70', icon: BarChart2 },
]

interface HelpMsg {
  role: 'user' | 'ai'
  text: string
}

export default function DeckReviewPage() {
  const { deckId = '' } = useParams()
  const qc = useQueryClient()
  const [practiceAll, setPracticeAll] = useState(false)
  const queue = useQuery({
    queryKey: ['review', deckId, practiceAll],
    queryFn: () => get<ReviewQueue>(`/decks/${deckId}/review${practiceAll ? '?all_cards=true' : ''}`),
  })
  const [order, setOrder] = useState<Card[]>([])
  const [idx, setIdx] = useState(0)
  const [revealed, setRevealed] = useState(false)
  const [typeMode, setTypeMode] = useState(false)
  const [typed, setTyped] = useState('')
  const [reviewed, setReviewed] = useState(0)
  const [help, setHelp] = useState<HelpMsg[]>([])
  const [ask, setAsk] = useState('')
  const [editing, setEditing] = useState<Card | 'new' | null>(null)

  useEffect(() => {
    if (queue.data) {
      setOrder(queue.data.due)
      setIdx(0)
      setRevealed(false)
    }
  }, [queue.data])

  const card = order[idx]
  useEffect(() => {
    setHelp([])
    setTyped('')
  }, [card?.id])

  const review = useMutation({
    mutationFn: (rating: Rating) => post<Card>(`/flashcards/${card!.id}/review`, { rating }),
    onSuccess: (_, rating) => {
      setReviewed((n) => n + 1)
      setRevealed(false)
      if (rating === 'again') setOrder((o) => [...o, card!])
      setIdx((i) => i + 1)
      qc.invalidateQueries({ queryKey: ['decks'] })
    },
  })
  const helpM = useMutation({
    mutationFn: (v: { action: string; question?: string }) => post<{ text: string }>(`/flashcards/${card!.id}/help`, v),
    onSuccess: (r) => setHelp((h) => [...h, { role: 'ai', text: r.text }]),
    onError: (e) => setHelp((h) => [...h, { role: 'ai', text: `⚠ ${(e as Error).message}` }]),
  })
  const remove = useMutation({
    mutationFn: () => del(`/flashcards/${card!.id}`),
    onSuccess: () => {
      setOrder((o) => o.filter((c) => c.id !== card!.id))
      qc.invalidateQueries({ queryKey: ['decks'] })
    },
  })

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).tagName === 'INPUT' || (e.target as HTMLElement).tagName === 'TEXTAREA' || editing) return
      if (e.key === ' ') {
        e.preventDefault()
        setRevealed(true)
      }
      if (revealed && card && ['1', '2', '3', '4'].includes(e.key)) review.mutate(RATINGS[Number(e.key) - 1].r)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [revealed, card, review, editing])

  const total = order.length
  const progress = total ? Math.min(1, idx / total) : 1
  const previews = queue.data?.previews[card?.id ?? ''] ?? null
  const askHelp = (action: string, question?: string) => {
    setHelp((h) => [...h, { role: 'user', text: question ?? action[0].toUpperCase() + action.slice(1) }])
    helpM.mutate({ action, question })
  }
  const typedCorrect = useMemo(
    () => !!card && typed.trim().length > 0 && card.back_text.toLowerCase().includes(typed.trim().toLowerCase()),
    [typed, card],
  )

  if (queue.isLoading) return <PageLoader />
  if (queue.error) return <div className="p-8"><ErrorBox error={queue.error} /></div>
  const deck = queue.data!.deck

  return (
    <div className="flex h-full flex-col px-6 py-5">
      <div className="mb-3 flex items-center gap-3">
        <Link to="/study" className="rounded-lg p-1.5 text-muted hover:bg-card-hover" aria-label="Back"><ChevronLeft className="h-5 w-5" /></Link>
        <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-600"><Brain className="h-5 w-5" /></span>
        <h1 className="text-3xl font-bold tracking-tight">{deck.title}</h1>
        <div className="ml-auto flex items-center gap-2">
          <button className="btn-ghost" onClick={() => setEditing('new')}><Plus className="h-4 w-4" /> Card</button>
          <button className="btn-ghost" onClick={() => { setOrder((o) => [...o.slice(0, idx), ...o.slice(idx).sort(() => Math.random() - 0.5)]); setRevealed(false) }}>
            <Shuffle className="h-4 w-4" /> Shuffle
          </button>
          <span className="rounded-lg bg-zinc-800 px-3 py-1.5 text-lg font-semibold" title="Cards in deck">{deck.card_count}</span>
          <span className="rounded-lg bg-emerald-800/80 px-3 py-1.5 text-lg font-semibold" title="Reviewed this session">{reviewed}</span>
        </div>
      </div>
      <div className="mb-5 h-2 overflow-hidden rounded-full bg-zinc-800">
        <div className="h-full rounded-full bg-emerald-600 transition-all" style={{ width: `${progress * 100}%` }} />
      </div>

      {!card ? (
        <div className="flex flex-1 items-center justify-center">
          <Empty icon={<BookOpen className="h-8 w-8" />} title={deck.card_count ? 'All caught up!' : 'This deck is empty'}>
            {deck.card_count ? (
              <button className="btn-ghost mt-2" onClick={() => setPracticeAll(true)}>Practice all {deck.card_count} cards anyway</button>
            ) : (
              <button className="btn-primary mt-2" onClick={() => setEditing('new')}><Plus className="h-4 w-4" /> Add a card</button>
            )}
          </Empty>
        </div>
      ) : (
        <div className="grid min-h-0 flex-1 gap-5 lg:grid-cols-2">
          {/* card */}
          <div className="flex min-h-[420px] flex-col rounded-3xl border-2 border-zinc-700 bg-[#111] p-6">
            <div className="flex justify-end gap-2">
              <button className="rounded-xl border border-zinc-700 p-2.5 hover:bg-zinc-800" onClick={() => setEditing(card)} aria-label="Edit card"><Pencil className="h-4 w-4" /></button>
              <button className="rounded-xl border border-zinc-700 p-2.5 hover:bg-zinc-800" onClick={() => confirm('Delete this card?') && remove.mutate()} aria-label="Delete card"><Trash2 className="h-4 w-4" /></button>
            </div>
            <div className="flex flex-1 items-center justify-center px-4 text-center text-2xl">{card.front_text}</div>
            <div className="my-2 border-t border-zinc-700" />
            <button className="flex flex-1 items-center justify-center px-4 text-center text-2xl" onClick={() => setRevealed(true)}>
              {revealed ? (
                card.back_text
              ) : typeMode ? (
                <span className="text-base text-muted">Type your answer below, then press Enter</span>
              ) : (
                <span className="text-base text-muted">Click or press Space to reveal</span>
              )}
            </button>
            {typeMode && !revealed && (
              <input
                className="input mt-2"
                value={typed}
                onChange={(e) => setTyped(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && setRevealed(true)}
                placeholder="Your answer…"
                autoFocus
              />
            )}
            {typeMode && revealed && typed && (
              <div className={clsx('mt-2 text-center text-sm', typedCorrect ? 'text-emerald-300' : 'text-amber-300')}>
                You wrote: “{typed}” {typedCorrect ? '✓ looks right' : '— compare with the answer'}
              </div>
            )}
          </div>

          {/* helper */}
          <div className="flex min-h-[420px] flex-col rounded-3xl border-2 border-zinc-700 bg-[#111] p-6">
            <div className="flex items-start gap-3">
              <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-violet-500/80"><Lightbulb className="h-6 w-6" /></span>
              <p className="text-lg">Hi! I’m your study helper. Ask me anything about this card or use the shortcuts below.</p>
            </div>
            <div className="mt-4 flex-1 space-y-3 overflow-y-auto">
              {help.map((m, i) => (
                <div key={i} className={clsx('rounded-xl px-3 py-2 text-sm whitespace-pre-wrap', m.role === 'user' ? 'ml-auto w-fit bg-accent/30' : 'bg-zinc-800/70')}>
                  {m.text}
                </div>
              ))}
              {helpM.isPending && <Spinner />}
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              {[['explain', 'Explain'], ['example', 'Example'], ['memo', 'Memo']].map(([a, l]) => (
                <button key={a} className="btn-ghost rounded-xl border-zinc-700" onClick={() => askHelp(a)} disabled={helpM.isPending}>{l}</button>
              ))}
            </div>
            <form
              className="mt-3 flex items-center gap-2 rounded-xl border-2 border-zinc-700 p-1.5"
              onSubmit={(e) => {
                e.preventDefault()
                if (ask.trim()) {
                  askHelp('ask', ask.trim())
                  setAsk('')
                }
              }}
            >
              <input className="flex-1 bg-transparent px-2 text-sm italic outline-none" placeholder="Ask me anything…" value={ask} onChange={(e) => setAsk(e.target.value)} />
              <button className="rounded-lg border border-zinc-700 p-2 hover:bg-zinc-800" aria-label="Send"><ArrowUp className="h-4 w-4" /></button>
            </form>
          </div>
        </div>
      )}

      {/* footer */}
      <div className="mt-5 flex items-center justify-between">
        <label className="flex items-center gap-3 rounded-xl border border-zinc-700 px-4 py-2.5">
          Type Answer
          <button
            role="switch"
            aria-checked={typeMode}
            onClick={() => setTypeMode((t) => !t)}
            className={clsx('relative h-6 w-11 rounded-full transition', typeMode ? 'bg-accent' : 'bg-zinc-700')}
          >
            <span className={clsx('absolute top-0.5 h-5 w-5 rounded-full bg-white transition', typeMode ? 'left-5.5' : 'left-0.5')} />
          </button>
        </label>
        <div className="flex gap-3">
          {RATINGS.map(({ r, label, cls, icon: Icon }, i) => (
            <button
              key={r}
              className={clsx('flex items-center gap-2 rounded-xl border px-5 py-2.5 font-medium transition disabled:opacity-40', cls)}
              disabled={!revealed || !card || review.isPending}
              onClick={() => review.mutate(r)}
              title={`Shortcut: ${i + 1}`}
            >
              <Icon className="h-4 w-4" /> {label} <span className="text-xs opacity-80">{previews?.[r]}</span>
            </button>
          ))}
        </div>
        <div className="w-[150px]" />
      </div>

      <CardEditor
        deckId={deckId}
        card={editing}
        onClose={() => setEditing(null)}
        onSaved={(c) => {
          setOrder((o) => (o.some((x) => x.id === c.id) ? o.map((x) => (x.id === c.id ? c : x)) : o))
          qc.invalidateQueries({ queryKey: ['decks'] })
          if (editing === 'new') queue.refetch()
        }}
      />
    </div>
  )
}

function CardEditor({ deckId, card, onClose, onSaved }: { deckId: string; card: Card | 'new' | null; onClose: () => void; onSaved: (c: Card) => void }) {
  const [front, setFront] = useState('')
  const [back, setBack] = useState('')
  useEffect(() => {
    setFront(card && card !== 'new' ? card.front_text : '')
    setBack(card && card !== 'new' ? card.back_text : '')
  }, [card])
  const save = useMutation({
    mutationFn: () =>
      card === 'new'
        ? post<Card>(`/decks/${deckId}/cards`, { front_text: front, back_text: back })
        : patch<Card>(`/flashcards/${(card as Card).id}`, { front_text: front, back_text: back }),
    onSuccess: (c) => {
      onSaved(c)
      onClose()
    },
  })
  return (
    <Modal open={!!card} onClose={onClose} title={card === 'new' ? 'New card' : 'Edit card'}>
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); save.mutate() }}>
        <div>
          <label className="label">Front</label>
          <textarea className="input min-h-20" value={front} onChange={(e) => setFront(e.target.value)} required autoFocus />
        </div>
        <div>
          <label className="label">Back</label>
          <textarea className="input min-h-20" value={back} onChange={(e) => setBack(e.target.value)} required />
        </div>
        {save.error && <ErrorBox error={save.error} />}
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={save.isPending}>Save</button>
        </div>
      </form>
    </Modal>
  )
}
