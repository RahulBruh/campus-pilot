import { useMutation, useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import { AlertTriangle, CheckCircle2, FileText, RefreshCw, Trash2, Upload, Wand2 } from 'lucide-react'
import { useState } from 'react'
import { api, del, post } from '../lib/api'
import { bytes, shortDate } from '../lib/format'
import { useCourses } from '../lib/queries'
import type { DocumentT } from '../lib/types'
import { Badge, ErrorBox, Modal, Spinner } from './ui'

export const DOC_TYPES = [
  ['notes', 'Lecture notes'],
  ['syllabus', 'Syllabus'],
  ['handout', 'Handout'],
  ['assignment', 'Assignment instructions'],
  ['study_guide', 'Study guide'],
  ['reference', 'Reference'],
  ['other', 'Other'],
] as const

export function StatusBadge({ status }: { status: DocumentT['processing_status'] }) {
  if (status === 'completed') return <Badge tone="green"><CheckCircle2 className="h-3 w-3" /> Indexed</Badge>
  if (status === 'failed') return <Badge tone="red"><AlertTriangle className="h-3 w-3" /> Failed</Badge>
  return <Badge tone="blue"><Spinner className="h-3 w-3" /> {status === 'pending' ? 'Queued' : 'Processing'}</Badge>
}

export function UploadModal({ open, onClose, courseId }: { open: boolean; onClose: () => void; courseId?: string }) {
  const qc = useQueryClient()
  const courses = useCourses()
  const [cid, setCid] = useState(courseId ?? '')
  const [type, setType] = useState('notes')
  const [title, setTitle] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const effectiveCid = courseId ?? (cid || courses.data?.[0]?.id || '')

  const m = useMutation({
    mutationFn: () => {
      const fd = new FormData()
      fd.append('file', file!)
      fd.append('type', type)
      if (title) fd.append('title', title)
      return api<DocumentT>(`/courses/${effectiveCid}/documents`, { method: 'POST', body: fd })
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['documents'] })
      setFile(null)
      setTitle('')
      onClose()
    },
  })

  return (
    <Modal open={open} onClose={onClose} title="Upload document">
      <form
        className="space-y-3"
        onSubmit={(e) => {
          e.preventDefault()
          m.mutate()
        }}
      >
        {!courseId && (
          <div>
            <label className="label">Course</label>
            <select className="input" value={effectiveCid} onChange={(e) => setCid(e.target.value)}>
              {courses.data?.map((c) => (
                <option key={c.id} value={c.id}>{c.code} — {c.name}</option>
              ))}
            </select>
          </div>
        )}
        <label
          className={clsx(
            'flex cursor-pointer flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed px-4 py-8 text-center transition',
            file ? 'border-accent/60 bg-accent/5' : 'border-line hover:border-zinc-500',
          )}
        >
          <Upload className="h-6 w-6 text-muted" />
          <span className="text-sm">{file ? `${file.name} (${bytes(file.size)})` : 'Choose a PDF, .txt, or .md file (max 20 MB)'}</span>
          <input type="file" className="hidden" accept=".pdf,.txt,.md,application/pdf,text/plain,text/markdown" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </label>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="label">Type</label>
            <select className="input" value={type} onChange={(e) => setType(e.target.value)}>
              {DOC_TYPES.map(([v, l]) => (
                <option key={v} value={v}>{l}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="label">Title (optional)</label>
            <input className="input" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="From filename" />
          </div>
        </div>
        {m.error && <ErrorBox error={m.error} />}
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={!file || !effectiveCid || m.isPending}>
            {m.isPending ? <Spinner className="h-4 w-4" /> : <Upload className="h-4 w-4" />} Upload
          </button>
        </div>
      </form>
    </Modal>
  )
}

export function DocumentList({
  docs,
  courseCode,
  onImportSyllabus,
}: {
  docs: DocumentT[]
  courseCode?: (courseId: string) => { code: string; color: string } | undefined
  onImportSyllabus?: (doc: DocumentT) => void
}) {
  const qc = useQueryClient()
  const remove = useMutation({
    mutationFn: (id: string) => del(`/documents/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['documents'] }),
  })
  const reprocess = useMutation({
    mutationFn: (id: string) => post(`/documents/${id}/reprocess`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['documents'] }),
  })
  return (
    <div className="divide-y divide-line">
      {docs.map((d) => {
        const c = courseCode?.(d.course_id)
        return (
          <div key={d.id} className="flex items-center gap-4 py-3">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-zinc-800">
              <FileText className="h-5 w-5 text-zinc-300" />
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2">
                <a
                  className="truncate font-medium hover:underline"
                  href="#"
                  onClick={async (e) => {
                    e.preventDefault()
                    const token = localStorage.getItem('campuspilot.token')
                    const res = await fetch(`/api/documents/${d.id}/file`, { headers: { Authorization: `Bearer ${token}` } })
                    const url = URL.createObjectURL(await res.blob())
                    window.open(url, '_blank', 'noopener')
                  }}
                >
                  {d.title}
                </a>
                <StatusBadge status={d.processing_status} />
              </div>
              <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-muted">
                {c && <span style={{ color: c.color }}>{c.code}</span>}
                <span className="capitalize">{d.type.replace('_', ' ')}</span>·<span>{bytes(d.size_bytes)}</span>
                {d.page_count != null && <>·<span>{d.page_count} pages</span></>}
                {d.chunk_count > 0 && <>·<span>{d.chunk_count} chunks</span></>}·<span>{shortDate(d.created_at)}</span>
              </div>
              {d.error_message && <div className="mt-1 text-xs text-red-400">{d.error_message}</div>}
            </div>
            {onImportSyllabus && d.processing_status === 'completed' && (
              <button className="btn-ghost py-1.5 text-xs" onClick={() => onImportSyllabus(d)}>
                <Wand2 className="h-3.5 w-3.5" /> Import syllabus
              </button>
            )}
            {d.processing_status === 'failed' && (
              <button className="btn-ghost p-2" onClick={() => reprocess.mutate(d.id)} title="Retry processing" aria-label="Retry processing">
                <RefreshCw className="h-4 w-4" />
              </button>
            )}
            <button
              className="rounded-lg p-2 text-muted hover:bg-card-hover hover:text-red-300"
              onClick={() => confirm(`Delete “${d.title}”?`) && remove.mutate(d.id)}
              aria-label="Delete document"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        )
      })}
    </div>
  )
}
