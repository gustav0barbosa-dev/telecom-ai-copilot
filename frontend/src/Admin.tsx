import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, errorText, type Doc, type Metrics } from "./api";

const percent = (v: number | null) => (v === null ? "–" : `${Math.round(v * 100)}%`);
const number = (v: number) => v.toLocaleString("pt-BR");

export function Admin() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [documents, setDocuments] = useState<Doc[]>([]);
  const [notice, setNotice] = useState<{ text: string; failed: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const file = useRef<HTMLInputElement>(null);

  const load = async () => {
    const [m, d] = await Promise.all([api.metrics(), api.documents()]);
    setMetrics(m);
    setDocuments(d);
  };
  useEffect(() => {
    load().catch((e) => setNotice({ text: errorText(e), failed: true }));
  }, []);

  async function run(action: () => Promise<string>) {
    setBusy(true);
    setNotice(null);
    try {
      const text = await action();
      await load();
      setNotice({ text, failed: false });
      return true;
    } catch (e) {
      setNotice({ text: errorText(e), failed: true });
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function createUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form)) as Parameters<typeof api.createUser>[0];
    const done = await run(async () => `${(await api.createUser(data)).name} já pode entrar.`);
    if (done) form.reset();
  }

  const busiest = Math.max(1, ...Object.values(metrics?.by_category ?? {}));

  return (
    <main className="admin">
      {notice && (
        <p className={notice.failed ? "error" : "success"} role="status">
          {notice.text}
        </p>
      )}

      <section>
        <h2>Uso</h2>
        {metrics && (
          <>
            <dl className="figures">
              <Figure label="Perguntas" value={number(metrics.questions)} />
              <Figure label="Respondidas com fonte" value={percent(metrics.answered_rate)} />
              <Figure
                label={`Avaliadas como úteis (${metrics.feedback_count})`}
                value={percent(metrics.useful_rate)}
              />
              <Figure
                label="Tempo mediano"
                value={metrics.latency_p50_ms === null ? "–" : `${number(metrics.latency_p50_ms)} ms`}
              />
              <Figure
                label="Tempo, 95% até"
                value={metrics.latency_p95_ms === null ? "–" : `${number(metrics.latency_p95_ms)} ms`}
              />
              <Figure label="Tokens" value={number(metrics.tokens)} />
              <Figure label="Custo estimado" value={metrics.cost.toFixed(4).replace(".", ",")} />
            </dl>
            {Object.keys(metrics.by_category).length > 0 && (
              <ul className="bars">
                {Object.entries(metrics.by_category).map(([label, count]) => (
                  <li key={label}>
                    <span>{label}</span>
                    <i style={{ width: `${(count / busiest) * 100}%` }} />
                    <b>{count}</b>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </section>

      <section>
        <h2>Base de conhecimento</h2>
        <form
          className="row"
          onSubmit={async (e) => {
            e.preventDefault();
            const chosen = file.current?.files?.[0];
            if (!chosen) return;
            const done = await run(async () => {
              const d = await api.uploadDocument(chosen);
              return `“${d.title}” entrou na base com ${d.chunks} fragmento(s).`;
            });
            if (done && file.current) file.current.value = "";
          }}
        >
          <input
            ref={file}
            type="file"
            accept=".pdf,.docx,.txt,.md"
            aria-label="Documento"
            required
          />
          <button className="primary" disabled={busy}>
            {busy ? "Processando…" : "Adicionar documento"}
          </button>
        </form>
        <table>
          <thead>
            <tr>
              <th>Documento</th>
              <th>Arquivo</th>
              <th className="num">Fragmentos</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {documents.map((d) => (
              <tr key={d.id}>
                <td>{d.title}</td>
                <td className="file">{d.source}</td>
                <td className="num">{d.chunks}</td>
                <td className="num">
                  <button
                    className="link"
                    disabled={busy}
                    aria-label={`Remover ${d.title}`}
                    onClick={() => {
                      if (!confirm(`Remover “${d.title}” da base?`)) return;
                      void run(async () => {
                        await api.deleteDocument(d.id);
                        return `“${d.title}” foi removido.`;
                      });
                    }}
                  >
                    Remover
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <h2>Novo usuário</h2>
        <form className="row" onSubmit={createUser}>
          <label>
            Nome
            <input name="name" minLength={2} required />
          </label>
          <label>
            E-mail
            <input name="email" type="email" required />
          </label>
          <label>
            Senha (mín. 10 caracteres)
            <input name="password" type="password" minLength={10} autoComplete="new-password" required />
          </label>
          <label>
            Perfil
            <select name="role">
              <option value="atendente">Atendente</option>
              <option value="admin">Administrador</option>
            </select>
          </label>
          <button className="primary" disabled={busy}>
            Criar usuário
          </button>
        </form>
      </section>
    </main>
  );
}

function Figure({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}
