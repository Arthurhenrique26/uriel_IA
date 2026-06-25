export const URIEL_BRAND = {
  name: "Uriel",
  title: "Uriel Control",
  description:
    "Assistente local com voz, automacao, memoria e uma interface web moderna.",
  accent: "#39d6c8",
  tokenKey: "uriel_token",
  legacyTokenKey: "uriel_token",
  clientIdKey: "uriel_client_id",
} as const;

export function getApiBaseUrl() {
  const configured = process.env.NEXT_PUBLIC_URIEL_API_URL?.trim();
  if (configured) {
    return configured;
  }
  if (typeof window !== "undefined" && window.location.origin) {
    if (/:(3000|5173)$/.test(window.location.origin)) {
      return "http://127.0.0.1:8000";
    }
    return window.location.origin;
  }
  return "http://127.0.0.1:8000";
}

export function getSyncWebSocketUrl(token?: string, clientId?: string) {
  const base = new URL(getApiBaseUrl());
  base.protocol = base.protocol === "https:" ? "wss:" : "ws:";
  base.pathname = "/sync";
  base.search = "";
  if (token?.trim()) {
    base.searchParams.set("token", token.trim());
  }
  if (clientId?.trim()) {
    base.searchParams.set("client_id", clientId.trim());
  }
  return base.toString();
}

export type UrielCommandResponse = {
  resposta: string;
  fala: string;
};

export type UrielHealthResponse = {
  status: string;
  name: string;
  version: string;
  frontend_url: string;
};

export type UrielSyncEvent =
  | {
      type: "ready";
      name: string;
      version: string;
      timestamp: string;
    }
  | {
      type: "command";
      source: "local" | "api";
      client_id: string;
      command: string;
      speak: boolean;
      response: string;
      voice: string;
      timestamp: string;
    };

export async function enviarComando(comando: string, falar: boolean): Promise<UrielCommandResponse> {
  const token =
    typeof window === "undefined"
      ? ""
      : window.localStorage.getItem(URIEL_BRAND.tokenKey) ||
        window.localStorage.getItem(URIEL_BRAND.legacyTokenKey) ||
        "";

  const resposta = await fetch(`${getApiBaseUrl()}/comando`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token
        ? {
            Authorization: `Bearer ${token}`,
            "X-Uriel-Token": token,
            "X-uriel-Token": token,
          }
        : {}),
    },
    body: JSON.stringify({
      comando,
      falar,
      client_id:
        typeof window === "undefined"
          ? ""
          : window.localStorage.getItem(URIEL_BRAND.clientIdKey) || "",
    }),
  });

  const data = (await resposta.json()) as UrielCommandResponse & { detail?: string };
  if (!resposta.ok) {
    throw new Error(data.detail || "Falha na requisicao.");
  }

  return {
    resposta: data.resposta || "",
    fala: data.fala || "",
  };
}

export async function obterStatus(): Promise<UrielHealthResponse> {
  const resposta = await fetch(`${getApiBaseUrl()}/health`, {
    cache: "no-store",
  });
  const data = (await resposta.json()) as UrielHealthResponse & { detail?: string };
  if (!resposta.ok) {
    throw new Error(data.detail || "Falha ao consultar o status.");
  }

  return {
    status: data.status || "unknown",
    name: data.name || URIEL_BRAND.name,
    version: data.version || "0.0.0",
    frontend_url: data.frontend_url || getApiBaseUrl(),
  };
}
