import { useEffect, useRef, useState, type FormEvent } from "react";
import { Answer } from "./Answer";
import { api, errorText, type Conversation, type Message, type Payload } from "./api";

const EXAMPLES = [
  "Internet lenta à noite, mas de dia funciona normalmente",
  "A luz LOS do modem está vermelha",
  "O Wi-Fi não chega no quarto dos fundos",
  "O celular 5G só mostra 4G",
];

const CONFIDENCE = { alta: "Alta", media: "Média", baixa: "Baixa" };

export function Desk() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [current, setCurrent] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [highlight, setHighlight] = useState<number | null>(null);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);

  const refresh = () =>
    api
      .conversations()
      .then(setConversations)
      .catch((e) => setError(errorText(e)));
  useEffect(() => void refresh(), []);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [messages, pending]);

  const replies = messages.filter((m) => m.role === "assistant");
  const focused = replies.find((m) => m.id === selected) ?? replies.at(-1);

  function reset() {
    setCurrent(null);
    setMessages([]);
    setSelected(null);
    setError("");
    input.current?.focus();
  }

  async function open(id: string) {
    setError("");
    try {
      const { messages } = await api.conversation(id);
      setCurrent(id);
      setMessages(messages);
      setSelected(null);
    } catch (e) {
      setError(errorText(e));
    }
  }

  async function remove(conversation: Conversation) {
    if (!confirm(`Apagar a conversa “${conversation.title}”? Não é possível desfazer.`)) return;
    try {
      await api.deleteConversation(conversation.id);
      if (conversation.id === current) reset();
      await refresh();
    } catch (e) {
      setError(errorText(e));
    }
  }

  async function send(text: string) {
    const message = text.trim();
    if (message.length < 3 || pending) return;
    setPending(message);
    setDraft("");
    setError("");
    setHighlight(null);
    try {
      const result = await api.chat(message, current);
      setCurrent(result.conversation_id);
      setMessages((old) => [...old, result.question, result.reply]);
      setSelected(null);
      void refresh();
    } catch (e) {
      setError(errorText(e));
      setDraft(message); // o atendente não perde o que digitou
    } finally {
      setPending(null);
      input.current?.focus();
    }
  }

  async function rate(message: Message, useful: boolean) {
    try {
      await api.feedback(message.id, useful);
      setMessages((old) => old.map((m) => (m.id === message.id ? { ...m, useful } : m)));
    } catch (e) {
      setError(errorText(e));
    }
  }

  function cite(message: Message, n: number) {
    setSelected(message.id);
    setHighlight(n);
    requestAnimationFrame(() =>
      document.getElementById(`fonte-${n}`)?.scrollIntoView({ block: "nearest" }),
    );
  }

  return (
    <div className="desk">
      <aside className="history" aria-label="Conversas">
        <button className="new" onClick={reset} disabled={!!pending}>
          Novo atendimento
        </button>
        <ul>
          {conversations.map((c) => (
            <li key={c.id} aria-current={c.id === current}>
              <button onClick={() => open(c.id)} disabled={!!pending} title={c.title}>
                {c.title}
              </button>
              <button
                className="remove"
                onClick={() => remove(c)}
                disabled={!!pending}
                aria-label={`Apagar ${c.title}`}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <main className="chat">
        <div className="thread" aria-live="polite">
          {!messages.length && !pending && (
            <section className="empty">
              <h1>O que o cliente relatou?</h1>
              <p>Escreva com as palavras dele. CPF, telefone e e-mail são ocultados ao enviar.</p>
              <div className="examples">
                {EXAMPLES.map((e) => (
                  <button key={e} onClick={() => send(e)}>
                    {e}
                  </button>
                ))}
              </div>
            </section>
          )}
          {messages.map((m) =>
            m.role === "user" ? (
              <div className="report" key={m.id}>
                {m.content}
              </div>
            ) : (
              <article className="reply" key={m.id} data-selected={m.id === focused?.id}>
                <Answer text={m.content} onCite={(n) => cite(m, n)} />
                {m.payload?.warnings.map((w) => (
                  <p className="warning" key={w}>
                    {w} Mostrando o trecho do documento.
                  </p>
                ))}
                <footer>
                  <span>Resolveu?</span>
                  <button aria-pressed={m.useful === true} onClick={() => rate(m, true)}>
                    Sim
                  </button>
                  <button aria-pressed={m.useful === false} onClick={() => rate(m, false)}>
                    Não
                  </button>
                  {m.id !== focused?.id && (
                    <button className="link" onClick={() => setSelected(m.id)}>
                      Ver diagnóstico
                    </button>
                  )}
                </footer>
              </article>
            ),
          )}
          {pending && (
            <>
              <div className="report">{pending}</div>
              <p className="thinking">Consultando a base…</p>
            </>
          )}
          <div ref={end} />
        </div>

        {error && <p className="error" role="alert">{error}</p>}
        <form
          className="composer"
          onSubmit={(e: FormEvent) => {
            e.preventDefault();
            void send(draft);
          }}
        >
          <textarea
            ref={input}
            aria-label="Relato do cliente"
            placeholder="Descreva o problema do cliente"
            rows={2}
            maxLength={2000}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                void send(draft);
              }
            }}
          />
          <button className="primary" disabled={!!pending || draft.trim().length < 3}>
            Enviar
          </button>
        </form>
      </main>

      <aside className="panel" aria-label="Diagnóstico">
        {focused?.payload ? (
          <Diagnosis
            payload={focused.payload}
            highlight={highlight}
            onAsk={(q) => {
              setDraft(`${q} `);
              input.current?.focus();
            }}
          />
        ) : (
          <p className="hint">O diagnóstico e as fontes aparecem aqui após o primeiro relato.</p>
        )}
      </aside>
    </div>
  );
}

function Diagnosis(props: {
  payload: Payload;
  highlight: number | null;
  onAsk: (question: string) => void;
}) {
  const { payload, highlight } = props;
  const { facts, hypotheses, questions } = payload.diagnosis;
  return (
    <>
      <h2>{payload.category_label}</h2>
      {payload.status === "respondida" && (
        <p className={`confidence ${payload.confidence}`}>
          Correspondência com a base: <b>{CONFIDENCE[payload.confidence]}</b>
        </p>
      )}

      {Object.keys(facts).length > 0 && (
        <section>
          <h3>O que já se sabe</h3>
          <dl>
            {Object.entries(facts).map(([label, value]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}
      {questions.length > 0 && (
        <section>
          <h3>Pergunte ao cliente</h3>
          <ul className="questions">
            {questions.map((q) => (
              <li key={q}>
                <button onClick={() => props.onAsk(q)} title="Levar para o campo de mensagem">
                  {q}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      {hypotheses.length > 0 && (
        <section>
          <h3>Hipóteses a verificar</h3>
          <ul className="plain">
            {hypotheses.map((h) => (
              <li key={h}>{h}</li>
            ))}
          </ul>
        </section>
      )}
      {payload.sources.length > 0 && (
        <section>
          <h3>Fontes</h3>
          {payload.sources.map((s) => (
            <details
              key={`${s.number}-${highlight === s.number}`}
              id={`fonte-${s.number}`}
              open={highlight === s.number}
              className={highlight === s.number ? "source on" : "source"}
            >
              <summary>
                <span className="cite">{s.number}</span>
                <span>
                  {s.section}
                  <small>{s.document}</small>
                </span>
              </summary>
              <p>{s.content}</p>
            </details>
          ))}
        </section>
      )}
    </>
  );
}
