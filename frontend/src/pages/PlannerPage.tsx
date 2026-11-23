import clsx from 'clsx'
import { AlertCircle, CalendarDays, ChevronLeft, ChevronRight, ChevronUp, Clock, Inbox, Plus, RotateCcw } from 'lucide-react'
import { useMemo, useState } from 'react'
import { AssignmentFormModal } from '../components/AssignmentForm'
import { Checkbox, Dot, Empty, PageLoader, PriorityBadge } from '../components/ui'
import { DAYS_SHORT, mondayOf, relativeDue, timeOf, ymd } from '../lib/format'
import { useToggleComplete, useUpcoming, useWeek } from '../lib/queries'
import type { AssignmentWithCourse, WeekEvent } from '../lib/types'

const HOUR_PX = 56
const START_HOUR = 7
const END_HOUR = 22

function Group({ icon, title, items, onEdit }: { icon: React.ReactNode; title: string; items: AssignmentWithCourse[]; onEdit: (a: AssignmentWithCourse) => void }) {
  const [open, setOpen] = useState(true)
  const toggle = useToggleComplete()
  if (!items.length) return null
  return (
    <div className="mb-5">
      <button className="mb-2 flex w-full items-center gap-2" onClick={() => setOpen((o) => !o)}>
        {icon}
        <span className="text-[17px]">{title}</span>
        <span className="rounded bg-zinc-800 px-1.5 text-xs text-muted">{items.length}</span>
        <ChevronUp className={clsx('ml-auto h-4 w-4 text-muted transition', !open && 'rotate-180')} />
      </button>
      {open && (
        <div className="divide-y divide-line">
          {items.map((a) => (
            <div key={a.id} className="group flex items-center gap-3 py-3">
              <Checkbox checked={a.completed} label={`Complete ${a.title}`} onChange={() => toggle.mutate({ id: a.id, completed: !a.completed })} />
              <button className="min-w-0 flex-1 text-left" onClick={() => onEdit(a)}>
                <div className={clsx('truncate text-[15px]', a.completed && 'text-dim line-through')}>{a.title}</div>
                <div className="mt-0.5 flex items-center gap-2 text-xs text-muted">
                  <Dot color={a.course_color} className="h-2 w-2" />
                  {a.course_code}
                  <PriorityBadge priority={a.priority} />
                </div>
              </button>
              <span className="flex shrink-0 items-center gap-1 text-xs text-muted">
                <CalendarDays className="h-3.5 w-3.5" /> {relativeDue(a.due_date)}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function WeekGrid({ start, events }: { start: Date; events: WeekEvent[] }) {
  const days = Array.from({ length: 7 }, (_, i) => {
    const d = new Date(start)
    d.setDate(d.getDate() + i)
    return d
  })
  const todayStr = ymd(new Date())
  const now = new Date()
  const nowTop = (now.getHours() + now.getMinutes() / 60 - START_HOUR) * HOUR_PX
  const byDay = (d: Date) => events.filter((e) => ymd(new Date(e.start)) === ymd(d))

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="grid grid-cols-[64px_repeat(7,1fr)] border-b border-line">
        <div />
        {days.map((d, i) => {
          const isToday = ymd(d) === todayStr
          return (
            <div key={i} className="py-3 text-center text-[15px] text-zinc-300">
              {DAYS_SHORT[i]}{' '}
              <span className={clsx('ml-1 rounded-md px-1.5 py-0.5', isToday && 'bg-accent/30 text-accent-soft')}>{d.getDate()}</span>
            </div>
          )
        })}
      </div>
      <div className="relative flex-1 overflow-y-auto">
        <div className="relative grid grid-cols-[64px_repeat(7,1fr)]" style={{ height: (END_HOUR - START_HOUR) * HOUR_PX }}>
          <div className="relative">
            {Array.from({ length: END_HOUR - START_HOUR }, (_, i) => (
              <div key={i} className="absolute right-2 -translate-y-2 text-xs text-muted" style={{ top: i * HOUR_PX }}>
                {String(START_HOUR + i).padStart(2, '0')}:00
              </div>
            ))}
          </div>
          {days.map((d, di) => (
            <div key={di} className="relative border-l border-line">
              {Array.from({ length: END_HOUR - START_HOUR }, (_, i) => (
                <div key={i} className="absolute inset-x-0 border-t border-line/60" style={{ top: i * HOUR_PX }} />
              ))}
              {byDay(d).map((e, i) => {
                const s = new Date(e.start)
                const en = new Date(e.end)
                const top = Math.max(0, (s.getHours() + s.getMinutes() / 60 - START_HOUR) * HOUR_PX)
                const height = Math.max(26, ((en.getTime() - s.getTime()) / 3600000) * HOUR_PX - 3)
                return (
                  <div
                    key={i}
                    className={clsx(
                      'absolute inset-x-1 overflow-hidden rounded-lg px-2 py-1 text-xs',
                      e.kind === 'due' && 'border border-dashed',
                      e.completed && 'opacity-50',
                    )}
                    style={{
                      top,
                      height,
                      backgroundColor: e.kind === 'class' ? `${e.course_color}33` : 'transparent',
                      borderColor: e.course_color,
                      borderLeft: `3px solid ${e.course_color}`,
                    }}
                    title={`${e.title}${e.location ? ` · ${e.location}` : ''}`}
                  >
                    <div className="truncate font-medium text-zinc-100">{e.kind === 'due' ? `Due: ${e.title}` : e.title}</div>
                    <div className="truncate text-zinc-400">
                      {e.kind === 'due' ? timeOf(e.end) : `${timeOf(e.start)}${e.location ? ` · ${e.location}` : ''}`}
                    </div>
                  </div>
                )
              })}
            </div>
          ))}
          {days.some((d) => ymd(d) === todayStr) && nowTop > 0 && nowTop < (END_HOUR - START_HOUR) * HOUR_PX && (
            <div className="pointer-events-none absolute right-0 left-[64px] border-t border-dashed border-zinc-400/70" style={{ top: nowTop }}>
              <span className="absolute -top-2.5 -left-14 rounded bg-bg px-1 text-[11px] text-zinc-200">
                {now.getHours().toString().padStart(2, '0')}:{now.getMinutes().toString().padStart(2, '0')}
              </span>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

export default function PlannerPage() {
  const upcoming = useUpcoming()
  const [weekStart, setWeekStart] = useState(() => mondayOf())
  const week = useWeek(ymd(weekStart))
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<AssignmentWithCourse | undefined>()

  const groups = useMemo(() => {
    const items = upcoming.data ?? []
    const now = new Date()
    const endToday = new Date()
    endToday.setHours(23, 59, 59, 999)
    return {
      overdue: items.filter((a) => a.due_date && new Date(a.due_date) < now),
      today: items.filter((a) => a.due_date && new Date(a.due_date) >= now && new Date(a.due_date) <= endToday),
      later: items.filter((a) => a.due_date && new Date(a.due_date) > endToday),
      none: items.filter((a) => !a.due_date),
    }
  }, [upcoming.data])

  const shift = (days: number) => {
    const d = new Date(weekStart)
    d.setDate(d.getDate() + days)
    setWeekStart(d)
  }
  const end = new Date(weekStart)
  end.setDate(end.getDate() + 6)
  const rangeLabel = `${weekStart.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })} — ${end.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}`

  return (
    <div className="flex h-full gap-4 p-4">
      <section className="card flex w-[420px] shrink-0 flex-col p-5">
        <div className="mb-5 flex items-center justify-between">
          <h1 className="text-2xl">To-Do</h1>
          <button className="btn rounded-full border border-accent text-zinc-100 hover:bg-accent/20" onClick={() => setCreating(true)}>
            <Plus className="h-4 w-4" /> Create
          </button>
        </div>
        <div className="flex-1 overflow-y-auto pr-1">
          {upcoming.isLoading ? (
            <PageLoader />
          ) : upcoming.data?.length ? (
            <>
              <Group icon={<AlertCircle className="h-5 w-5 text-red-400" />} title="Overdue" items={groups.overdue} onEdit={setEditing} />
              <Group icon={<Clock className="h-5 w-5" />} title="Today" items={groups.today} onEdit={setEditing} />
              <Group icon={<CalendarDays className="h-5 w-5 text-accent-soft" />} title="Upcoming" items={groups.later} onEdit={setEditing} />
              <Group icon={<Inbox className="h-5 w-5 text-muted" />} title="No date" items={groups.none} onEdit={setEditing} />
            </>
          ) : (
            <Empty title="Nothing to do">Create an assignment or import a syllabus.</Empty>
          )}
        </div>
      </section>

      <section className="card flex min-w-0 flex-1 flex-col overflow-hidden">
        <div className="flex flex-wrap items-center gap-3 border-b border-line p-4">
          <button className="btn-ghost rounded-full" onClick={() => setWeekStart(mondayOf())}>
            <RotateCcw className="h-4 w-4" /> Today
          </button>
          <button className="btn-ghost h-9 w-9 rounded-full p-0" onClick={() => shift(-7)} aria-label="Previous week">
            <ChevronLeft className="h-4 w-4" />
          </button>
          <button className="btn-ghost h-9 w-9 rounded-full p-0" onClick={() => shift(7)} aria-label="Next week">
            <ChevronRight className="h-4 w-4" />
          </button>
          <div className="ml-2 flex items-center gap-2 text-xl">
            <CalendarDays className="h-5 w-5" /> {rangeLabel}
          </div>
          <div className="ml-auto flex items-center gap-4 text-xs text-muted">
            <span className="flex items-center gap-1.5"><span className="h-3 w-3 rounded bg-accent/40" /> Class</span>
            <span className="flex items-center gap-1.5"><span className="h-3 w-3 rounded border border-dashed border-zinc-400" /> Due</span>
          </div>
        </div>
        {week.isLoading ? <PageLoader /> : <WeekGrid start={weekStart} events={week.data ?? []} />}
      </section>

      <AssignmentFormModal open={creating} onClose={() => setCreating(false)} />
      <AssignmentFormModal open={!!editing} onClose={() => setEditing(undefined)} assignment={editing} courseId={editing?.course_id} />
    </div>
  )
}
