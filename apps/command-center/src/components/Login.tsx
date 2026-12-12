import { useState, type FormEvent } from 'react';
import { ApiError } from '../data/api';
import { useApp } from '../state/store';

/** Staff sign-in for live mode. Citizens and responders use the mobile app instead. */
export function Login() {
  const { login, startDemo } = useApp();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email.trim(), password);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'sign-in failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="gate">
      <form className="gate-card" onSubmit={submit} data-testid="login">
        <div>
          <h1>DISASTER OS</h1>
          <div className="muted" style={{ fontSize: 12 }}>
            Command centre sign-in · the API is online
          </div>
        </div>
        <label>
          Email
          <input
            type="email"
            autoComplete="username"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            autoFocus
          />
        </label>
        <label>
          Password
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>
        {error && (
          <div className="err" role="alert">
            {error}
          </div>
        )}
        <button className="btn primary" type="submit" disabled={busy} style={{ padding: 10 }}>
          {busy ? 'Signing in…' : 'Sign in'}
        </button>
        <button
          className="btn"
          type="button"
          onClick={() => startDemo('Running on LOCAL DEMO DATA (not connected to the API)')}
        >
          Use local demo data instead
        </button>
        {import.meta.env.DEV && (
          <div className="hint">
            Development build: the seeded demo accounts are listed in scripts/seed_demo.py
            (command@demo.local).
          </div>
        )}
      </form>
    </div>
  );
}
