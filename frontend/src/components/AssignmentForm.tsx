import { useEffect, useState, type FormEvent } from 'react'
import { isoToLocalInput, localInputToIso } from '../lib/format'
import { useCategories, useCourses, useSaveAssignment } from '../lib/queries'
import type { Assignment, Priority } from '../lib/types'
import { ErrorBox, Modal } from './ui'

export function AssignmentFormModal({
  open,
  onClose,
  courseId,
  assignment,
}: {
  open: boolean
  onClose: () => void
  courseId?: string
  assignment?: Assignment
}) {
  const courses = useCourses()
  const [cid, setCid] = useState(courseId ?? '')
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [due, setDue] = useState('')
  const [priority, setPriority] = useState<Priority>('medium')
  const [category, setCategory] = useState('')

  useEffect(() => {
    if (!open) return
    setCid(assignment?.course_id ?? courseId ?? courses.data?.[0]?.id ?? '')
    setTitle(assignment?.title ?? '')
    setDescription(assignment?.description ?? '')
    setDue(isoToLocalInput(assignment?.due_date ?? null))
    setPriority(assignment?.priority ?? 'medium')
    setCategory(assignment?.grade_category_id ?? '')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, assignment, courseId])

  const categories = useCategories(cid)
  const save = useSaveAssignment(cid)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate(
      {
        id: assignment?.id,
        body: {
          title,
          description: description || null,
          due_date: localInputToIso(due),
          priority,
          grade_category_id: category || null,
        },
      },
      { onSuccess: onClose },
    )
  }

  return (
    <Modal open={open} onClose={onClose} title={assignment ? 'Edit assignment' : 'New assignment'}>
      <form onSubmit={submit} className="space-y-3">
        {!courseId && !assignment && (
          <div>
            <label className="label">Course</label>
            <select className="input" value={cid} onChange={(e) => setCid(e.target.value)} required>
              {courses.data?.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.code} — {c.name}
                </option>
              ))}
            </select>
          </div>
        )}
        <div>
          <label className="label">Title</label>
          <input className="input" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Dynamic Programming Homework" required autoFocus />
        </div>
        <div>
          <label className="label">Description</label>
          <textarea className="input min-h-20" value={description} onChange={(e) => setDescription(e.target.value)} />
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="label">Due</label>
            <input className="input" type="datetime-local" value={due} onChange={(e) => setDue(e.target.value)} />
          </div>
          <div>
            <label className="label">Priority</label>
            <select className="input" value={priority} onChange={(e) => setPriority(e.target.value as Priority)}>
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
            </select>
          </div>
        </div>
        {!!categories.data?.length && (
          <div>
            <label className="label">Grade category</label>
            <select className="input" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="">None</option>
              {categories.data.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({Number(c.weight_percent)}%)
                </option>
              ))}
            </select>
          </div>
        )}
        {save.error && <ErrorBox error={save.error} />}
        <div className="flex justify-end gap-2 pt-2">
          <button type="button" className="btn-ghost" onClick={onClose}>
            Cancel
          </button>
          <button className="btn-primary" disabled={save.isPending || !cid}>
            {assignment ? 'Save' : 'Add assignment'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
