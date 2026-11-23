import { GraduationCap } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ErrorBox } from '../components/ui'
import { useAuth } from '../lib/auth'

export default function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const { login, register } = useAuth()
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
      if (mode === 'login') await login(email, password)
      else await register(name, email, password)
      nav('/')
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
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
            <p className="text-sm text-muted">{mode === 'login' ? 'Welcome back' : 'Create your student account'}</p>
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
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              minLength={mode === 'register' ? 8 : undefined}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>
          {!!error && <ErrorBox error={error} />}
          <button className="btn-primary w-full py-2.5" disabled={busy}>
            {mode === 'login' ? 'Log in' : 'Create account'}
          </button>
        </form>
        <p className="mt-5 text-center text-sm text-muted">
          {mode === 'login' ? (
            <>No account? <Link className="text-accent-soft hover:underline" to="/register">Sign up</Link></>
          ) : (
            <>Already have one? <Link className="text-accent-soft hover:underline" to="/login">Log in</Link></>
          )}
        </p>
      </div>
    </div>
  )
}
