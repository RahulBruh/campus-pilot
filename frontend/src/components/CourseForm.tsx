import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { patch, post } from '../lib/api'
import type { Course } from '../lib/types'
import { ErrorBox, Modal } from './ui'

const COLORS = ['#f59e0b', '#ec4899', '#8b5cf6', '#10b981', '#6366f1', '#06b6d4', '#ef4444', '#84cc16']

export function CourseFormModal({ open, onClose, course }: { open: boolean; onClose: () => void; course?: Course }) {
  const qc = useQueryClient()
  const nav = useNavigate()
  const empty = { name: '', code: '', semester: '', instructor: '', credits: '', color: COLORS[0], term_start: '', term_end: '' }
  const [f, setF] = useState(empty)

  useEffect(() => {
    if (!open) return
    setF(
      course
        ? {
            name: course.name,
            code: course.code,
            semester: course.semester,
            instructor: course.instructor ?? '',
            credits: course.credits?.toString() ?? '',
            color: course.color,
            term_start: course.term_start ?? '',
            term_end: course.term_end ?? '',
          }
        : empty,
    )
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, course])

  const m = useMutation({
    mutationFn: () => {
      const body = {
        name: f.name,
        code: f.code,
        semester: f.semester,
        instructor: f.instructor || null,
        credits: f.credits ? Number(f.credits) : null,
        color: f.color,
        term_start: f.term_start || null,
        term_end: f.term_end || null,
      }
      return course ? patch<Course>(`/courses/${course.id}`, body) : post<Course>('/courses', body)
    },
    onSuccess: (c) => {
      qc.invalidateQueries({ queryKey: ['courses'] })
      qc.invalidateQueries({ queryKey: ['today'] })
      onClose()
      if (!course) nav(`/courses/${c.id}`)
    },
  })

  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    m.mutate()
  }

  return (
    <Modal open={open} onClose={onClose} title={course ? 'Edit course' : 'New course'}>
      <form onSubmit={submit} className="space-y-3">
        <div className="grid grid-cols-3 gap-3">
          <div>
            <label className="label">Code</label>
            <input className="input" value={f.code} onChange={set('code')} placeholder="COMP 4030" required />
          </div>
          <div className="col-span-2">
            <label className="label">Name</label>
            <input className="input" value={f.name} onChange={set('name')} placeholder="Design and Analysis of Algorithms" required />
          </div>
        </div>
        <div className="grid grid-cols-3 gap-3">
          <div>
            <label className="label">Semester</label>
            <input className="input" value={f.semester} onChange={set('semester')} placeholder="Fall 2026" required />
          </div>
          <div>
            <label className="label">Instructor</label>
            <input className="input" value={f.instructor} onChange={set('instructor')} placeholder="Dr. Kim" />
          </div>
          <div>
            <label className="label">Credits</label>
            <input className="input" type="number" min={0} max={20} value={f.credits} onChange={set('credits')} />
          </div>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="label">Term start</label>
            <input className="input" type="date" value={f.term_start} onChange={set('term_start')} />
          </div>
          <div>
            <label className="label">Term end</label>
            <input className="input" type="date" value={f.term_end} onChange={set('term_end')} />
          </div>
        </div>
        <div>
          <label className="label">Color</label>
          <div className="flex gap-2">
            {COLORS.map((c) => (
              <button
                type="button"
                key={c}
                onClick={() => setF({ ...f, color: c })}
                className="h-7 w-7 rounded-full ring-offset-2 ring-offset-panel transition"
                style={{ backgroundColor: c, boxShadow: f.color === c ? `0 0 0 2px #fff` : undefined }}
                aria-label={`Color ${c}`}
              />
            ))}
          </div>
        </div>
        {m.error && <ErrorBox error={m.error} />}
        <div className="flex justify-end gap-2 pt-2">
          <button type="button" className="btn-ghost" onClick={onClose}>
            Cancel
          </button>
          <button className="btn-primary" disabled={m.isPending}>
            {course ? 'Save' : 'Create course'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
