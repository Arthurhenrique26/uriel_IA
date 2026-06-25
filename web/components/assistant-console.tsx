"use client";

import { useEffect, useMemo, useState, useRef } from "react";

import { 
  URIEL_BRAND, 
  enviarComando, 
  getApiBaseUrl, 
  getSyncWebSocketUrl, 
  obterStatus, 
  type UrielHealthResponse,
  type UrielSyncEvent 
} from "@/lib/uriel";

type Message = {
  role: "system" | "user" | "assistant";
  text: string;
};

const suggestedPrompts = [
  "Abrir calculadora",
  "Qual a temperatura em Sao Paulo?",
  "Executar tarefa limpeza",
  "Gerar um modelo 3D de engrenagem",
];

export function AssistantConsole() {
  const [command, setCommand] = useState("");
  const [token, setToken] = useState("");
  const [speak, setSpeak] = useState(false);
  const [status, setStatus] = useState("Pronto");
  const [health, setHealth] = useState<UrielHealthResponse | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string>("--");
  const [messages, setMessages] = useState<Message[]>([
    { role: "system", text: "Uriel pronto para receber comandos." },
  ]);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const examples = useMemo(() => suggestedPrompts, []);
  
  // Referência para guardar o Client ID e a conexão WebSocket
  const clientIdRef = useRef<string>("");
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (typeof window === "undefined") return;
    
    // Recupera ou cria um Client ID único para essa aba/dispositivo
    let storedClientId = window.localStorage.getItem(URIEL_BRAND.clientIdKey);
    if (!storedClientId) {
      storedClientId = `web-${Date.now()}-${Math.random().toString(36).substring(2, 9)}`;
      window.localStorage.setItem(URIEL_BRAND.clientIdKey, storedClientId);
    }
    clientIdRef.current = storedClientId;

    const storedToken =
      window.localStorage.getItem(URIEL_BRAND.tokenKey) ||
      window.localStorage.getItem(URIEL_BRAND.legacyTokenKey);
    if (storedToken) {
      setToken(storedToken);
    }
  }, []);

  // Efeito para checar a saúde do backend
  useEffect(() => {
    let active = true;

    async function refreshHealth() {
      try {
        const response = await obterStatus();
        if (!active) return;
        setHealth(response);
        setLastUpdated(new Date().toLocaleTimeString());
      } catch {
        if (!active) return;
        setHealth(null);
      }
    }

    void refreshHealth();
    const interval = window.setInterval(() => {
      void refreshHealth();
    }, 30000);

    return () => {
      active = false;
      window.clearInterval(interval);
    };
  }, []);

  // Efeito para conectar no WebSocket de Sincronização
  useEffect(() => {
    if (typeof window === "undefined") return;

    function connectWebSocket() {
      if (wsRef.current?.readyState === WebSocket.OPEN) return;

      const currentToken = window.localStorage.getItem(URIEL_BRAND.tokenKey) || "";
      const wsUrl = getSyncWebSocketUrl(currentToken, clientIdRef.current);
      
      const socket = new WebSocket(wsUrl);
      wsRef.current = socket;

      socket.onopen = () => {
        console.log("Uriel Sync: Conectado.");
      };

      socket.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data) as UrielSyncEvent;
          
          if (data.type === "command") {
            // Ignora se o evento foi gerado por esta mesma tela (para não duplicar a mensagem)
            if (data.client_id === clientIdRef.current) return;

            setMessages((current) => [
              ...current,
              { role: "user", text: data.command },
              { role: "assistant", text: data.response || "(sem resposta)" }
            ]);
          }
        } catch (err) {
          console.error("Uriel Sync Erro:", err);
        }
      };

      socket.onclose = () => {
        console.log("Uriel Sync: Desconectado. Tentando reconectar em 5s...");
        setTimeout(connectWebSocket, 5000);
      };
    }

    connectWebSocket();

    return () => {
      if (wsRef.current) {
        wsRef.current.onclose = null; // Evita reconexão ao desmontar
        wsRef.current.close();
      }
    };
  }, [token]); // Reconecta se o token mudar

  function persistToken(value: string) {
    if (typeof window === "undefined") return;
    if (value.trim()) {
      window.localStorage.setItem(URIEL_BRAND.tokenKey, value.trim());
      window.localStorage.setItem(URIEL_BRAND.legacyTokenKey, value.trim());
    }
  }

  async function handleSubmit(text: string) {
    const normalized = text.trim();
    if (!normalized) return;

    setMessages((current) => [...current, { role: "user", text: normalized }]);
    setStatus("Processando...");
    setIsSubmitting(true);

    try {
      if (token.trim()) {
        persistToken(token);
      }
      const response = await enviarComando(normalized, speak);
      setMessages((current) => [
        ...current,
        { role: "assistant", text: response.resposta || "(sem resposta)" },
      ]);
      setStatus("OK");
    } catch (error) {
      setMessages((current) => [
        ...current,
        { role: "assistant", text: error instanceof Error ? error.message : "Erro inesperado." },
      ]);
      setStatus("Falha ao enviar comando");
    } finally {
      setCommand("");
      setIsSubmitting(false);
    }
  }

  return (
    <section className="grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
      <div className="rounded-[1.75rem] border border-white/10 bg-white/5 p-5 shadow-soft backdrop-blur-xl">
        <div className="mb-4 flex items-center justify-between gap-3">
          <div>
            <p className="text-xs uppercase tracking-[0.3em] text-accent-400/80">Painel ativo</p>
            <h2 className="mt-1 text-2xl font-semibold text-white">Conversar com {URIEL_BRAND.name}</h2>
          </div>
          <span className="rounded-full border border-accent-400/20 bg-accent-400/10 px-3 py-1 text-xs text-accent-300">
            {status}
          </span>
        </div>

        <div className="space-y-3 h-[50vh] overflow-y-auto pr-2 custom-scrollbar">
          {messages.map((message, index) => (
            <article
              key={`${message.role}-${index}`}
              className={[
                "max-w-[92%] rounded-2xl border px-4 py-3 text-sm leading-6",
                message.role === "user"
                  ? "ml-auto border-info-400/20 bg-info-400/10 text-sky-50"
                  : message.role === "assistant"
                    ? "border-accent-400/20 bg-accent-400/10 text-white"
                    : "border-white/10 bg-white/5 text-slate-300",
              ].join(" ")}
            >
              {message.text}
            </article>
          ))}
        </div>

        <form
          className="mt-5 grid gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            void handleSubmit(command);
          }}
        >
          <textarea
            value={command}
            onChange={(event) => setCommand(event.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void handleSubmit(command);
              }
            }}
            placeholder="Digite um comando... (Enter para enviar)"
            className="min-h-28 w-full rounded-2xl border border-white/10 bg-canvas-800/70 px-4 py-3 text-sm text-white outline-none transition focus:border-accent-400/50 focus:ring-2 focus:ring-accent-400/20 resize-none"
          />

          <div className="flex flex-wrap items-center gap-3">
            <input
              value={token}
              onChange={(event) => setToken(event.target.value)}
              onBlur={(event) => persistToken(event.target.value)}
              placeholder="Token de acesso"
              className="min-w-[220px] flex-1 rounded-2xl border border-white/10 bg-canvas-800/70 px-4 py-3 text-sm text-white outline-none transition focus:border-info-400/50 focus:ring-2 focus:ring-info-400/20"
            />

            <label className="inline-flex items-center gap-2 rounded-2xl border border-white/10 bg-white/5 px-4 py-3 text-sm text-slate-200">
              <input
                checked={speak}
                onChange={(event) => setSpeak(event.target.checked)}
                type="checkbox"
                className="size-4 rounded border-white/20 bg-transparent text-accent-400 focus:ring-accent-400"
              />
              Falar resposta
            </label>

            <button
              type="submit"
              disabled={isSubmitting}
              className="rounded-2xl bg-gradient-to-r from-accent-400 to-info-400 px-5 py-3 text-sm font-semibold text-canvas-950 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isSubmitting ? "Enviando..." : "Enviar"}
            </button>
          </div>
        </form>
      </div>

      <aside className="space-y-6">
        <section className="rounded-[1.75rem] border border-white/10 bg-gradient-to-br from-accent-400/10 via-white/5 to-info-400/10 p-5 shadow-soft">
          <p className="text-xs uppercase tracking-[0.3em] text-slate-400">Estado do sistema</p>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div className="rounded-2xl border border-white/10 bg-canvas-800/70 p-4">
              <dt className="text-xs uppercase tracking-[0.2em] text-slate-400">Backend</dt>
              <dd className="mt-2 text-lg font-semibold text-white">
                {health?.status === "ok" ? "Online" : "Indisponivel"}
              </dd>
            </div>
            <div className="rounded-2xl border border-white/10 bg-canvas-800/70 p-4">
              <dt className="text-xs uppercase tracking-[0.2em] text-slate-400">Versao</dt>
              <dd className="mt-2 text-lg font-semibold text-white">{health?.version ?? "--"}</dd>
            </div>
          </div>
          <div className="mt-4 grid gap-3 text-sm text-slate-300">
            <div className="flex items-center justify-between gap-3 rounded-2xl border border-white/10 bg-white/5 px-4 py-3">
              <span>API</span>
              <span className="text-white text-xs">{getApiBaseUrl()}</span>
            </div>
            <div className="flex items-center justify-between gap-3 rounded-2xl border border-white/10 bg-white/5 px-4 py-3">
              <span>Atualizado</span>
              <span className="text-white">{lastUpdated}</span>
            </div>
          </div>
        </section>

        <section className="rounded-[1.75rem] border border-white/10 bg-canvas-800/70 p-5 shadow-soft">
          <p className="text-xs uppercase tracking-[0.3em] text-slate-400">Acesso rapido</p>
          <h3 className="mt-1 text-lg font-semibold text-white">Sugestoes de comando</h3>
          <div className="mt-4 flex flex-wrap gap-2">
            {examples.map((example) => (
              <button
                key={example}
                type="button"
                onClick={() => setCommand(example)}
                className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm text-slate-200 transition hover:border-accent-400/40 hover:bg-accent-400/10 hover:text-white"
              >
                {example}
              </button>
            ))}
          </div>
        </section>

        <section className="rounded-[1.75rem] border border-white/10 bg-canvas-800/70 p-5 shadow-soft">
          <p className="text-xs uppercase tracking-[0.3em] text-slate-400">Identidade</p>
          <dl className="mt-4 grid gap-4 text-sm">
            <div>
              <dt className="text-slate-400">Nome</dt>
              <dd className="mt-1 text-white">{URIEL_BRAND.name}</dd>
            </div>
            <div>
              <dt className="text-slate-400">Sync</dt>
              <dd className="mt-1 text-white">WebSocket Ativo</dd>
            </div>
          </dl>
        </section>
      </aside>
    </section>
  );
}