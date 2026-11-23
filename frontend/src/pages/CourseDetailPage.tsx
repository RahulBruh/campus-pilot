import { useMutation, useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import { Calculator, CalendarDays, FileText, GraduationCap, ListChecks, MapPin, Pencil, Plus, Trash2, Upload } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { AssignmentFormModal } from '../components/AssignmentForm'
import { CourseFormModal } from '../components/CourseForm'
import { DocumentList, UploadModal } from '../components/Documents'
import { SyllabusImportModal } from '../components/SyllabusImport'
import { Checkbox, CourseChip, Empty, ErrorBox, PageLoader, PriorityBadge } from '../components/ui'
import { del, post } from '../lib/api'
import { DAYS, clockTime, relativeDue } from '../lib/format'
import {
  useCategories,
  useCourse,
  useCourseAssignments,
  useDeleteAssignment,
  useDocuments,
  useGradeSummary,
  useToggleComplete,
} from '../lib/queries'
import type { Assignment, Course, DocumentT } from '../lib/types'

type Tab = 'assignments' | 'grades' | 'documents' | 'schedule'

export default function CourseDetailPage() {
  const { courseId = '' } = useParams()
  const course = useCourse(courseId)
  const [tab, setTab] = useState<Tab>('assignments')
  const [editing, setEditing] = useState(false)
  const nav = useNavigate()
  const qc = useQueryClient()
  const remove = useMutation({
    mutationFn: () => del(`/courses/${courseId}`),
    onSuccess: () => {
      qc.invalidateQueries()
      nav('/courses')
    },
  })

  if (course.isLoading) return <PageLoader />
  if (course.error) return <div className="p-8"><ErrorBox error={course.error} /></div>
  const c = course.data!

  const tabs: [Tab, string, React.ComponentType<{ className?: string }>][] = [
    ['assignments', 'Assignments', ListChecks],
    ['grades', 'Grades', GraduationCap],
    ['documents', 'Documents', FileText],
    ['schedule', 'Schedule', CalendarDays],
  ]

  return (
    <div className="mx-auto max-w-5xl px-8 py-8">
      <div className="relative mb-6 overflow-hidden rounded-3xl border border-line bg-card p-6">
        <div className="pointer-events-none absolute -top-20 -left-10 h-56 w-56 rounded-full opacity-25 blur-3xl" style={{ backgroundColor: c.color }} />
        <div className="relative flex flex-wrap items-start justify-between gap-4">
          <div>
            <CourseChip code={c.code} color={c.color} />
            <h1 className="mt-3 text-3xl font-medium tracking-tight">{c.name}</h1>
            <div className="mt-1 text-sm text-muted">
              {[c.instructor, c.semester, c.credits != null ? `${c.credits} credits` : null].filter(Boolean).join(' · ')}
            </div>
          </div>
          <div className="flex gap-2">
            <button className="btn-ghost" onClick={() => setEditing(true)}>
              <Pencil className="h-4 w-4" /> Edit
            </button>
            <button
              className="btn-danger"
              onClick={() => confirm(`Delete ${c.code} and all its assignments, documents and study material?`) && remove.mutate()}
            >
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      <div className="mb-5 flex gap-1 border-b border-line">
        {tabs.map(([key, label, Icon]) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={clsx(
              '-mb-px flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm transition',
              tab === key ? 'border-accent text-zinc-100' : 'border-transparent text-muted hover:text-zinc-200',
            )}
          >
            <Icon className="h-4 w-4" /> {label}
          </button>
        ))}
      </div>

      {tab === 'assignments' && <AssignmentsTab course={c} />}
      {tab === 'grades' && <GradesTab course={c} />}
      {tab === 'documents' && <DocumentsTab course={c} />}
      {tab === 'schedule' && <ScheduleTab course={c} />}

      <CourseFormModal open={editing} onClose={() => setEditing(false)} course={c} />
    </div>
  )
}

function AssignmentsTab({ course }: { course: Course }) {
  const list = useCourseAssignments(course.id)
  const toggle = useToggleComplete()
  const remove = useDeleteAssignment()
  const categories = useCategories(course.id)
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<Assignment | undefined>()
  const [showDone, setShowDone] = useState(false)
  const catName = (id: string | null) => categories.data?.find((c) => c.id === id)?.name

  const items = (list.data?.items ?? []).filter((a) => showDone || !a.completed)
  const doneCount = (list.data?.items ?? []).filter((a) => a.completed).length

  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <label className="flex items-center gap-2 text-sm text-muted">
          <input type="checkbox" checked={showDone} onChange={() => setShowDone((s) => !s)} /> Show completed ({doneCount})
        </label>
        <button className="btn-primary" onClick={() => setCreating(true)}>
          <Plus className="h-4 w-4" /> Add assignment
        </button>
      </div>
      {list.isLoading ? (
        <PageLoader />
      ) : items.length ? (
        <div className="card divide-y divide-line">
          {items.map((a) => (
            <div key={a.id} className="group flex items-center gap-3 px-4 py-3">
              <Checkbox checked={a.completed} label={`Complete ${a.title}`} onChange={() => toggle.mutate({ id: a.id, completed: !a.completed })} />
              <button className="min-w-0 flex-1 text-left" onClick={() => setEditing(a)}>
                <div className={clsx('truncate', a.completed && 'text-dim line-through')}>{a.title}</div>
                <div className="mt-0.5 flex items-center gap-2 text-xs text-muted">
                  <PriorityBadge priority={a.priority} />
                  {catName(a.grade_category_id) && <span>{catName(a.grade_category_id)}</span>}
                  {a.grade && (
                    <span className="text-emerald-300">
                      {Number(a.grade.score_earned)}/{Number(a.grade.score_possible)}
                    </span>
                  )}
                </div>
              </button>
              <span className={clsx('text-sm', a.due_date && !a.completed && new Date(a.due_date) < new Date() ? 'text-red-400' : 'text-muted')}>
                {relativeDue(a.due_date)}
              </span>
              <button
                className="rounded-lg p-1.5 text-dim opacity-0 transition group-hover:opacity-100 hover:text-red-300"
                onClick={() => confirm(`Delete “${a.title}”?`) && remove.mutate(a.id)}
                aria-label="Delete assignment"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      ) : (
        <Empty icon={<ListChecks className="h-8 w-8" />} title="No open assignments">
          Add one manually or import a syllabus from the Documents tab.
        </Empty>
      )}
      <AssignmentFormModal open={creating} onClose={() => setCreating(false)} courseId={course.id} />
      <AssignmentFormModal open={!!editing} onClose={() => setEditing(undefined)} courseId={course.id} assignment={editing} />
    </div>
  )
}

function GradesTab({ course }: { course: Course }) {
  const qc = useQueryClient()
  const summary = useGradeSummary(course.id)
  const categories = useCategories(course.id)
  const assignments = useCourseAssignments(course.id)
  const [catName, setCatName] = useState('')
  const [catWeight, setCatWeight] = useState('')
  const [target, setTarget] = useState('90')
  const [itemWeight, setItemWeight] = useState('30')

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['summary', course.id] })
    qc.invalidateQueries({ queryKey: ['categories', course.id] })
    qc.invalidateQueries({ queryKey: ['assignments', course.id] })
  }
  const addCat = useMutation({
    mutationFn: () => post(`/courses/${course.id}/grade-categories`, { name: catName, weight_percent: catWeight }),
    onSuccess: () => {
      setCatName('')
      setCatWeight('')
      refresh()
    },
  })
  const delCat = useMutation({ mutationFn: (id: string) => del(`/grade-categories/${id}`), onSuccess: refresh })
  const setGrade = useMutation({
    mutationFn: ({ id, earned, possible }: { id: string; earned: string; possible: string }) =>
      post(`/assignments/${id}/grade`, { score_earned: earned, score_possible: possible }),
    onSuccess: refresh,
  })
  const required = useMutation({
    mutationFn: () =>
      post<{ required_percent: string | null; achievable: boolean; explanation: string }>(`/courses/${course.id}/required-score`, {
        target_percent: target,
        item_weight_percent: itemWeight,
      }),
  })

  const s = summary.data
  return (
    <div className="space-y-5">
      <div className="grid gap-4 md:grid-cols-3">
        <div className="card p-5 md:col-span-1">
          <div className="section-title">Current grade</div>
          <div className="mt-2 flex items-baseline gap-3">
            <span className="text-5xl font-semibold">{s?.current_percent != null ? `${Number(s.current_percent).toFixed(1)}%` : '—'}</span>
            {s?.letter && <span className="text-2xl text-accent-soft">{s.letter}</span>}
          </div>
          <div className="mt-2 text-xs text-muted">
            Based on {Number(s?.graded_weight ?? 0)}% of the course graded so far. Ungraded work isn’t counted as zero.
          </div>
          {s && !s.scheme_complete && (
            <div className="mt-2 text-xs text-amber-300">Weights total {Number(s.weights_total)}% — add categories to reach 100%.</div>
          )}
        </div>
        <div className="card p-5 md:col-span-2">
          <div className="section-title mb-3">Categories</div>
          <div className="space-y-2.5">
            {s?.categories.map((c) => (
              <div key={c.id} className="flex items-center gap-3">
                <span className="w-32 truncate text-sm">{c.name}</span>
                <span className="w-12 text-xs text-muted">{Number(c.weight_percent)}%</span>
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-zinc-800">
                  <div className="h-full rounded-full" style={{ width: `${Number(c.average_percent ?? 0)}%`, backgroundColor: course.color }} />
                </div>
                <span className="w-16 text-right text-sm">{c.average_percent != null ? `${Number(c.average_percent).toFixed(1)}%` : '—'}</span>
                <button className="text-dim hover:text-red-300" onClick={() => delCat.mutate(c.id)} aria-label={`Delete ${c.name}`}>
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
          <form
            className="mt-4 flex gap-2"
            onSubmit={(e: FormEvent) => {
              e.preventDefault()
              addCat.mutate()
            }}
          >
            <input className="input" placeholder="Category (e.g. Homework)" value={catName} onChange={(e) => setCatName(e.target.value)} required />
            <input className="input w-28" placeholder="Weight %" type="number" step="0.01" min={0} max={100} value={catWeight} onChange={(e) => setCatWeight(e.target.value)} required />
            <button className="btn-primary"><Plus className="h-4 w-4" /></button>
          </form>
          {addCat.error && <div className="mt-2"><ErrorBox error={addCat.error} /></div>}
        </div>
      </div>

      <div className="card p-5">
        <div className="section-title mb-3">Scores</div>
        {!categories.data?.length ? (
          <div className="text-sm text-muted">Add grade categories first, then assign each assignment to a category.</div>
        ) : (
          <div className="divide-y divide-line">
            {assignments.data?.items.map((a) => (
              <GradeRow key={a.id} a={a} category={categories.data?.find((c) => c.id === a.grade_category_id)?.name} onSave={(earned, possible) => setGrade.mutate({ id: a.id, earned, possible })} />
            ))}
          </div>
        )}
        {setGrade.error && <ErrorBox error={setGrade.error} />}
      </div>

      <div className="card p-5">
        <div className="mb-3 flex items-center gap-2 font-medium"><Calculator className="h-4 w-4 text-accent-soft" /> What do I need?</div>
        <form
          className="flex flex-wrap items-end gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            required.mutate()
          }}
        >
          <div>
            <label className="label">Target final %</label>
            <input className="input w-32" type="number" min={0} max={100} value={target} onChange={(e) => setTarget(e.target.value)} />
          </div>
          <div>
            <label className="label">Upcoming item weight %</label>
            <input className="input w-40" type="number" min={1} max={100} value={itemWeight} onChange={(e) => setItemWeight(e.target.value)} />
          </div>
          <button className="btn-primary">Calculate</button>
          {required.data && (
            <div className={clsx('text-sm', required.data.achievable ? 'text-emerald-300' : 'text-amber-300')}>{required.data.explanation}</div>
          )}
        </form>
      </div>
    </div>
  )
}

function GradeRow({ a, category, onSave }: { a: Assignment; category?: string; onSave: (e: string, p: string) => void }) {
  const [earned, setEarned] = useState(a.grade ? String(Number(a.grade.score_earned)) : '')
  const [possible, setPossible] = useState(a.grade ? String(Number(a.grade.score_possible)) : '100')
  const dirty = earned !== (a.grade ? String(Number(a.grade.score_earned)) : '') || (a.grade && possible !== String(Number(a.grade.score_possible)))
  return (
    <form
      className="flex items-center gap-3 py-2"
      onSubmit={(e) => {
        e.preventDefault()
        if (earned) onSave(earned, possible)
      }}
    >
      <span className="min-w-0 flex-1 truncate text-sm">{a.title}</span>
      <span className="w-28 truncate text-xs text-muted">{category ?? <span className="text-amber-400/80">no category</span>}</span>
      <input className="input w-20 py-1" type="number" step="0.01" min={0} value={earned} onChange={(e) => setEarned(e.target.value)} placeholder="—" aria-label="Score earned" />
      <span className="text-muted">/</span>
      <input className="input w-20 py-1" type="number" step="0.01" min={0.01} value={possible} onChange={(e) => setPossible(e.target.value)} aria-label="Score possible" />
      <button className={clsx('btn-ghost py-1 text-xs', !dirty && 'invisible')}>Save</button>
    </form>
  )
}

function DocumentsTab({ course }: { course: Course }) {
  const docs = useDocuments(course.id)
  const [uploading, setUploading] = useState(false)
  const [importing, setImporting] = useState<DocumentT | null>(null)
  return (
    <div>
      <div className="mb-3 flex justify-end">
        <button className="btn-primary" onClick={() => setUploading(true)}>
          <Upload className="h-4 w-4" /> Upload
        </button>
      </div>
      {docs.isLoading ? (
        <PageLoader />
      ) : docs.data?.length ? (
        <div className="card px-4">
          <DocumentList docs={docs.data} onImportSyllabus={setImporting} />
        </div>
      ) : (
        <Empty icon={<FileText className="h-8 w-8" />} title="No documents yet">
          Upload a syllabus to auto-import deadlines, or lecture notes to ask questions about them.
        </Empty>
      )}
      <UploadModal open={uploading} onClose={() => setUploading(false)} courseId={course.id} />
      <SyllabusImportModal doc={importing} onClose={() => setImporting(null)} />
    </div>
  )
}

function ScheduleTab({ course }: { course: Course }) {
  const qc = useQueryClient()
  const [day, setDay] = useState('0')
  const [start, setStart] = useState('10:00')
  const [end, setEnd] = useState('11:15')
  const [location, setLocation] = useState('')
  const [kind, setKind] = useState('Lecture')
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['courses'] })
    qc.invalidateQueries({ queryKey: ['today'] })
    qc.invalidateQueries({ queryKey: ['week'] })
  }
  const add = useMutation({
    mutationFn: () => post(`/courses/${course.id}/meetings`, { day_of_week: Number(day), start_time: start, end_time: end, location: location || null, kind }),
    onSuccess: refresh,
  })
  const remove = useMutation({ mutationFn: (id: string) => del(`/meetings/${id}`), onSuccess: refresh })

  return (
    <div className="space-y-4">
      <div className="card divide-y divide-line">
        {course.meetings.length ? (
          course.meetings.map((m) => (
            <div key={m.id} className="flex items-center gap-4 px-4 py-3 text-sm">
              <span className="w-24 font-medium">{DAYS[m.day_of_week]}</span>
              <span className="w-40">{clockTime(m.start_time)} – {clockTime(m.end_time)}</span>
              <span className="w-20 text-muted">{m.kind}</span>
              <span className="flex flex-1 items-center gap-1 text-muted">{m.location && <><MapPin className="h-3.5 w-3.5" /> {m.location}</>}</span>
              <button className="text-dim hover:text-red-300" onClick={() => remove.mutate(m.id)} aria-label="Delete meeting">
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))
        ) : (
          <div className="px-4 py-6 text-center text-sm text-muted">No class times yet. They power the Today schedule and weekly calendar.</div>
        )}
      </div>
      <form
        className="card flex flex-wrap items-end gap-3 p-4"
        onSubmit={(e) => {
          e.preventDefault()
          add.mutate()
        }}
      >
        <div>
          <label className="label">Day</label>
          <select className="input" value={day} onChange={(e) => setDay(e.target.value)}>
            {DAYS.map((d, i) => <option key={d} value={i}>{d}</option>)}
          </select>
        </div>
        <div>
          <label className="label">Start</label>
          <input className="input" type="time" value={start} onChange={(e) => setStart(e.target.value)} />
        </div>
        <div>
          <label className="label">End</label>
          <input className="input" type="time" value={end} onChange={(e) => setEnd(e.target.value)} />
        </div>
        <div>
          <label className="label">Type</label>
          <select className="input" value={kind} onChange={(e) => setKind(e.target.value)}>
            {['Lecture', 'Lab', 'Discussion', 'Seminar', 'Office hours'].map((k) => <option key={k}>{k}</option>)}
          </select>
        </div>
        <div className="flex-1">
          <label className="label">Location</label>
          <input className="input" value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Science Hall 110" />
        </div>
        <button className="btn-primary"><Plus className="h-4 w-4" /> Add</button>
        {add.error && <div className="w-full"><ErrorBox error={add.error} /></div>}
      </form>
    </div>
  )
}
