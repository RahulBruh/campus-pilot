import { BookOpen, ListChecks, MapPin, Plus } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { CourseFormModal } from '../components/CourseForm'
import { CourseChip, Empty, ErrorBox, PageLoader } from '../components/ui'
import { DAYS_SHORT, clockTime } from '../lib/format'
import { useCourses } from '../lib/queries'

export default function CoursesPage() {
  const courses = useCourses()
  const [creating, setCreating] = useState(false)

  return (
    <div className="mx-auto max-w-6xl px-8 py-8">
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-3xl font-medium tracking-tight">Courses</h1>
        <button className="btn-primary" onClick={() => setCreating(true)}>
          <Plus className="h-4 w-4" /> New course
        </button>
      </div>
      {courses.isLoading ? (
        <PageLoader />
      ) : courses.error ? (
        <ErrorBox error={courses.error} />
      ) : courses.data?.length ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {courses.data.map((c) => (
            <Link key={c.id} to={`/courses/${c.id}`} className="card relative overflow-hidden p-5 transition hover:bg-card-hover">
              <div className="pointer-events-none absolute -top-12 -right-12 h-36 w-36 rounded-full opacity-20 blur-3xl" style={{ backgroundColor: c.color }} />
              <div className="flex items-center justify-between">
                <CourseChip code={c.code} color={c.color} />
                <span className="text-xs text-muted">{c.semester}</span>
              </div>
              <div className="mt-3 text-lg font-medium">{c.name}</div>
              <div className="text-sm text-muted">{c.instructor ?? 'No instructor set'}</div>
              <div className="mt-4 space-y-1 text-xs text-zinc-400">
                {c.meetings.slice(0, 3).map((m) => (
                  <div key={m.id} className="flex items-center gap-2">
                    <span className="w-8 font-medium text-zinc-300">{DAYS_SHORT[m.day_of_week]}</span>
                    {clockTime(m.start_time)}–{clockTime(m.end_time)}
                    {m.location && (
                      <span className="flex items-center gap-1 text-muted">
                        <MapPin className="h-3 w-3" /> {m.location}
                      </span>
                    )}
                  </div>
                ))}
              </div>
              <div className="mt-4 flex items-center gap-1.5 text-sm" style={{ color: c.color }}>
                <ListChecks className="h-4 w-4" /> {c.open_assignments} open
              </div>
            </Link>
          ))}
        </div>
      ) : (
        <Empty icon={<BookOpen className="h-8 w-8" />} title="No courses yet">
          Create a course, then add assignments or import a syllabus.
        </Empty>
      )}
      <CourseFormModal open={creating} onClose={() => setCreating(false)} />
    </div>
  )
}
