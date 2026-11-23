import { useQuery } from '@tanstack/react-query'
import clsx from 'clsx'
import { CheckCircle2, ChevronLeft, RotateCcw, XCircle } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ErrorBox, PageLoader } from '../components/ui'
import { get } from '../lib/api'
import type { Quiz, QuizQuestion } from '../lib/types'

function norm(s: string) {
  return s.trim().toLowerCase().replace(/[^\p{L}\p{N} ]/gu, '')
}

function isCorrect(q: QuizQuestion, answer: string) {
  if (!answer) return false
  if (q.question_type === 'short_answer') {
    const a = norm(answer)
    const c = norm(q.correct_answer)
    return a === c || (a.length > 3 && c.includes(a)) || (c.length > 3 && a.includes(c))
  }
  return answer === q.correct_answer
}

export default function QuizPage() {
  const { quizId = '' } = useParams()
  const quiz = useQuery({ queryKey: ['quiz', quizId], queryFn: () => get<Quiz>(`/quizzes/${quizId}`) })
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [submitted, setSubmitted] = useState(false)

  if (quiz.isLoading) return <PageLoader />
  if (quiz.error) return <div className="p-8"><ErrorBox error={quiz.error} /></div>
  const q = quiz.data!
  const score = q.questions.filter((x) => isCorrect(x, answers[x.id] ?? '')).length

  return (
    <div className="mx-auto max-w-3xl px-8 py-8">
      <Link to="/study" className="mb-4 inline-flex items-center gap-1 text-sm text-muted hover:text-zinc-200"><ChevronLeft className="h-4 w-4" /> Study</Link>
      <h1 className="text-3xl font-medium tracking-tight">{q.title}</h1>
      <p className="mb-6 text-sm text-muted">{q.questions.length} questions · AI-generated from your course material</p>

      {submitted && (
        <div className="card mb-6 flex items-center justify-between p-5">
          <div>
            <div className="text-4xl font-semibold">{score}/{q.questions.length}</div>
            <div className="text-sm text-muted">{Math.round((score / q.questions.length) * 100)}% correct</div>
          </div>
          <button className="btn-ghost" onClick={() => { setAnswers({}); setSubmitted(false); window.scrollTo({ top: 0 }) }}>
            <RotateCcw className="h-4 w-4" /> Retake
          </button>
        </div>
      )}

      <ol className="space-y-4">
        {q.questions.map((x, i) => {
          const a = answers[x.id] ?? ''
          const ok = submitted && isCorrect(x, a)
          return (
            <li key={x.id} className={clsx('card p-5', submitted && (ok ? 'border-emerald-800/70' : 'border-red-900/70'))}>
              <div className="mb-3 flex gap-3">
                <span className="text-muted">{i + 1}.</span>
                <span className="flex-1 font-medium">{x.question_text}</span>
                {submitted && (ok ? <CheckCircle2 className="h-5 w-5 text-emerald-400" /> : <XCircle className="h-5 w-5 text-red-400" />)}
              </div>
              {x.question_type === 'short_answer' ? (
                <input
                  className="input"
                  value={a}
                  disabled={submitted}
                  onChange={(e) => setAnswers({ ...answers, [x.id]: e.target.value })}
                  placeholder="Your answer"
                />
              ) : (
                <div className="grid gap-2 sm:grid-cols-2">
                  {x.options_json.map((o) => {
                    const chosen = a === o
                    const correct = submitted && o === x.correct_answer
                    return (
                      <button
                        key={o}
                        disabled={submitted}
                        onClick={() => setAnswers({ ...answers, [x.id]: o })}
                        className={clsx(
                          'rounded-xl border px-3 py-2 text-left text-sm transition',
                          correct ? 'border-emerald-600 bg-emerald-950/40' : chosen ? (submitted ? 'border-red-700 bg-red-950/30' : 'border-accent bg-accent/15') : 'border-line hover:bg-card-hover',
                        )}
                      >
                        {o}
                      </button>
                    )
                  })}
                </div>
              )}
              {submitted && (
                <div className="mt-3 rounded-xl bg-zinc-900 px-3 py-2 text-sm">
                  {!ok && <div className="mb-1"><span className="text-muted">Answer:</span> {x.correct_answer}</div>}
                  {x.explanation && <div className="text-zinc-300">{x.explanation}</div>}
                </div>
              )}
            </li>
          )
        })}
      </ol>

      {!submitted && (
        <div className="mt-6 flex justify-end">
          <button className="btn-primary px-6" onClick={() => { setSubmitted(true); window.scrollTo({ top: 0, behavior: 'smooth' }) }}>
            Submit answers
          </button>
        </div>
      )}
    </div>
  )
}
