import clsx from 'clsx'
import { BookOpen, CalendarDays, FolderOpen, GraduationCap, Home, Layers, LogOut, MessageSquare, PanelLeft, Plus } from 'lucide-react'
import { useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../lib/auth'
import { useCourses } from '../lib/queries'
import { CourseFormModal } from './CourseForm'
import { Dot } from './ui'

const NAV = [
  { to: '/', label: 'Today', icon: Home, end: true },
  { to: '/planner', label: 'Planner', icon: CalendarDays },
  { to: '/courses', label: 'Courses', icon: BookOpen },
  { to: '/library', label: 'Library', icon: FolderOpen },
  { to: '/study', label: 'Study', icon: Layers },
  { to: '/chat', label: 'Assistant', icon: MessageSquare },
]

export default function Layout() {
  const { user, logout } = useAuth()
  const courses = useCourses()
  const [collapsed, setCollapsed] = useState(false)
  const [newCourse, setNewCourse] = useState(false)
  const nav = useNavigate()
  const loc = useLocation()

  return (
    <div className="flex h-full">
      <aside
        className={clsx(
          'flex shrink-0 flex-col border-r border-line bg-panel transition-all duration-200',
          collapsed ? 'w-[68px]' : 'w-64',
        )}
      >
        <div className="flex items-center justify-between px-4 pt-4 pb-5">
          {!collapsed && (
            <Link to="/" className="flex items-center gap-2 font-semibold tracking-tight">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent">
                <GraduationCap className="h-5 w-5 text-white" />
              </span>
              CampusPilot
            </Link>
          )}
          <button
            className="rounded-lg p-1.5 text-muted hover:bg-card-hover hover:text-zinc-100"
            onClick={() => setCollapsed((c) => !c)}
            aria-label="Toggle sidebar"
          >
            <PanelLeft className="h-5 w-5" />
          </button>
        </div>

        {!collapsed && <div className="section-title px-5 pb-2">Navigation</div>}
        <nav className="flex flex-col gap-1 px-3">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              title={label}
              className={({ isActive }) =>
                clsx(
                  'flex items-center gap-3 rounded-xl px-3 py-2.5 text-[15px] transition',
                  isActive ? 'bg-accent text-white shadow-[0_0_24px_#6d5ef555]' : 'text-zinc-300 hover:bg-card-hover',
                )
              }
            >
              <Icon className="h-[18px] w-[18px] shrink-0" />
              {!collapsed && label}
            </NavLink>
          ))}
        </nav>

        {!collapsed && (
          <>
            <div className="mt-8 flex items-center justify-between px-5 pb-2">
              <span className="section-title">Courses</span>
              <button className="text-muted hover:text-zinc-100" onClick={() => setNewCourse(true)} aria-label="Add course">
                <Plus className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 space-y-0.5 overflow-y-auto px-3">
              {courses.data?.map((c) => {
                const active = loc.pathname === `/courses/${c.id}`
                return (
                  <button
                    key={c.id}
                    onClick={() => nav(`/courses/${c.id}`)}
                    className={clsx(
                      'flex w-full items-start gap-3 rounded-xl px-3 py-2 text-left transition',
                      active ? 'bg-card-hover' : 'hover:bg-card',
                    )}
                  >
                    <Dot color={c.color} className="mt-1.5" />
                    <span className="min-w-0">
                      <span className="block text-sm font-medium">{c.code}</span>
                      <span className="block truncate text-xs text-muted">{c.name}</span>
                    </span>
                  </button>
                )
              })}
              {courses.data?.length === 0 && <div className="px-3 text-sm text-dim">No courses yet</div>}
            </div>
          </>
        )}
        {collapsed && <div className="flex-1" />}

        <div className="border-t border-line p-3">
          <div className={clsx('flex items-center gap-3', collapsed && 'justify-center')}>
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-zinc-700 text-sm font-semibold">
              {user?.name.slice(0, 1).toUpperCase()}
            </div>
            {!collapsed && (
              <div className="min-w-0 flex-1">
                <div className="truncate text-sm font-medium">{user?.name}</div>
                <div className="truncate text-xs text-muted">{user?.is_demo ? "Demo account · deleted after 24h" : user?.email}</div>
              </div>
            )}
            {!collapsed && (
              <button className="rounded-lg p-1.5 text-muted hover:bg-card-hover hover:text-zinc-100" onClick={logout} title="Log out" aria-label="Log out">
                <LogOut className="h-4 w-4" />
              </button>
            )}
          </div>
        </div>
      </aside>

      <main className="min-w-0 flex-1 overflow-y-auto">
        <Outlet />
      </main>

      {loc.pathname !== '/chat' && (
        <button
          onClick={() => nav('/chat')}
          className="fixed right-6 bottom-6 flex h-14 w-14 items-center justify-center rounded-full bg-accent shadow-[0_8px_30px_#6d5ef580] transition hover:scale-105"
          aria-label="Open assistant"
        >
          <MessageSquare className="h-6 w-6 text-white" />
        </button>
      )}

      <CourseFormModal open={newCourse} onClose={() => setNewCourse(false)} />
    </div>
  )
}
