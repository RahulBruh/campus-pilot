import { useMutation, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, Copy, Sparkles } from 'lucide-react'
import { useEffect, useState } from 'react'
import { post, userTz } from '../lib/api'
import { isoToLocalInput, localInputToIso } from '../lib/format'
import { useInvalidatePlanning } from '../lib/queries'
import type { DocumentT, Priority, SyllabusProposal } from '../lib/types'
import { Badge, ErrorBox, Modal, Spinner } from './ui'

interface Row {
  include: boolean
  title: string
  due: string
  priority: Priority
  category_name: string | null
  warnings: string[]
  duplicate: boolean
  kind: string
}

export function SyllabusImportModal({ doc, onClose }: { doc: DocumentT | null; onClose: () => void }) {
  const qc = useQueryClient()
  const invalidate = useInvalidatePlanning()
  const [rows, setRows] = useState<Row[]>([])
  const [cats, setCats] = useState<{ include: boolean; name: string; weight: string; exists: boolean }[]>([])

  const parse = useMutation({
    mutationFn: (id: string) => post<SyllabusProposal>('/ai/parse-syllabus', { document_id: id, timezone: userTz() }),
    onSuccess: (p) => {
      setRows(
        p.assignments.map((a) => ({
          include: !a.duplicate,
          title: a.title,
          due: isoToLocalInput(a.due_date),
          priority: a.priority,
          category_name: a.category_name,
          warnings: a.warnings,
          duplicate: a.duplicate,
          kind: a.kind,
        })),
      )
      setCats(p.categories.map((c) => ({ include: !c.exists, name: c.name, weight: c.weight_percent, exists: c.exists })))
    },
  })

  const confirmImport = useMutation({
    mutationFn: () =>
      post<{ created_assignments: number; skipped_duplicates: number; created_categories: number }>('/ai/parse-syllabus/confirm', {
        document_id: doc!.id,
        instructor: parse.data?.instructor ?? null,
        categories: cats.filter((c) => c.include).map((c) => ({ name: c.name, weight_percent: c.weight })),
        assignments: rows
          .filter((r) => r.include)
          .map((r) => ({ title: r.title, due_date: localInputToIso(r.due), priority: r.priority, category_name: r.category_name })),
      }),
    onSuccess: () => {
      invalidate()
      qc.invalidateQueries({ queryKey: ['categories'] })
    },
  })

  useEffect(() => {
    if (doc) {
      parse.reset()
      confirmImport.reset()
      parse.mutate(doc.id)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [doc?.id])

  const p = parse.data
  const update = (i: number, patch: Partial<Row>) => setRows((rs) => rs.map((r, j) => (i === j ? { ...r, ...patch } : r)))

  return (
    <Modal open={!!doc} onClose={onClose} title="Import from syllabus" wide>
      {parse.isPending && (
        <div className="flex flex-col items-center gap-3 py-12 text-muted">
          <Spinner className="h-6 w-6" />
          Reading the syllabus and extracting deadlines…
        </div>
      )}
      {parse.error && <ErrorBox error={parse.error} />}
      {confirmImport.data ? (
        <div className="space-y-4 py-6 text-center">
          <div className="text-lg">
            Imported <b>{confirmImport.data.created_assignments}</b> assignments and <b>{confirmImport.data.created_categories}</b> grade categories.
          </div>
          {confirmImport.data.skipped_duplicates > 0 && <div className="text-sm text-muted">{confirmImport.data.skipped_duplicates} duplicates skipped.</div>}
          <button className="btn-primary" onClick={onClose}>Done</button>
        </div>
      ) : (
        p && (
          <div className="space-y-5">
            <div className="flex items-start gap-2 rounded-xl border border-accent/30 bg-accent/10 px-3 py-2 text-sm">
              <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-accent-soft" />
              AI-extracted — review and correct everything before importing. Nothing is saved until you confirm.
            </div>
            {p.warnings.map((w) => (
              <div key={w} className="flex items-center gap-2 text-sm text-amber-300"><AlertTriangle className="h-4 w-4" /> {w}</div>
            ))}

            <div className="grid grid-cols-2 gap-3 text-sm">
              <div><span className="text-muted">Course:</span> {p.course_code ?? '—'} {p.course_name}</div>
              <div><span className="text-muted">Instructor:</span> {p.instructor ?? '—'}</div>
            </div>

            {cats.length > 0 && (
              <div>
                <div className="section-title mb-2">Grading categories ({Number(p.weights_total)}%)</div>
                <div className="flex flex-wrap gap-2">
                  {cats.map((c, i) => (
                    <label key={i} className="flex items-center gap-2 rounded-lg border border-line px-2.5 py-1.5 text-sm">
                      <input type="checkbox" checked={c.include} disabled={c.exists} onChange={() => setCats((cs) => cs.map((x, j) => (j === i ? { ...x, include: !x.include } : x)))} />
                      {c.name} <span className="text-muted">{Number(c.weight)}%</span>
                      {c.exists && <Badge>exists</Badge>}
                    </label>
                  ))}
                </div>
              </div>
            )}

            <div>
              <div className="section-title mb-2">Assignments ({rows.filter((r) => r.include).length} selected)</div>
              <div className="max-h-[45vh] space-y-2 overflow-y-auto pr-1">
                {rows.map((r, i) => (
                  <div key={i} className="rounded-xl border border-line p-2.5">
                    <div className="flex items-center gap-2">
                      <input type="checkbox" checked={r.include} onChange={() => update(i, { include: !r.include })} aria-label="Include" />
                      <input className="input flex-1 py-1.5" value={r.title} onChange={(e) => update(i, { title: e.target.value })} />
                      <input className="input w-52 py-1.5" type="datetime-local" value={r.due} onChange={(e) => update(i, { due: e.target.value })} />
                      <select className="input w-24 py-1.5" value={r.priority} onChange={(e) => update(i, { priority: e.target.value as Priority })}>
                        <option value="low">Low</option>
                        <option value="medium">Med</option>
                        <option value="high">High</option>
                      </select>
                    </div>
                    <div className="mt-1.5 flex flex-wrap items-center gap-2 pl-6 text-xs text-muted">
                      <Badge>{r.kind}</Badge>
                      {r.category_name && <span>→ {r.category_name}</span>}
                      {r.duplicate && <Badge tone="violet"><Copy className="h-3 w-3" /> already exists</Badge>}
                      {r.warnings.map((w) => (
                        <span key={w} className="flex items-center gap-1 text-amber-300"><AlertTriangle className="h-3 w-3" /> {w}</span>
                      ))}
                    </div>
                  </div>
                ))}
                {rows.length === 0 && <div className="text-sm text-muted">No assignments found.</div>}
              </div>
            </div>

            {p.policies.length > 0 && (
              <details className="text-sm">
                <summary className="cursor-pointer text-muted">Policies found ({p.policies.length})</summary>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-zinc-300">{p.policies.map((x) => <li key={x}>{x}</li>)}</ul>
              </details>
            )}

            {confirmImport.error && <ErrorBox error={confirmImport.error} />}
            <div className="flex justify-end gap-2">
              <button className="btn-ghost" onClick={onClose}>Cancel</button>
              <button className="btn-primary" onClick={() => confirmImport.mutate()} disabled={confirmImport.isPending}>
                Import selected
              </button>
            </div>
          </div>
        )
      )}
    </Modal>
  )
}
