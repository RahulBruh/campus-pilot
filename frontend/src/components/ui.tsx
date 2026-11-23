import clsx from 'clsx'
import { Loader2, X } from 'lucide-react'
import { useEffect, type ReactNode } from 'react'

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={clsx('animate-spin text-muted', className ?? 'h-5 w-5')} />
}

export function PageLoader() {
  return (
    <div className="flex h-64 items-center justify-center">
      <Spinner className="h-6 w-6" />
    </div>
  )
}

export function ErrorBox({ error }: { error: unknown }) {
  const msg = error instanceof Error ? error.message : 'Something went wrong'
  return <div className="rounded-xl border border-red-900/60 bg-red-950/30 px-4 py-3 text-sm text-red-300">{msg}</div>
}

export function Empty({ icon, title, children }: { icon?: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 rounded-2xl border border-dashed border-line px-6 py-10 text-center">
      {icon && <div className="text-dim">{icon}</div>}
      <div className="font-medium text-zinc-200">{title}</div>
      {children && <div className="text-sm text-muted">{children}</div>}
    </div>
  )
}

/** Solid colored course code pill, like "MATH 301" in the dashboard. */
export function CourseChip({ code, color, size = 'md' }: { code: string; color: string; size?: 'sm' | 'md' }) {
  return (
    <span
      className={clsx(
        'inline-flex items-center rounded-lg font-bold tracking-wide text-white shadow-sm',
        size === 'sm' ? 'px-2 py-0.5 text-[11px]' : 'px-3 py-1.5 text-xs',
      )}
      style={{ backgroundColor: color, boxShadow: `0 0 18px ${color}40` }}
    >
      {code}
    </span>
  )
}

export function Dot({ color, className }: { color: string; className?: string }) {
  return <span className={clsx('inline-block h-2.5 w-2.5 shrink-0 rounded-full', className)} style={{ backgroundColor: color }} />
}

export function Badge({ children, tone = 'default' }: { children: ReactNode; tone?: 'default' | 'green' | 'red' | 'amber' | 'blue' | 'violet' }) {
  const tones = {
    default: 'bg-zinc-800 text-zinc-300',
    green: 'bg-emerald-950/60 text-emerald-300 border border-emerald-900/60',
    red: 'bg-red-950/50 text-red-300 border border-red-900/60',
    amber: 'bg-amber-950/50 text-amber-300 border border-amber-900/60',
    blue: 'bg-sky-950/50 text-sky-300 border border-sky-900/60',
    violet: 'bg-violet-950/60 text-violet-300 border border-violet-900/60',
  }
  return <span className={clsx('inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-semibold', tones[tone])}>{children}</span>
}

export function PriorityBadge({ priority }: { priority: string }) {
  if (priority === 'high') return <Badge tone="red">High</Badge>
  if (priority === 'low') return <Badge>Low</Badge>
  return <Badge tone="amber">Med</Badge>
}

export function Modal({
  open,
  onClose,
  title,
  children,
  wide,
}: {
  open: boolean
  onClose: () => void
  title: string
  children: ReactNode
  wide?: boolean
}) {
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/60 p-4 pt-[8vh] backdrop-blur-sm" onMouseDown={onClose}>
      <div
        className={clsx('card w-full bg-panel p-5 shadow-2xl', wide ? 'max-w-3xl' : 'max-w-lg')}
        onMouseDown={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold">{title}</h2>
          <button className="rounded-lg p-1 text-muted hover:bg-card-hover hover:text-zinc-100" onClick={onClose} aria-label="Close">
            <X className="h-5 w-5" />
          </button>
        </div>
        {children}
      </div>
    </div>
  )
}

export function SectionHeader({ icon, title, right }: { icon: ReactNode; title: string; right?: ReactNode }) {
  return (
    <div className="mb-3 flex items-center justify-between">
      <h2 className="flex items-center gap-2.5 text-2xl font-medium tracking-tight">
        <span className="text-accent-soft">{icon}</span>
        {title}
      </h2>
      {right}
    </div>
  )
}

export function Checkbox({ checked, onChange, label }: { checked: boolean; onChange: () => void; label: string }) {
  return (
    <button
      type="button"
      role="checkbox"
      aria-checked={checked}
      aria-label={label}
      onClick={onChange}
      className={clsx(
        'flex h-5 w-5 shrink-0 items-center justify-center rounded-md border transition',
        checked ? 'border-accent bg-accent' : 'border-zinc-600 hover:border-zinc-400',
      )}
    >
      {checked && (
        <svg viewBox="0 0 16 16" className="h-3.5 w-3.5 text-white" fill="none" stroke="currentColor" strokeWidth={2.5}>
          <path d="M3.5 8.5l3 3 6-7" />
        </svg>
      )}
    </button>
  )
}
