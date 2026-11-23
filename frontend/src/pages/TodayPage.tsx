import clsx from 'clsx'
import {
  AlertTriangle,
  ArrowRight,
  BookMarked,
  CalendarClock,
  ChevronDown,
  Clock,
  ListChecks,
  PlayCircle,
  Sparkles,
  SquareCheck,
  Timer,
} from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Checkbox, CourseChip, Dot, Empty, ErrorBox, PageLoader, SectionHeader } from '../components/ui'
import { greeting, longDate, relativeDue, timeOf } from '../lib/format'
import { useAuth } from '../lib/auth'
import { useCourses, useDecks, useToday, useToggleComplete } from '../lib/queries'
import type { AssignmentWithCourse, Course } from '../lib/types'

function Collapsible({
  icon,
  iconBg,
  title,
  meta,
  sub,
  children,
  defaultOpen = false,
}: {
  icon: ReactNode
  iconBg: string
  title: string
  meta?: ReactNode
  sub?: ReactNode
  children?: ReactNode
  defaultOpen?: boolean
}) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="card overflow-hidden">
      <button className="flex w-full items-center gap-3 p-4 text-left" onClick={() => setOpen((o) => !o)} disabled={!children}>
        <span className={clsx('flex h-9 w-9 shrink-0 items-center justify-center rounded-lg', iconBg)}>{icon}</span>
        <span className="min-w-0 flex-1">
          <span className="flex items-baseline gap-2">
            <span className="text-lg font-semibold">{title}</span>
            {meta && <span className="text-sm text-muted">{meta}</span>}
          </span>
          {sub && <span className="block truncate text-sm text-zinc-300">{sub}</span>}
        </span>
        {children && <ChevronDown className={clsx('h-5 w-5 text-muted transition', open && 'rotate-180')} />}
      </button>
      {open && children && <div className="border-t border-line px-4 py-3">{children}</div>}
    </div>
  )
}

function TaskRow({ a }: { a: AssignmentWithCourse }) {
  const toggle = useToggleComplete()
  const overdue = a.due_date && new Date(a.due_date) < new Date()
  return (
    <div className="flex items-center gap-3 py-1.5">
      <Checkbox checked={a.completed} label={`Complete ${a.title}`} onChange={() => toggle.mutate({ id: a.id, completed: !a.completed })} />
      <Dot color={a.course_color} />
      <div className="min-w-0 flex-1">
        <div className={clsx('truncate text-sm', a.completed && 'text-dim line-through')}>{a.title}</div>
      </div>
      <span className={clsx('shrink-0 text-xs', overdue ? 'text-red-400' : 'text-muted')}>{relativeDue(a.due_date)}</span>
    </div>
  )
}

function CourseCard({ c, today }: { c: Course; today: boolean }) {
  return (
    <Link
      to={`/courses/${c.id}`}
      className="card group relative block overflow-hidden p-4 transition hover:-translate-y-0.5 hover:bg-card-hover"
    >
      <div className="pointer-events-none absolute -top-10 -left-10 h-32 w-32 rounded-full opacity-25 blur-3xl" style={{ backgroundColor: c.color }} />
      <div className="relative flex items-start justify-between gap-2">
        <CourseChip code={c.code} color={c.color} />
        <div className="flex items-center gap-1.5 text-[11px] text-muted">
          {c.credits != null && <span className="rounded bg-zinc-800 px-1.5 py-0.5">{c.credits} cr</span>}
          {today && (
            <span className="flex items-center gap-1 rounded bg-red-950/50 px-1.5 py-0.5 font-semibold text-red-300">
              <span className="h-1.5 w-1.5 rounded-full bg-red-400" /> TODAY
            </span>
          )}
        </div>
      </div>
      <div className="relative mt-3 font-medium">{c.name}</div>
      {c.instructor && <div className="relative mt-1 text-sm text-muted">{c.instructor}</div>}
      <div className="relative mt-4 inline-flex items-center gap-1.5 rounded-md bg-zinc-800/80 px-2 py-1 text-xs" style={{ color: c.color }}>
        <ListChecks className="h-3.5 w-3.5" /> {c.open_assignments}
      </div>
    </Link>
  )
}

function ForYouCard({ tag, tagColor, icon, title, children, right }: { tag: string; tagColor: string; icon: ReactNode; title: string; children?: ReactNode; right?: ReactNode }) {
  return (
    <div className="card p-4">
      <div className="mb-2 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <span className="text-accent-soft">{icon}</span>
          <span className="rounded-md px-2.5 py-1 text-[11px] font-bold tracking-wider text-white" style={{ backgroundColor: tagColor }}>
            {tag}
          </span>
        </div>
        {right}
      </div>
      <div className="text-xl font-medium">{title}</div>
      {children && <div className="mt-1 text-sm text-zinc-300">{children}</div>}
    </div>
  )
}

function minutesUntil(iso: string) {
  const m = Math.round((new Date(iso).getTime() - Date.now()) / 60000)
  if (m <= 0) return 'now'
  if (m < 60) return `${m}m left`
  return `${Math.floor(m / 60)}h ${m % 60 ? `${m % 60}m ` : ''}left`
}

export default function TodayPage() {
  const { user } = useAuth()
  const today = useToday()
  const courses = useCourses()
  const decks = useDecks()

  if (today.isLoading || courses.isLoading) return <PageLoader />
  if (today.error) return <div className="p-8"><ErrorBox error={today.error} /></div>
  const t = today.data!
  const cs = courses.data ?? []
  const todayCourseIds = new Set(t.schedule.map((s) => s.course_id))
  const remaining = t.schedule.filter((s) => s.status !== 'past')
  const tasks = [...t.overdue, ...t.due_today]
  const dueCards = (decks.data ?? []).reduce((n, d) => n + d.due_count, 0)
  const nextDue = t.due_today[0] ?? t.upcoming[0]

  const summary = [
    `${t.schedule.length} class${t.schedule.length === 1 ? '' : 'es'}`,
    `${t.due_today.length} due today`,
    t.overdue.length ? `${t.overdue.length} overdue` : null,
  ].filter(Boolean)

  return (
    <div className="mx-auto max-w-[1500px] px-8 py-8">
      <div className="mb-8 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-5xl font-medium tracking-tight">{greeting()}{user ? `, ${user.name.split(' ')[0]}` : ''}</h1>
          <p className="mt-1 text-lg text-zinc-300">{longDate()}</p>
        </div>
        <div className="card flex items-center gap-2 rounded-full px-4 py-2 text-[15px]">
          <span className={clsx('h-2.5 w-2.5 rounded-full', t.overdue.length ? 'bg-amber-400' : 'bg-emerald-400')} />
          {summary.join(', ')}
        </div>
      </div>

      <div className="grid gap-8 xl:grid-cols-[1fr_1.25fr_1fr]">
        {/* Happening */}
        <section>
          <SectionHeader icon={<Clock className="h-5 w-5" />} title="Happening" />
          <div className="space-y-3">
            <div className="card p-4">
              <div className="mb-2 flex items-center gap-2.5">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-950/60">
                  <PlayCircle className="h-5 w-5 text-emerald-400" />
                </span>
                <span className="text-lg font-semibold">Up Next</span>
              </div>
              {t.next_class ? (
                <>
                  <div className="text-lg font-semibold">
                    {t.next_class.course_code} - {t.next_class.course_name}
                  </div>
                  <div className="mt-1 flex items-center gap-2 text-sm text-zinc-300">
                    <Clock className="h-4 w-4" /> {timeOf(t.next_class.start)}
                    {t.next_class.location && <span className="text-muted">· {t.next_class.location}</span>}
                  </div>
                </>
              ) : nextDue ? (
                <>
                  <div className="text-lg font-semibold">{nextDue.title}</div>
                  <div className="mt-1 text-sm text-zinc-300">
                    {nextDue.course_code} · due {relativeDue(nextDue.due_date)}
                  </div>
                </>
              ) : (
                <div className="text-sm text-muted">Nothing scheduled — enjoy the free time.</div>
              )}
            </div>

            <Collapsible
              icon={<CalendarClock className="h-5 w-5 text-amber-400" />}
              iconBg="bg-amber-950/50"
              title="Schedule"
              meta={`${remaining.length} remaining`}
              sub={
                remaining[0] ? (
                  <span className="flex items-center gap-2">
                    <span className="h-4 w-0.5 rounded bg-accent" />
                    {timeOf(remaining[0].start)} {remaining[0].course_code} {remaining[0].kind}
                    {remaining[0].status === 'now' && <span className="rounded bg-emerald-950 px-1.5 text-[10px] font-bold text-emerald-300">NOW</span>}
                  </span>
                ) : (
                  'No more classes today'
                )
              }
            >
              {t.schedule.length ? (
                <div className="space-y-2">
                  {t.schedule.map((s) => (
                    <div key={s.meeting_id} className={clsx('flex items-center gap-3 text-sm', s.status === 'past' && 'opacity-50')}>
                      <span className="w-20 shrink-0 text-muted">{timeOf(s.start)}</span>
                      <Dot color={s.course_color} />
                      <span className="flex-1 truncate">
                        {s.course_code} {s.kind}
                      </span>
                      <span className="text-xs text-muted">{s.location}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-sm text-muted">No classes today. Add meeting times on a course page.</div>
              )}
            </Collapsible>

            <Collapsible
              icon={<SquareCheck className="h-5 w-5 text-red-400" />}
              iconBg="bg-red-950/50"
              title="Tasks"
              meta={`${tasks.length} pending`}
              sub={tasks[0]?.title ?? 'All clear for today'}
              defaultOpen={tasks.length > 0}
            >
              {tasks.length ? tasks.map((a) => <TaskRow key={a.id} a={a} />) : <div className="text-sm text-muted">No tasks due today.</div>}
              <Link to="/planner" className="mt-2 inline-flex items-center gap-1 text-xs text-accent-soft hover:underline">
                Open planner <ArrowRight className="h-3 w-3" />
              </Link>
            </Collapsible>

            {t.term && (
              <Collapsible
                icon={<BookMarked className="h-5 w-5 text-indigo-400" />}
                iconBg="bg-indigo-950/50"
                title={t.term.semester}
                sub={
                  <span className="flex items-center gap-3">
                    <span className="h-1.5 w-20 overflow-hidden rounded bg-zinc-800">
                      <span className="block h-full bg-accent" style={{ width: `${(t.term.week / t.term.total_weeks) * 100}%` }} />
                    </span>
                    Week {t.term.week}/{t.term.total_weeks}
                  </span>
                }
              />
            )}
          </div>
        </section>

        {/* Courses */}
        <section>
          <SectionHeader icon={<BookMarked className="h-5 w-5" />} title="Courses" />
          {cs.length ? (
            <div className="grid gap-3 sm:grid-cols-2">
              {cs.map((c) => (
                <CourseCard key={c.id} c={c} today={todayCourseIds.has(c.id)} />
              ))}
            </div>
          ) : (
            <Empty title="No courses yet">Add your first course from the sidebar “+”.</Empty>
          )}
        </section>

        {/* For You */}
        <section>
          <SectionHeader icon={<Sparkles className="h-5 w-5" />} title="For You" />
          <div className="space-y-3">
            {t.next_class && (
              <ForYouCard
                tag="NEXT CLASS"
                tagColor="#0891b2"
                icon={<ArrowRight className="h-5 w-5" />}
                title={`${t.next_class.course_code} - ${t.next_class.course_name}`}
                right={
                  <span className="flex items-center gap-1 text-xs text-muted">
                    <Timer className="h-3.5 w-3.5" /> {minutesUntil(t.next_class.start)}
                  </span>
                }
              >
                {t.next_class.location ?? t.next_class.kind}
              </ForYouCard>
            )}
            {t.overdue.length > 0 && (
              <ForYouCard tag="CATCH UP" tagColor="#dc2626" icon={<AlertTriangle className="h-5 w-5" />} title={`${t.overdue.length} overdue assignment${t.overdue.length > 1 ? 's' : ''}`}>
                Oldest: {t.overdue[0].title} ({t.overdue[0].course_code})
              </ForYouCard>
            )}
            {t.upcoming.length > 0 && (
              <ForYouCard tag="COMING UP" tagColor="#d97706" icon={<CalendarClock className="h-5 w-5" />} title="Next 7 days">
                <div className="mt-1 space-y-1">
                  {t.upcoming.slice(0, 4).map((a) => (
                    <div key={a.id} className="flex items-center gap-2">
                      <Dot color={a.course_color} />
                      <span className="flex-1 truncate">{a.title}</span>
                      <span className="text-xs text-muted">{relativeDue(a.due_date)}</span>
                    </div>
                  ))}
                </div>
              </ForYouCard>
            )}
            {dueCards > 0 && (
              <ForYouCard tag="REVIEW" tagColor="#16a34a" icon={<BookMarked className="h-5 w-5" />} title={`${dueCards} flashcard${dueCards > 1 ? 's' : ''} due`}>
                <Link to="/study" className="text-accent-soft hover:underline">
                  Start a review session →
                </Link>
              </ForYouCard>
            )}
            <ForYouCard tag="ASSISTANT" tagColor="#6d5ef5" icon={<Sparkles className="h-5 w-5" />} title="Ask about your notes">
              Upload lecture notes or a syllabus, then ask questions with cited answers.{' '}
              <Link to="/chat" className="text-accent-soft hover:underline">
                Open assistant →
              </Link>
            </ForYouCard>
          </div>
        </section>
      </div>
    </div>
  )
}
