import { FolderOpen, Search, Upload } from 'lucide-react'
import { useMemo, useState } from 'react'
import { DocumentList, UploadModal } from '../components/Documents'
import { SyllabusImportModal } from '../components/SyllabusImport'
import { Empty, PageLoader } from '../components/ui'
import { useCourses, useDocuments } from '../lib/queries'
import type { DocumentT } from '../lib/types'

export default function LibraryPage() {
  const docs = useDocuments()
  const courses = useCourses()
  const [uploading, setUploading] = useState(false)
  const [importing, setImporting] = useState<DocumentT | null>(null)
  const [q, setQ] = useState('')
  const [course, setCourse] = useState('')

  const byId = useMemo(() => new Map(courses.data?.map((c) => [c.id, c])), [courses.data])
  const filtered = (docs.data ?? []).filter(
    (d) => (!course || d.course_id === course) && (!q || d.title.toLowerCase().includes(q.toLowerCase())),
  )

  return (
    <div className="mx-auto max-w-5xl px-8 py-8">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-medium tracking-tight">Library</h1>
          <p className="text-sm text-muted">Syllabi, notes and handouts — indexed for the assistant, quizzes and flashcards.</p>
        </div>
        <button className="btn-primary" onClick={() => setUploading(true)} disabled={!courses.data?.length}>
          <Upload className="h-4 w-4" /> Upload
        </button>
      </div>
      <div className="mb-4 flex gap-3">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-dim" />
          <input className="input pl-9" placeholder="Search documents…" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <select className="input w-56" value={course} onChange={(e) => setCourse(e.target.value)}>
          <option value="">All courses</option>
          {courses.data?.map((c) => <option key={c.id} value={c.id}>{c.code}</option>)}
        </select>
      </div>
      {docs.isLoading ? (
        <PageLoader />
      ) : filtered.length ? (
        <div className="card px-4">
          <DocumentList
            docs={filtered}
            courseCode={(id) => {
              const c = byId.get(id)
              return c ? { code: c.code, color: c.color } : undefined
            }}
            onImportSyllabus={setImporting}
          />
        </div>
      ) : (
        <Empty icon={<FolderOpen className="h-8 w-8" />} title={docs.data?.length ? 'No matches' : 'Your library is empty'}>
          {courses.data?.length ? 'Upload PDFs or text notes to get started.' : 'Create a course first.'}
        </Empty>
      )}
      <UploadModal open={uploading} onClose={() => setUploading(false)} />
      <SyllabusImportModal doc={importing} onClose={() => setImporting(null)} />
    </div>
  )
}
