export type User = { id: string; name: string; email: string; role: "atendente" | "admin" };

export type Source = {
  number: number;
  document: string;
  section: string;
  content: string;
  similarity: number;
};

export type Payload = {
  status: "respondida" | "sem_evidencia" | "fora_do_escopo";
  generator: "llm" | "trecho" | "nenhum";
  confidence: "alta" | "media" | "baixa";
  category_label: string;
  diagnosis: { facts: Record<string, string>; hypotheses: string[]; questions: string[] };
  sources: Source[];
  warnings: string[];
};

export type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  payload: Payload | null;
  useful: boolean | null;
};

export type Conversation = { id: string; title: string; updated_at: string };
export type Doc = { id: string; title: string; source: string; chunks: number };
export type Metrics = {
  questions: number;
  answered_rate: number | null;
  useful_rate: number | null;
  feedback_count: number;
  latency_p50_ms: number | null;
  latency_p95_ms: number | null;
  tokens: number;
  cost: number;
  by_category: Record<string, number>;
};

const KEY = "copilot.token";
let onExpired = () => {};

export const session = {
  exists: () => sessionStorage.getItem(KEY) !== null,
  save: (token: string) => sessionStorage.setItem(KEY, token),
  clear: () => sessionStorage.removeItem(KEY),
  onExpired: (callback: () => void) => {
    onExpired = callback;
  },
};

async function request<T>(method: string, path: string, body?: object): Promise<T> {
  const headers: Record<string, string> = {};
  const token = sessionStorage.getItem(KEY);
  if (token) headers.Authorization = `Bearer ${token}`;
  const raw = body instanceof FormData || body instanceof URLSearchParams;
  if (body && !raw) headers["Content-Type"] = "application/json";

  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      body: raw ? (body as BodyInit) : body && JSON.stringify(body),
    });
  } catch {
    throw new Error("Sem contato com o servidor. Verifique se a API está rodando.");
  }
  if (response.status === 401 && token) {
    session.clear();
    onExpired();
  }
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail;
    throw new Error(
      typeof detail === "string"
        ? detail
        : response.status === 422
          ? "Verifique os dados informados."
          : "O servidor não respondeu como esperado. Tente novamente.",
    );
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export const api = {
  login: async (email: string, password: string) => {
    const form = new URLSearchParams({ username: email, password });
    session.save((await request<{ access_token: string }>("POST", "/auth/login", form)).access_token);
  },
  me: () => request<User>("GET", "/auth/me"),
  chat: (message: string, conversation_id: string | null) =>
    request<{ conversation_id: string; question: Message; reply: Message }>("POST", "/chat", {
      message,
      conversation_id,
    }),
  conversations: () => request<Conversation[]>("GET", "/conversations"),
  conversation: (id: string) =>
    request<{ messages: Message[] }>("GET", `/conversations/${id}`),
  deleteConversation: (id: string) => request<void>("DELETE", `/conversations/${id}`),
  feedback: (id: string, useful: boolean) =>
    request<void>("PUT", `/messages/${id}/feedback`, { useful }),
  documents: () => request<Doc[]>("GET", "/documents"),
  uploadDocument: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<Doc>("POST", "/documents", form);
  },
  deleteDocument: (id: string) => request<void>("DELETE", `/documents/${id}`),
  metrics: () => request<Metrics>("GET", "/metrics"),
  createUser: (user: { name: string; email: string; password: string; role: string }) =>
    request<User>("POST", "/users", user),
};

export const errorText = (error: unknown) =>
  error instanceof Error ? error.message : "Algo deu errado.";
