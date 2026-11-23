import { GraduationCap, Sparkles } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ErrorBox } from '../components/ui'
import { useAuth } from '../lib/auth'

export const DEMO_ENABLED = import.meta.env.VITE_DEMO_ENABLED === 'true'

export default function AuthPage({ mode }: { mode: 'login' | 'register' | 'demo' }) {
  const { login, register, startDemo } = useAuth()
  const nav = useNavigate()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      if (mode !== 'register') await login(email, password)
      else await register(name, email, password)
      nav('/')
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  const demo = async () => {
    setBusy(true)
    setError(null)
    try {
      await startDemo()
      nav('/')
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  // /demo starts a sandbox straight away (the link used from the portfolio).
  const started = useRef(false)
  useEffect(() => {
    if (mode === 'demo' && DEMO_ENABLED && !started.current) {
      started.current = true
      void demo()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode])

  if (mode === 'demo' && busy) {
    return (
      <div className="flex min-h-full flex-col items-center justify-center gap-3 p-6 text-center">
        <span className="h-8 w-8 animate-spin rounded-full border-2 border-accent border-t-transparent" />
        <p className="text-sm text-muted">Setting up your demo semester…</p>
      </div>
    )
  }

  return (
    <div className="flex min-h-full items-center justify-center p-6">
      <div className="pointer-events-none fixed inset-0 bg-[radial-gradient(ellipse_at_top,#6d5ef522,transparent_60%)]" />
      <div className="card relative w-full max-w-sm bg-panel p-7">
        <div className="mb-6 flex flex-col items-center gap-3 text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-accent shadow-[0_0_30px_#6d5ef580]">
            <GraduationCap className="h-7 w-7 text-white" />
          </span>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">CampusPilot</h1>
            <p className="text-sm text-muted">{mode !== 'register' ? 'Welcome back' : 'Create your student account'}</p>
          </div>
        </div>
        <form onSubmit={submit} className="space-y-3">
          {mode === 'register' && (
            <div>
              <label className="label" htmlFor="name">Name</label>
              <input id="name" className="input" value={name} onChange={(e) => setName(e.target.value)} required />
            </div>
          )}
          <div>
            <label className="label" htmlFor="email">Email</label>
            <input id="email" className="input" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div>
            <label className="label" htmlFor="password">Password</label>
            <input
              id="password"
              className="input"
              type="password"
              autoComplete={mode !== 'register' ? 'current-password' : 'new-password'}
              minLength={mode === 'register' ? 8 : undefined}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>
          {!!error && <ErrorBox error={error} />}
          <button className="btn-primary w-full py-2.5" disabled={busy}>
            {mode !== 'register' ? 'Log in' : 'Create account'}
          </button>
        </form>
        {DEMO_ENABLED && (
          <div className="mt-4">
            <div className="mb-4 flex items-center gap-3 text-xs text-dim">
              <span className="h-px flex-1 bg-line" />or<span className="h-px flex-1 bg-line" />
            </div>
            <button type="button" className="btn-ghost w-full py-2.5" onClick={demo} disabled={busy}>
              <Sparkles className="h-4 w-4" />
              Try the demo — no sign-up
            </button>
            <p className="mt-2 text-center text-xs text-dim">A private sample semester, deleted after 24 hours.</p>
          </div>
        )}
        <p className="mt-5 text-center text-sm text-muted">
          {mode !== 'register' ? (
            <>No account? <Link className="text-accent-soft hover:underline" to="/register">Sign up</Link></>
          ) : (
            <>Already have one? <Link className="text-accent-soft hover:underline" to="/login">Log in</Link></>
          )}
        </p>
      </div>
    </div>
  )
}
