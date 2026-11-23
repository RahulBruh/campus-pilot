import { useMutation, useQueryClient } from '@tanstack/react-query'
import { BrainCircuit, FileQuestion, Layers, Plus, Sparkles, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { CourseChip, Empty, ErrorBox, Modal, PageLoader, Spinner } from '../components/ui'
import { del, post } from '../lib/api'
import { shortDate } from '../lib/format'
import { useCourses, useDecks, useDocuments, useQuizzes } from '../lib/queries'
import type { Deck, Quiz } from '../lib/types'

type GenKind = 'quiz' | 'deck'

function GenerateModal({ kind, onClose }: { kind: GenKind | null; onClose: () => void }) {
  const qc = useQueryClient()
  const nav = useNavigate()
  const courses = useCourses()
  const [courseId, setCourseId] = useState('')
  const cid = courseId || courses.data?.[0]?.id || ''
  const docs = useDocuments(cid || undefined)
  const [docId, setDocId] = useState('')
  const [topic, setTopic] = useState('')
  const [count, setCount] = useState(10)
  const [manualTitle, setManualTitle] = useState('')

  const gen = useMutation({
    mutationFn: (): Promise<Quiz | Deck> =>
      kind === 'quiz'
        ? post<Quiz>('/ai/generate-quiz', { course_id: cid, document_id: docId || null, topic: topic || null, count })
        : post<Deck>('/ai/generate-flashcards', { course_id: cid, document_id: docId || null, topic: topic || null, count }),
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: kind === 'quiz' ? ['quizzes'] : ['decks'] })
      onClose()
      nav(kind === 'quiz' ? `/study/quizzes/${r.id}` : `/study/decks/${r.id}`)
    },
  })
  const manual = useMutation({
    mutationFn: () => post<Deck>('/decks', { course_id: cid, title: manualTitle }),
    onSuccess: (d) => {
      qc.invalidateQueries({ queryKey: ['decks'] })
      onClose()
      nav(`/study/decks/${d.id}`)
    },
  })

  const ready = (docs.data ?? []).filter((d) => d.processing_status === 'completed')
  return (
    <Modal open={!!kind} onClose={onClose} title={kind === 'quiz' ? 'Generate a practice quiz' : 'New flashcard deck'}>
      <div className="space-y-3">
        <div>
          <label className="label">Course</label>
          <select className="input" value={cid} onChange={(e) => { setCourseId(e.target.value); setDocId('') }}>
            {courses.data?.map((c) => <option key={c.id} value={c.id}>{c.code} — {c.name}</option>)}
          </select>
        </div>
        <div>
          <label className="label">Source</label>
          <select className="input" value={docId} onChange={(e) => setDocId(e.target.value)}>
            <option value="">All indexed course documents ({ready.length})</option>
            {ready.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}
          </select>
        </div>
        <div className="grid grid-cols-[1fr_100px] gap-3">
          <div>
            <label className="label">Focus topic (optional)</label>
            <input className="input" value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="e.g. shortest path algorithms" />
          </div>
          <div>
            <label className="label">Count</label>
            <input className="input" type="number" min={1} max={30} value={count} onChange={(e) => setCount(Number(e.target.value))} />
          </div>
        </div>
        {gen.error && <ErrorBox error={gen.error} />}
        <button className="btn-primary w-full" onClick={() => gen.mutate()} disabled={!cid || gen.isPending || !ready.length}>
          {gen.isPending ? <Spinner className="h-4 w-4" /> : <Sparkles className="h-4 w-4" />}
          {gen.isPending ? 'Generating…' : `Generate with AI`}
        </button>
        {!ready.length && <div className="text-center text-xs text-muted">Upload and index course documents first.</div>}

        {kind === 'deck' && (
          <div className="border-t border-line pt-3">
            <label className="label">Or create an empty deck</label>
            <div className="flex gap-2">
              <input className="input" value={manualTitle} onChange={(e) => setManualTitle(e.target.value)} placeholder="Deck title" />
              <button className="btn-ghost" onClick={() => manual.mutate()} disabled={!manualTitle || !cid}>Create</button>
            </div>
          </div>
        )}
      </div>
    </Modal>
  )
}

export default function StudyPage() {
  const decks = useDecks()
  const quizzes = useQuizzes()
  const courses = useCourses()
  const qc = useQueryClient()
  const [gen, setGen] = useState<GenKind | null>(null)
  const course = (id: string) => courses.data?.find((c) => c.id === id)
  const delDeck = useMutation({ mutationFn: (id: string) => del(`/decks/${id}`), onSuccess: () => qc.invalidateQueries({ queryKey: ['decks'] }) })
  const delQuiz = useMutation({ mutationFn: (id: string) => del(`/quizzes/${id}`), onSuccess: () => qc.invalidateQueries({ queryKey: ['quizzes'] }) })

  if (decks.isLoading || quizzes.isLoading) return <PageLoader />

  return (
    <div className="mx-auto max-w-6xl px-8 py-8">
      <h1 className="mb-6 text-3xl font-medium tracking-tight">Study</h1>

      <section className="mb-10">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-xl"><Layers className="h-5 w-5 text-accent-soft" /> Flashcard decks</h2>
          <button className="btn-primary" onClick={() => setGen('deck')} disabled={!courses.data?.length}><Plus className="h-4 w-4" /> New deck</button>
        </div>
        {decks.data?.length ? (
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {decks.data.map((d) => {
              const c = course(d.course_id)
              return (
                <div key={d.id} className="card group relative p-4 transition hover:bg-card-hover">
                  <Link to={`/study/decks/${d.id}`} className="absolute inset-0" aria-label={`Open ${d.title}`} />
                  <div className="flex items-center justify-between">
                    {c && <CourseChip code={c.code} color={c.color} size="sm" />}
                    <button className="relative z-10 text-dim opacity-0 group-hover:opacity-100 hover:text-red-300" onClick={() => confirm(`Delete deck “${d.title}”?`) && delDeck.mutate(d.id)} aria-label="Delete deck">
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                  <div className="mt-3 text-lg font-medium">{d.title}</div>
                  <div className="mt-2 flex gap-3 text-sm">
                    <span className="text-muted">{d.card_count} cards</span>
                    {d.due_count > 0 ? <span className="text-emerald-300">{d.due_count} due</span> : <span className="text-dim">all caught up</span>}
                  </div>
                </div>
              )
            })}
          </div>
        ) : (
          <Empty icon={<BrainCircuit className="h-8 w-8" />} title="No decks yet">Generate flashcards from your notes, or build a deck by hand.</Empty>
        )}
      </section>

      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-xl"><FileQuestion className="h-5 w-5 text-accent-soft" /> Practice quizzes</h2>
          <button className="btn-primary" onClick={() => setGen('quiz')} disabled={!courses.data?.length}><Sparkles className="h-4 w-4" /> Generate quiz</button>
        </div>
        {quizzes.data?.length ? (
          <div className="card divide-y divide-line">
            {quizzes.data.map((q) => {
              const c = course(q.course_id)
              return (
                <div key={q.id} className="group flex items-center gap-4 px-4 py-3">
                  {c && <CourseChip code={c.code} color={c.color} size="sm" />}
                  <Link to={`/study/quizzes/${q.id}`} className="flex-1 hover:underline">{q.title}</Link>
                  <span className="text-sm text-muted">{q.question_count} questions</span>
                  <span className="text-xs text-dim">{shortDate(q.created_at)}</span>
                  <button className="text-dim opacity-0 group-hover:opacity-100 hover:text-red-300" onClick={() => delQuiz.mutate(q.id)} aria-label="Delete quiz">
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              )
            })}
          </div>
        ) : (
          <Empty icon={<FileQuestion className="h-8 w-8" />} title="No quizzes yet">Generate a quiz from any indexed course document.</Empty>
        )}
      </section>

      <GenerateModal kind={gen} onClose={() => setGen(null)} />
    </div>
  )
}
