"use client";

import { useAuth0 } from "@auth0/auth0-react";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  BookOpen,
  CalendarDays,
  Calculator,
  ChevronLeft,
  ChevronRight,

  FileText,
  FolderPlus,
  LogIn,
  LogOut,
  MessageCircle,
  Paperclip,
  RefreshCw,
  Settings,
  Sparkles,
  Upload,
  UserCircle2,
  Volume2,
  VolumeX,
} from "lucide-react";
import { Mascot, type MascotState } from "@/components/Mascot";
import { TaxCalculator } from "@/components/TaxCalculator";
import { apiFetch } from "@/lib/api";
import { uiSound } from "@/lib/sound";

type View = "inicio" | "chat" | "calculadora" | "documentos" | "normativa" | "calendario" | "configuracion";

type ChatSource = { name: string; url: string; document_title?: string };
type ChatMessage = {
  role: "user" | "assistant";
  content: string;
  sources?: ChatSource[];
};

type Source = {
  id: number;
  name: string;
  url: string;
  type: string;
  description?: string | null;
  is_active: boolean;
  last_status?: string | null;
  last_checked_at?: string | null;
};

type Reminder = {
  id: number;
  title: string;
  due_date: string;
  notes?: string | null;
  is_done: boolean;
};

const SUGGESTIONS = [
  "¿Cómo funciona el IGV?",
  "¿Qué obligaciones tengo según mi régimen?",
  "¿Cómo se calcula el impuesto a la renta?",
  "¿Qué dice la normativa sobre las detracciones?",
];

export function Shell() {
  const { isAuthenticated, loginWithRedirect, logout, getAccessTokenSilently, isLoading } = useAuth0();
  const [collapsed, setCollapsed] = useState(false);
  const [view, setView] = useState<View>("inicio");
  const [soundOn, setSoundOn] = useState(true);
  const [mascotState, setMascotState] = useState<MascotState>("idle");
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [summary, setSummary] = useState({ active_sources: 0, documents: 0, questions: 0, pending_reminders: 0 });
  const [sources, setSources] = useState<Source[]>([]);
  const [reminders, setReminders] = useState<Reminder[]>([]);
  const [sourceName, setSourceName] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");
  const [reminderTitle, setReminderTitle] = useState("");
  const [reminderDate, setReminderDate] = useState("");
  const [uploading, setUploading] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const chatEnd = useRef<HTMLDivElement>(null);

  const token = useCallback(async () => {
    if (!isAuthenticated) return undefined;
    return await getAccessTokenSilently();
  }, [getAccessTokenSilently, isAuthenticated]);

  const click = () => soundOn && uiSound.click();

  const loadSummary = useCallback(async () => {
    if (!isAuthenticated) return;
    try {
      const data = await apiFetch<typeof summary>("/api/summary", {}, token);
      setSummary(data);
    } catch {
      // datos opcionales
    }
  }, [isAuthenticated, token]);

  const loadSources = useCallback(async () => {
    if (!isAuthenticated) return;
    try {
      const data = await apiFetch<{ items: Source[] }>("/api/sources", {}, token);
      setSources(data.items);
    } catch (e: unknown) {
      setError((e instanceof Error ? e.message : "") || "No pude cargar las fuentes.");
    }
  }, [isAuthenticated, token]);

  const loadReminders = useCallback(async () => {
    if (!isAuthenticated) return;
    try {
      const data = await apiFetch<{ items: Reminder[] }>("/api/reminders", {}, token);
      setReminders(data.items);
    } catch {
      // opcional
    }
  }, [isAuthenticated, token]);

  useEffect(() => {
    void loadSummary();
    void loadSources();
    void loadReminders();
  }, [loadSummary, loadSources, loadReminders]);

  useEffect(() => {
    // Avisa al servicio cuando se abre la web para que la primera consulta no se quede esperando.
    const isDev = process.env.NODE_ENV === "development";
    const healthUrl = isDev
      ? `${(process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "")}/health`
      : "/health";
    void fetch(healthUrl).catch(() => undefined);
  }, []);

  useEffect(() => {
    chatEnd.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  async function ask(text: string) {
    const clean = text.trim();
    if (!clean || busy) return;
    if (!isAuthenticated) {
      setError("Inicia sesión para hacer tu consulta.");
      return;
    }
    setError("");
    setMessages((prev) => [...prev, { role: "user", content: clean }]);
    setQuestion("");
    setBusy(true);
    setMascotState("thinking");
    if (soundOn) uiSound.send();

    try {
      const data = await apiFetch<{ answer: string; sources?: ChatSource[]; conversation_id: number }>(
        "/api/chat",
        {
          method: "POST",
          body: JSON.stringify({ message: clean, conversation_id: conversationId }),
        },
        token,
      );
      setConversationId(data.conversation_id);
      setMessages((prev) => [...prev, { role: "assistant", content: data.answer, sources: data.sources || [] }]);
      setMascotState("done");
      if (soundOn) uiSound.receive();
      void loadSummary();
      setTimeout(() => setMascotState("idle"), 2500);
    } catch (e: unknown) {
      setError((e instanceof Error ? e.message : "") || "No pude responder ahora. Intenta de nuevo.");
      setMascotState("idle");
    } finally {
      setBusy(false);
    }
  }

  async function addSource(e: React.FormEvent) {
    e.preventDefault();
    click();
    setError("");
    try {
      await apiFetch("/api/sources", { method: "POST", body: JSON.stringify({ name: sourceName, url: sourceUrl }) }, token);
      setSourceName("");
      setSourceUrl("");
      await loadSources();
      await loadSummary();
      if (soundOn) uiSound.success();
    } catch (e: unknown) {
      setError((e instanceof Error ? e.message : "") || "No pude guardar la fuente.");
    }
  }

  async function refreshSource(id: number) {
    click();
    setError("");
    try {
      const data = await apiFetch<{ message: string }>(`/api/sources/${id}/refresh`, { method: "POST" }, token);
      setError(data.message);
      await loadSources();
      await loadSummary();
      if (soundOn) uiSound.success();
    } catch (e: unknown) {
      setError((e instanceof Error ? e.message : "") || "No pude actualizar la fuente.");
    }
  }

  async function uploadFile(file: File) {
    click();
    setUploading(true);
    setMascotState("analyzing");
    setError("");
    try {
      const form = new FormData();
      form.append("file", file);
      const data = await apiFetch<{ message: string }>("/api/documents/upload", { method: "POST", body: form }, token);
      setError(data.message);
      await loadSummary();
      setMascotState("done");
      if (soundOn) uiSound.success();
      setTimeout(() => setMascotState("idle"), 2200);
    } catch (e: unknown) {
      setError((e instanceof Error ? e.message : "") || "No pude cargar el documento.");
      setMascotState("idle");
    } finally {
      setUploading(false);
    }
  }

  async function addReminder(e: React.FormEvent) {
    e.preventDefault();
    click();
    setError("");
    try {
      await apiFetch("/api/reminders", { method: "POST", body: JSON.stringify({ title: reminderTitle, due_date: reminderDate }) }, token);
      setReminderTitle("");
      setReminderDate("");
      await loadReminders();
      await loadSummary();
      if (soundOn) uiSound.success();
    } catch (e: unknown) {
      setError((e instanceof Error ? e.message : "") || "No pude guardar el recordatorio.");
    }
  }

  const navItems: { key: View; label: string; icon: React.ReactNode; muted?: boolean }[] = [
    { key: "chat", label: "Asistente tributario", icon: <MessageCircle size={18} /> },
    { key: "calculadora", label: "Calculadora tributaria", icon: <Calculator size={18} />, muted: true },
    { key: "documentos", label: "Analizador de documentos", icon: <FileText size={18} />, muted: true },
    { key: "normativa", label: "Normativa y legislación", icon: <BookOpen size={18} />, muted: true },
    { key: "calendario", label: "Calendario tributario", icon: <CalendarDays size={18} />, muted: true },
  ];

  function openView(next: View) {
    click();
    setView(next);
    setError("");
  }

  function newChat() {
    click();
    setMessages([]);
    setConversationId(null);
    setView("chat");
    setMascotState("idle");
  }

  return (
    <div className={`app-shell ${collapsed ? "collapsed" : ""}`}>
            <aside className="sidebar">
        <div className="sidebar-top">
          <div className="brand">
            <div className="brand-mark">T</div>
            {!collapsed && <div className="brand-name">Tax<span>.IA</span></div>}
          </div>
          <button className="new-chat-btn" onClick={newChat} title="Nuevo chat">
            <FolderPlus size={20} /> {!collapsed && "Nuevo chat"}
          </button>
        </div>
        <div className="sidebar-middle">
          <div>
            {!collapsed && <div className="nav-section-title">ASISTENTE</div>}
            <div className="nav-list">
              {navItems.map((item) => (
                <button key={item.key} className={`nav-item ${view === item.key ? "active" : ""} ${item.muted ? "muted" : ""}`} onClick={() => openView(item.key)} title={item.label}>
                  {item.icon} {!collapsed && item.label}
                </button>
              ))}
            </div>
          </div>
          <div>
            {!collapsed && <div className="nav-section-title">HISTORIAL</div>}
            <div className="nav-list">
              {messages.length > 0 ? (
                <button className="nav-item" onClick={() => openView("chat")} title="Conversacion actual">
                  <MessageCircle size={18} /> {!collapsed && "Conversacion actual"}
                </button>
              ) : (
                !collapsed && <div className="muted" style={{ padding: "8px 12px", fontSize: 13 }}>Tus chats apareceran aqui.</div>
              )}
            </div>
          </div>
        </div>
        <div className="sidebar-bottom">
          <button className="nav-item" onClick={() => openView("configuracion")} title="Configuracion">
            <Settings size={18} /> {!collapsed && "Configuracion"}
          </button>
          <button className="nav-item" onClick={() => setSoundOn((s) => !s)} title={soundOn ? "Desactivar sonidos" : "Activar sonidos"}>
            {soundOn ? <Volume2 size={18} /> : <VolumeX size={18} />} {!collapsed && (soundOn ? "Sonidos activos" : "Sonidos apagados")}
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button className="menu-toggle" onClick={() => { click(); setCollapsed((c) => !c); }} aria-label="Mostrar u ocultar menú">
              {collapsed ? <ChevronRight size={20} /> : <ChevronLeft size={20} />}
            </button>
            <div className="topbar-brand">
              <span className="mini-mark"><Sparkles size={18} /></span>
              {!collapsed && "Tax.IA"}
            </div>
          </div>
          <nav className="topbar-nav">
            <button onClick={() => openView("inicio")}>Inicio</button>
            <button onClick={() => openView("calculadora")}>Herramientas</button>
            <button onClick={() => openView("normativa")}>Biblioteca normativa</button>
            <button onClick={() => openView("configuracion")}>Ayuda</button>
          </nav>
          <div>
            {isLoading ? (
              <div className="profile-pill"><UserCircle2 size={20} /></div>
            ) : isAuthenticated ? (
              <button className="profile-pill" onClick={() => logout({ logoutParams: { returnTo: window.location.origin } })} title="Cerrar sesión">
                <LogOut size={18} />
              </button>
            ) : (
              <button className="profile-pill" onClick={() => loginWithRedirect()} title="Iniciar sesión">
                <LogIn size={18} />
              </button>
            )}
          </div>
        </header>

        <main className="content">
          {error && <div className="notice" style={{ marginBottom: 16 }}>{error}</div>}

          {view === "inicio" && (
            <>
              <section className="hero-card">
                <div className="mascot-wrap"><Mascot state={mascotState} /></div>
                <div className="hero-copy">
                  <h2>¿En qué puedo ayudarte hoy?</h2>
                  <p>Tu asistente tributario peruano. Revisa fuentes oficiales, te responde con claridad y te muestra de dónde viene cada información.</p>
                  <span className="hero-badge"><Sparkles size={16} /> Respuestas con fuentes verificables</span>
                </div>
              </section>

              <div className="cards-3">
                <div className="panel stat-card"><div className="label">Fuentes activas</div><div className="value">{summary.active_sources}</div><div className="hint">Portales oficiales disponibles</div></div>
                <div className="panel stat-card"><div className="label">Documentos listos</div><div className="value">{summary.documents}</div><div className="hint">Información cargada para consultar</div></div>
                <div className="panel stat-card"><div className="label">Consultas realizadas</div><div className="value">{summary.questions}</div><div className="hint">Preguntas respondidas</div></div>
              </div>

              <section className="workspace-grid">
                <div className="panel chat-panel">
                  <div className="chat-messages">
                    {messages.length === 0 ? (
                      <div style={{ margin: "auto 0", textAlign: "center", color: "#5f5874" }}>
                        <MessageCircle size={30} style={{ color: "#7952d9", marginBottom: 8 }} />
                        <div>Escribe una pregunta o elige una sugerencia para empezar.</div>
                      </div>
                    ) : (
                      messages.map((m, i) => (
                        <div key={i} className={`msg ${m.role}`}>
                          {m.content}
                          {!!m.sources?.length && (
                            <div className="sources-list">
                              {m.sources.map((s, j) => (
                                <a className="source-chip" href={s.url} target="_blank" rel="noreferrer" key={j}>
                                  <BookOpen size={12} /> {s.name}
                                </a>
                              ))}
                            </div>
                          )}
                        </div>
                      ))
                    )}
                    {busy && <div className="msg assistant" style={{ alignSelf: "flex-start", color: "#5f5874" }}>Estoy revisando las fuentes…</div>}
                    <div ref={chatEnd} />
                  </div>
                  <ChatComposer
                    question={question}
                    setQuestion={setQuestion}
                    ask={ask}
                    busy={busy}
                    openFile={() => fileInput.current?.click()}
                  />
                  <input
                    ref={fileInput}
                    type="file"
                    accept=".pdf,.txt,.md,.csv"
                    hidden
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) void uploadFile(f);
                      e.target.value = "";
                    }}
                  />
                  <div className="suggestions">
                    {SUGGESTIONS.map((s) => (
                      <button className="suggestion" key={s} onClick={() => { click(); void ask(s); }}>{s}</button>
                    ))}
                  </div>
                </div>

                <div className="side-stack">
                  <div className="panel side-card">
                    <h3>Estado del asistente</h3>
                    <div className="kpi-grid">
                      <div className="kpi"><div className="kpi-label">Recordatorios</div><div className="kpi-value">{summary.pending_reminders}</div></div>
                      <div className="kpi"><div className="kpi-label">Documentos</div><div className="kpi-value good">{summary.documents}</div></div>
                    </div>
                  </div>
                  <div className="panel side-card">
                    <h3>Herramientas rápidas</h3>
                    <div className="tool-list">
                      <div className="tool-row"><div><div className="name">Calculadora</div><div className="desc">Cuentas rápidas con IGV</div></div><button className="pill" onClick={() => openView("calculadora")}>Abrir</button></div>
                      <div className="tool-row"><div><div className="name">Documentos</div><div className="desc">Sube un PDF o TXT</div></div><button className="pill" onClick={() => fileInput.current?.click()}>Subir</button></div>
                      <div className="tool-row"><div><div className="name">Calendario</div><div className="desc">Fechas y recordatorios</div></div><button className="pill" onClick={() => openView("calendario")}>Ver</button></div>
                    </div>
                  </div>
                </div>
              </section>
            </>
          )}

          {view === "chat" && (
            <div className="panel chat-panel" style={{ minHeight: "calc(100vh - 180px)" }}>
              <div className="chat-messages">
                {messages.length === 0 && (
                  <div style={{ margin: "auto 0", textAlign: "center" }}>
                    <Mascot state={mascotState} small />
                    <h2 style={{ fontFamily: "var(--font-manrope)" }}>¿En qué puedo ayudarte?</h2>
                    <p className="muted">Te responderé usando la información guardada de fuentes oficiales.</p>
                  </div>
                )}
                {messages.map((m, i) => (
                  <div key={i} className={`msg ${m.role}`}>
                    {m.content}
                    {!!m.sources?.length && (
                      <div className="sources-list">
                        {m.sources.map((s, j) => (
                          <a className="source-chip" href={s.url} target="_blank" rel="noreferrer" key={j}><BookOpen size={12} /> {s.name}</a>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
                {busy && <div className="msg assistant">Estoy revisando las fuentes…</div>}
                <div ref={chatEnd} />
              </div>
              <ChatComposer question={question} setQuestion={setQuestion} ask={ask} busy={busy} openFile={() => fileInput.current?.click()} />
              <input ref={fileInput} type="file" accept=".pdf,.txt,.md,.csv" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) void uploadFile(f); e.target.value = ""; }} />
              <div className="suggestions">
                {SUGGESTIONS.map((s) => <button className="suggestion" key={s} onClick={() => { click(); void ask(s); }}>{s}</button>)}
              </div>
            </div>
          )}

          {view === "calculadora" && <TaxCalculator />}

          {view === "documentos" && (
            <div className="page-panel panel">
              <div className="page-head"><h1>Analizador de documentos</h1><p>Sube un documento y podrás hacer preguntas sobre su contenido.</p></div>
              <div className="notice">Formatos disponibles ahora: PDF, TXT, MD y CSV. No subas documentos con datos secretos.</div>
              <div style={{ marginTop: 18 }}>
                <button className="btn-primary" onClick={() => fileInput.current?.click()} disabled={uploading}>
                  <Upload size={16} style={{ verticalAlign: "middle", marginRight: 8 }} />
                  {uploading ? "Procesando documento…" : "Subir documento"}
                </button>
                <input ref={fileInput} type="file" accept=".pdf,.txt,.md,.csv" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) void uploadFile(f); e.target.value = ""; }} />
              </div>
            </div>
          )}

          {view === "normativa" && (
            <div className="page-panel panel">
              <div className="page-head"><h1>Normativa y legislación</h1><p>Estas son las fuentes oficiales que puede consultar el asistente.</p></div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Fuente</th><th>Tipo</th><th>Estado</th><th>Última revisión</th><th></th></tr></thead>
                  <tbody>
                    {sources.map((s) => (
                      <tr key={s.id}>
                        <td><div className="name">{s.name}</div><a className="small-link" href={s.url} target="_blank" rel="noreferrer">{s.url}</a></td>
                        <td>{s.type}</td>
                        <td><span className="status-dot"><i className={`dot ${s.is_active ? "on" : "off"}`} />{s.is_active ? "Activa" : "Desactivada"}</span></td>
                        <td className="muted">{s.last_checked_at ? new Date(s.last_checked_at).toLocaleString() : "Aún no se revisa"}</td>
                        <td><button className="btn-secondary" onClick={() => refreshSource(s.id)} disabled={!s.is_active}><RefreshCw size={14} /> Actualizar</button></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {view === "calendario" && (
            <div className="page-panel panel">
              <div className="page-head"><h1>Calendario tributario</h1><p>Consulta fechas importantes y guarda tus propios recordatorios.</p></div>
              <div className="notice warn">Las fechas de esta vista son referenciales. Confirma siempre el cronograma vigente en la fuente oficial.</div>
              <div className="calendar-list" style={{ marginTop: 18 }}>
                <div className="calendar-item"><div className="date-badge">17</div><div><div className="title">Declaración mensual (referencia)</div><div className="meta">Fecha referencial · revisar cronograma SUNAT</div></div></div>
                <div className="calendar-item"><div className="date-badge">15</div><div><div className="title">Pago de obligaciones mensuales (referencia)</div><div className="meta">Puede variar según calendario oficial</div></div></div>
              </div>
              <div style={{ marginTop: 24 }}>
                <h3>Mis recordatorios</h3>
                <form className="form-grid" onSubmit={addReminder} style={{ marginTop: 12 }}>
                  <div><label className="field-label">Título</label><input className="input" value={reminderTitle} onChange={(e) => setReminderTitle(e.target.value)} placeholder="Ejemplo: Revisar IGV" required /></div>
                  <div><label className="field-label">Fecha</label><input className="input" type="date" value={reminderDate} onChange={(e) => setReminderDate(e.target.value)} required /></div>
                  <div style={{ gridColumn: "1 / -1" }}><button className="btn-primary" type="submit">Guardar recordatorio</button></div>
                </form>
                <div className="calendar-list" style={{ marginTop: 16 }}>
                  {reminders.length === 0 ? <div className="muted">Todavía no tienes recordatorios.</div> : reminders.map((r) => (
                    <div className="calendar-item" key={r.id}><div className="date-badge">{r.due_date.slice(8)}</div><div><div className="title">{r.title}</div><div className="meta">{r.due_date}</div></div></div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {view === "configuracion" && (
            <div className="page-panel panel">
              <div className="page-head"><h1>Configuración</h1><p>Fuentes, acceso y preferencias de tu asistente.</p></div>
              <div className="notice">La sesión se controla con Auth0. Las claves y conexiones privadas se configuran en el servidor, no aquí.</div>
              <form onSubmit={addSource} style={{ marginTop: 18, maxWidth: 720 }}>
                <div className="form-grid">
                  <div><label className="field-label">Nombre de la fuente</label><input className="input" value={sourceName} onChange={(e) => setSourceName(e.target.value)} placeholder="Ejemplo: SUNAT" required /></div>
                  <div><label className="field-label">Enlace oficial</label><input className="input" value={sourceUrl} onChange={(e) => setSourceUrl(e.target.value)} placeholder="https://..." required /></div>
                </div>
                <div className="form-actions"><button className="btn-primary" type="submit">Agregar fuente</button></div>
              </form>
              <div className="table-wrap" style={{ marginTop: 18 }}>
                <table>
                  <thead><tr><th>Fuente</th><th>Estado</th><th>Acción</th></tr></thead>
                  <tbody>
                    {sources.map((s) => (
                      <tr key={s.id}>
                        <td><div className="name">{s.name}</div><div className="small-link">{s.url}</div></td>
                        <td><span className="status-dot"><i className={`dot ${s.is_active ? "on" : "off"}`} />{s.is_active ? "Activa" : "Desactivada"}</span></td>
                        <td><button className="btn-secondary" onClick={() => refreshSource(s.id)} disabled={!s.is_active}>Actualizar</button></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </main>

        <footer className="footer-note">Tax.IA · Asistente tributario con fuentes oficiales</footer>
      </div>
    </div>
  );
}

function ChatComposer({ question, setQuestion, ask, busy, openFile }: {
  question: string;
  setQuestion: (v: string) => void;
  ask: (v: string) => void;
  busy: boolean;
  openFile: () => void;
}) {
  return (
    <div className="composer">
      <textarea
        value={question}
        onChange={(e) => setQuestion(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            void ask(question);
          }
        }}
        placeholder="Escribe tu consulta tributaria…"
      />
      <div className="composer-row">
        <button className="icon-btn" onClick={openFile} title="Adjuntar documento"><Paperclip size={18} /></button>
        <button className="send-btn" onClick={() => ask(question)} disabled={busy || !question.trim()} title="Enviar"><ArrowUp size={20} /></button>
      </div>
    </div>
  );
}
