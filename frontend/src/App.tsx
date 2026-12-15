import { useEffect, useState, type FormEvent } from "react";
import { Admin } from "./Admin";
import { api, errorText, session, type User } from "./api";
import { Desk } from "./Desk";

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(session.exists());
  const [view, setView] = useState<"desk" | "admin">("desk");

  useEffect(() => {
    session.onExpired(() => setUser(null));
    if (session.exists()) {
      api
        .me()
        .then(setUser)
        .catch(() => {})
        .finally(() => setLoading(false));
    }
  }, []);

  if (loading) return <p className="splash">Carregando…</p>;
  if (!user) return <Login onLogin={setUser} />;

  return (
    <div className="app">
      <header className="topbar">
        <strong>Telecom AI Copilot</strong>
        {user.role === "admin" && (
          <nav>
            <button aria-current={view === "desk"} onClick={() => setView("desk")}>
              Atendimento
            </button>
            <button aria-current={view === "admin"} onClick={() => setView("admin")}>
              Administração
            </button>
          </nav>
        )}
        <span className="who">{user.name}</span>
        <button
          className="link"
          onClick={() => {
            session.clear();
            setUser(null);
            setView("desk");
          }}
        >
          Sair
        </button>
      </header>
      {view === "admin" ? <Admin /> : <Desk />}
    </div>
  );
}

function Login({ onLogin }: { onLogin: (user: User) => void }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await api.login(String(form.get("email")), String(form.get("password")));
      onLogin(await api.me());
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  return (
    <main className="login">
      <form onSubmit={submit}>
        <h1>Telecom AI Copilot</h1>
        <p>Diagnóstico de suporte com a fonte de cada resposta.</p>
        <label>
          E-mail
          <input name="email" type="email" autoComplete="username" required autoFocus />
        </label>
        <label>
          Senha
          <input name="password" type="password" autoComplete="current-password" required />
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={busy}>
          {busy ? "Entrando…" : "Entrar"}
        </button>
      </form>
    </main>
  );
}
