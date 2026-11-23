import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import {
  AlertTriangle,
  ArrowUp,
  ChevronDown,
  ChevronUp,
  Copy,
  ExternalLink,
  FileText,
  MessageSquare,
  Plus,
  Search,
  SortAsc,
  Trash2,
  Zap,
} from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Markdown } from '../components/Markdown'
import { Spinner } from '../components/ui'
import { del, get, post } from '../lib/api'
import { timeOf } from '../lib/format'
import { useCourses } from '../lib/queries'
import type { ChatMessage, ChatSession, Citation } from '../lib/types'

interface ChatResponse {
  session: ChatSession
  user_message: ChatMessage
  message: ChatMessage
}

function scoreTone(s: number) {
  // bge-small cosine similarities: unrelated text ~0.35-0.5, relevant ~0.6-0.85
  if (s >= 0.7) return 'border-emerald-800/70 bg-emerald-950/40 text-emerald-300'
  if (s >= 0.58) return 'border-amber-800/70 bg-amber-950/40 text-amber-300'
  return 'border-red-900/70 bg-red-950/40 text-red-300'
}

async function openDocument(id: string) {
  const token = localStorage.getItem('campuspilot.token')
  const res = await fetch(`/api/documents/${id}/file`, { headers: { Authorization: `Bearer ${token}` } })
  if (!res.ok) return
  window.open(URL.createObjectURL(await res.blob()), '_blank', 'noopener')
}

function Sources({ citations, focus }: { citations: Citation[]; focus: number | null }) {
  const [open, setOpen] = useState(true)
  const [expanded, setExpanded] = useState<Set<number>>(() => new Set(citations.slice(0, 1).map((c) => c.n)))
  const [sort, setSort] = useState<'order' | 'score'>('order')
  const [docFilter, setDocFilter] = useState('')
  const refs = useRef<Record<number, HTMLDivElement | null>>({})

  useEffect(() => {
    if (focus == null) return
    setOpen(true)
    setExpanded((s) => new Set(s).add(focus))
    setTimeout(() => refs.current[focus]?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }), 50)
  }, [focus])

  const avg = citations.length ? citations.reduce((a, c) => a + c.score, 0) / citations.length : 0
  const docs = [...new Set(citations.map((c) => c.document_title))]
  const shown = useMemo(() => {
    let cs = citations.filter((c) => !docFilter || c.document_title === docFilter)
    if (sort === 'score') cs = [...cs].sort((a, b) => b.score - a.score)
    return cs
  }, [citations, sort, docFilter])

  return (
    <div className="mt-3">
      <div className="flex items-center justify-between">
        <button className="flex items-center gap-2 text-sm text-zinc-300" onClick={() => setOpen((o) => !o)}>
          <FileText className="h-4 w-4" /> Sources ({citations.length}) {open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </button>
        <span className={clsx('rounded-md border px-1.5 py-0.5 text-[11px] font-semibold', scoreTone(avg))}>Avg: {Math.round(avg * 100)}%</span>
      </div>
      {open && (
        <>
          <div className="mt-2 flex gap-2">
            <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => setSort((s) => (s === 'order' ? 'score' : 'order'))}>
              <SortAsc className="h-3.5 w-3.5" /> {sort === 'order' ? 'Sort' : 'By relevance'}
            </button>
            {docs.length > 1 && (
              <select className="input w-auto py-1 text-xs" value={docFilter} onChange={(e) => setDocFilter(e.target.value)}>
                <option value="">All documents</option>
                {docs.map((d) => <option key={d}>{d}</option>)}
              </select>
            )}
          </div>
          <div className="mt-2 space-y-2">
            {shown.map((c) => {
              const isOpen = expanded.has(c.n)
              return (
                <div key={c.n} ref={(el) => { refs.current[c.n] = el }} className={clsx('rounded-xl border bg-[#101018]', focus === c.n ? 'border-sky-700' : 'border-line')}>
                  <button
                    className="flex w-full items-center gap-3 px-3 py-2.5 text-left"
                    onClick={() => setExpanded((s) => { const n = new Set(s); if (n.has(c.n)) n.delete(c.n); else n.add(c.n); return n })}
                  >
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-zinc-800 text-xs">{c.n}</span>
                    <FileText className="h-4 w-4 shrink-0 text-muted" />
                    <span className="flex-1 truncate font-medium">{c.document_title}</span>
                    <span className={clsx('flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[11px] font-semibold', scoreTone(c.score))}>
                      {c.score >= 0.6 ? <Zap className="h-3 w-3" /> : <AlertTriangle className="h-3 w-3" />} {Math.round(c.score * 100)}%
                    </span>
                    {isOpen ? <ChevronUp className="h-4 w-4 text-muted" /> : <ChevronDown className="h-4 w-4 text-muted" />}
                  </button>
                  {isOpen && (
                    <div className="border-t border-line px-3 pt-2 pb-3">
                      <blockquote className="rounded-lg border border-line bg-black/30 px-3 py-2 text-sm leading-relaxed text-zinc-400">
                        “{c.snippet}”
                      </blockquote>
                      <div className="mt-2 flex items-center gap-2 text-xs text-muted">
                        <FileText className="h-3.5 w-3.5" /> {c.document_title}
                        {c.course_code && <span>· {c.course_code}</span>}
                        {c.page_start != null && <span>· p. {c.page_start}{c.page_end && c.page_end !== c.page_start ? `–${c.page_end}` : ''}</span>}
                      </div>
                      <div className="mt-2 flex items-center gap-2">
                        <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => openDocument(c.document_id)}>
                          <ExternalLink className="h-3.5 w-3.5" /> View Document
                        </button>
                        <button className="btn-ghost p-1.5" onClick={() => navigator.clipboard.writeText(c.snippet)} aria-label="Copy passage">
                          <Copy className="h-3.5 w-3.5" />
                        </button>
                        <span className="ml-auto font-mono text-[10px] text-dim">#{c.chunk_id.slice(0, 8)}</span>
                      </div>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </>
      )}
    </div>
  )
}

function AssistantMessage({ m }: { m: ChatMessage }) {
  const [focus, setFocus] = useState<number | null>(null)
  return (
    <div className="flex gap-3">
      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-sky-600 text-xs font-bold">AI</span>
      <div className="min-w-0 flex-1 rounded-2xl border border-line bg-card px-4 py-3">
        <div className="mb-1 flex items-center gap-2 text-sm">
          <span className="font-semibold">CampusPilot</span>
          <span className="text-xs text-muted">{timeOf(m.created_at)}</span>
        </div>
        <div className="text-[15px] leading-relaxed text-zinc-200">
          <Markdown text={m.content} citations={m.citation_json.map((c) => c.n)} onCite={(n) => setFocus(n)} />
        </div>
        {m.citation_json.length > 0 && <Sources citations={m.citation_json} focus={focus} />}
      </div>
    </div>
  )
}

export default function ChatPage() {
  const { sessionId } = useParams()
  const nav = useNavigate()
  const qc = useQueryClient()
  const courses = useCourses()
  const [search, setSearch] = useState('')
  const [input, setInput] = useState('')
  const [courseId, setCourseId] = useState('')
  const [pending, setPending] = useState<string | null>(null)
  const bottom = useRef<HTMLDivElement>(null)

  const sessions = useQuery({ queryKey: ['chat-sessions'], queryFn: () => get<ChatSession[]>('/ai/chat-sessions') })
  const messages = useQuery({
    queryKey: ['chat-messages', sessionId],
    queryFn: () => get<ChatMessage[]>(`/ai/chat-sessions/${sessionId}/messages`),
    enabled: !!sessionId,
  })
  const current = sessions.data?.find((s) => s.id === sessionId)

  const send = useMutation({
    mutationFn: (text: string) =>
      post<ChatResponse>('/ai/chat', { message: text, session_id: sessionId ?? null, course_id: sessionId ? null : courseId || null }),
    onMutate: (text) => setPending(text),
    onSuccess: (r) => {
      qc.setQueryData<ChatMessage[]>(['chat-messages', r.session.id], (old) => [...(old ?? []), r.user_message, r.message])
      qc.invalidateQueries({ queryKey: ['chat-sessions'] })
      if (r.session.id !== sessionId) nav(`/chat/${r.session.id}`)
    },
    onSettled: () => setPending(null),
  })
  const remove = useMutation({
    mutationFn: (id: string) => del(`/ai/chat-sessions/${id}`),
    onSuccess: (_, id) => {
      qc.invalidateQueries({ queryKey: ['chat-sessions'] })
      if (id === sessionId) nav('/chat')
    },
  })

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages.data, pending])

  const submit = () => {
    const t = input.trim()
    if (!t || send.isPending) return
    setInput('')
    send.mutate(t)
  }

  const filtered = (sessions.data ?? []).filter((s) => !search || s.title.toLowerCase().includes(search.toLowerCase()))
  const scopeCourse = courses.data?.find((c) => c.id === (current?.course_id ?? courseId))

  return (
    <div className="flex h-full">
      <aside className="flex w-80 shrink-0 flex-col border-r border-line bg-panel">
        <div className="space-y-1 p-3">
          <button className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-card-hover" onClick={() => nav('/chat')}>
            <Plus className="h-4 w-4" /> New Conversation
          </button>
        </div>
        <div className="px-3 pb-3">
          <div className="relative">
            <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-dim" />
            <input className="input pl-9" placeholder="Search conversations…" value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
        </div>
        <div className="section-title flex items-center gap-2 px-4 pb-2">
          <span className="rounded bg-zinc-800 px-1.5 py-0.5 text-[10px]">{filtered.length}</span> Conversations
        </div>
        <div className="flex-1 space-y-0.5 overflow-y-auto px-2 pb-3">
          {filtered.map((s) => (
            <div
              key={s.id}
              className={clsx('group flex items-center gap-2 rounded-lg px-2.5 py-2 text-sm', s.id === sessionId ? 'bg-card-hover ring-1 ring-accent/60' : 'hover:bg-card')}
            >
              <MessageSquare className="h-4 w-4 shrink-0 text-muted" />
              <button className="min-w-0 flex-1 truncate text-left" onClick={() => nav(`/chat/${s.id}`)}>{s.title}</button>
              <button className="text-dim opacity-0 group-hover:opacity-100 hover:text-red-300" onClick={() => remove.mutate(s.id)} aria-label="Delete conversation">
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      </aside>

      <section className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center gap-3 border-b border-line px-6 py-3">
          <span className="h-4 w-0.5 rounded bg-zinc-600" />
          <span className="font-medium">{current?.title ?? 'New conversation'}</span>
          <span className="ml-auto text-xs text-muted">
            Scope: {scopeCourse ? <span style={{ color: scopeCourse.color }}>{scopeCourse.code}</span> : 'All courses'}
          </span>
        </div>

        <div className="flex-1 overflow-y-auto">
          <div className="mx-auto max-w-4xl space-y-5 px-6 py-6">
            {!sessionId && !pending && (
              <div className="mx-auto max-w-xl pt-12 text-center">
                <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-accent/20"><MessageSquare className="h-7 w-7 text-accent-soft" /></div>
                <h2 className="text-2xl font-medium">Ask about your courses</h2>
                <p className="mt-2 text-sm text-muted">
                  Answers are grounded in your uploaded documents with sources, and deadlines come straight from your planner.
                </p>
                <div className="mt-5">
                  <select className="input mx-auto w-64" value={courseId} onChange={(e) => setCourseId(e.target.value)}>
                    <option value="">All courses</option>
                    {courses.data?.map((c) => <option key={c.id} value={c.id}>{c.code} — {c.name}</option>)}
                  </select>
                </div>
                <div className="mt-5 flex flex-wrap justify-center gap-2">
                  {['What assignments are due this week?', 'Summarize my latest lecture notes', 'What does the syllabus say about late work?'].map((s) => (
                    <button key={s} className="btn-ghost rounded-full text-xs" onClick={() => send.mutate(s)}>{s}</button>
                  ))}
                </div>
              </div>
            )}
            {messages.isLoading && <Spinner />}
            {messages.data?.map((m) =>
              m.role === 'user' ? (
                <div key={m.id} className="flex justify-end">
                  <div className="max-w-[75%] rounded-2xl border border-line bg-card-hover px-4 py-2.5 text-[15px]">{m.content}</div>
                </div>
              ) : (
                <AssistantMessage key={m.id} m={m} />
              ),
            )}
            {pending && (
              <>
                <div className="flex justify-end">
                  <div className="max-w-[75%] rounded-2xl border border-line bg-card-hover px-4 py-2.5 text-[15px]">{pending}</div>
                </div>
                <div className="flex items-center gap-3 text-sm text-muted">
                  <span className="flex h-9 w-9 items-center justify-center rounded-full bg-sky-600 text-xs font-bold text-white">AI</span>
                  <Spinner className="h-4 w-4" /> Searching your materials…
                </div>
              </>
            )}
            {send.error && (
              <div className="rounded-xl border border-red-900/60 bg-red-950/30 px-4 py-3 text-sm text-red-300">{(send.error as Error).message}</div>
            )}
            <div ref={bottom} />
          </div>
        </div>

        <div className="px-6 pb-5">
          <form
            className="mx-auto flex max-w-3xl items-end gap-2 rounded-2xl border border-line bg-card p-2"
            onSubmit={(e) => {
              e.preventDefault()
              submit()
            }}
          >
            <textarea
              className="max-h-40 min-h-[44px] flex-1 resize-none bg-transparent px-3 py-2.5 text-[15px] outline-none placeholder:text-dim"
              placeholder="Ask CampusPilot…"
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  submit()
                }
              }}
            />
            <button className="btn-primary h-10 w-10 rounded-xl p-0" disabled={!input.trim() || send.isPending} aria-label="Send">
              <ArrowUp className="h-5 w-5" />
            </button>
          </form>
        </div>
      </section>
    </div>
  )
}
