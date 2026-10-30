import asyncio
import json
import os
import time
from datetime import datetime, timezone
from secrets import compare_digest
from threading import Lock
from typing import Any, Callable, Dict, Optional

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

from ..branding import APP_NAME, APP_REMOTE_TITLE, APP_TOKEN_STORAGE_KEY, APP_VERSION, APP_WEB_URL_DEFAULT

APP_WEB_URL = os.getenv("URIEL_WEB_URL", APP_WEB_URL_DEFAULT).strip() or APP_WEB_URL_DEFAULT


class SyncEventHub:
    def __init__(self) -> None:
        self._queues: set[asyncio.Queue[str]] = set()
        self._lock = Lock()
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    async def connect(self) -> asyncio.Queue[str]:
        if self._loop is None:
            self._loop = asyncio.get_running_loop()
        queue: asyncio.Queue[str] = asyncio.Queue()
        with self._lock:
            self._queues.add(queue)
        return queue

    def disconnect(self, queue: asyncio.Queue[str]) -> None:
        with self._lock:
            self._queues.discard(queue)

    def publish(self, event: Dict[str, Any]) -> None:
        loop = self._loop
        if loop is None:
            return
        payload = json.dumps(event, ensure_ascii=False)
        with self._lock:
            filas = list(self._queues)
        for fila in filas:
            try:
                loop.call_soon_threadsafe(fila.put_nowait, payload)
            except RuntimeError:
                pass

HTML_INTERFACE = """
<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>__APP_REMOTE_TITLE__</title>
  <style>
    :root{
      --bg:#071018;
      --card:#101a25;
      --line:#294355;
      --txt:#eef7ff;
      --muted:#9ab0c8;
      --accent:#39d6c8;
      --accent2:#4a8cff;
    }
    *{box-sizing:border-box}
    body{
      margin:0;
      font-family:"Segoe UI",Tahoma,sans-serif;
      background:
        radial-gradient(1000px 500px at 20% -10%, #13303a 0%, transparent 60%),
        radial-gradient(800px 400px at 90% 110%, #0e223a 0%, transparent 55%),
        var(--bg);
      color:var(--txt);
      min-height:100vh;
      display:flex;
      align-items:center;
      justify-content:center;
      padding:16px;
    }
    .card{
      width:min(680px,100%);
      background:linear-gradient(180deg,#14202d,#0e1620);
      border:1px solid var(--line);
      border-radius:18px;
      padding:20px;
      box-shadow:0 18px 48px rgba(0,0,0,.4);
    }
    h1{
      margin:0 0 8px 0;
      font-size:1.25rem;
      letter-spacing:.5px;
    }
    p{
      margin:0 0 14px 0;
      color:var(--muted);
      font-size:.95rem;
    }
    .row{
      display:flex;
      gap:10px;
    }
    input[type="text"]{
      flex:1;
      border:1px solid var(--line);
      background:#0b1219;
      color:var(--txt);
      border-radius:10px;
      padding:12px;
      font-size:1rem;
      outline:none;
    }
    input[type="text"]:focus{border-color:var(--accent)}
    button{
      border:0;
      background:linear-gradient(180deg,var(--accent),var(--accent2));
      color:white;
      border-radius:10px;
      padding:0 16px;
      font-weight:600;
      min-width:110px;
      cursor:pointer;
    }
    .opt{
      margin-top:10px;
      color:var(--muted);
      font-size:.9rem;
      display:flex;
      align-items:center;
      gap:8px;
    }
    .box{
      margin-top:14px;
      border:1px solid var(--line);
      background:#0b1219;
      border-radius:10px;
      padding:12px;
      min-height:90px;
      white-space:pre-wrap;
      word-break:break-word;
    }
    .status{
      margin-top:10px;
      color:var(--muted);
      font-size:.85rem;
    }
  </style>
</head>
<body>
  <div class="card">
    <h1>__APP_REMOTE_TITLE__</h1>
    <p>Envie comandos de texto para o __APP_NAME__ rodando no seu PC.</p>
    <p>Frontend novo: <a href="__APP_WEB_URL__" target="_blank" rel="noreferrer">__APP_WEB_URL__</a></p>
    <div class="row">
      <input id="cmd" type="text" placeholder="Digite um comando..." />
      <button id="send">Enviar</button>
    </div>
    <div class="row" style="margin-top:10px;">
      <input id="token" type="text" placeholder="Token de acesso" />
    </div>
    <label class="opt">
      <input id="falar" type="checkbox" />
      Falar resposta no PC
    </label>
    <div id="resp" class="box">Aguardando comando...</div>
    <div id="status" class="status"></div>
  </div>

  <script>
    const cmd = document.getElementById("cmd");
    const send = document.getElementById("send");
    const resp = document.getElementById("resp");
    const status = document.getElementById("status");
    const falar = document.getElementById("falar");
    const tokenInput = document.getElementById("token");
    const tokenStorageKey = "__TOKEN_STORAGE_KEY__";
    const legacyTokenStorageKey = "__LEGACY_TOKEN_STORAGE_KEY__";

    const params = new URLSearchParams(window.location.search);
    const tokenUrl = params.get("token");
    const tokenLocal = window.localStorage.getItem(tokenStorageKey) || window.localStorage.getItem(legacyTokenStorageKey);
    if (tokenUrl) {
      tokenInput.value = tokenUrl;
      window.localStorage.setItem(tokenStorageKey, tokenUrl);
      window.localStorage.setItem(legacyTokenStorageKey, tokenUrl);
    } else if (tokenLocal) {
      tokenInput.value = tokenLocal;
    }

    async function enviarComando() {
      const comando = cmd.value.trim();
      if (!comando) return;
      status.textContent = "Enviando...";
      send.disabled = true;
      try {
        const token = tokenInput.value.trim();
        if (token) {
          window.localStorage.setItem(tokenStorageKey, token);
          window.localStorage.setItem(legacyTokenStorageKey, token);
        }
        const r = await fetch("/comando", {
          method: "POST",
          headers: {
            "Content-Type":"application/json",
            ...(token ? { "Authorization": `Bearer ${token}`, "X-Uriel-Token": token, "X-uriel-Token": token } : {})
          },
          body: JSON.stringify({comando, falar: falar.checked})
        });
        const data = await r.json();
        if (!r.ok) throw new Error(data.detail || "Falha na requisicao.");
        resp.textContent = data.resposta || "(sem resposta)";
        cmd.value = "";
        status.textContent = "OK";
      } catch (e) {
        resp.textContent = "Erro ao enviar comando.";
        status.textContent = String(e);
      } finally {
        send.disabled = false;
      }
    }

    send.addEventListener("click", enviarComando);
    cmd.addEventListener("keydown", (e) => {
      if (e.key === "Enter") enviarComando();
    });
  </script>
</body>
</html>
"""


MAX_FALHAS_TOKEN = 5
JANELA_BLOQUEIO_S = 300


class ComandoRequest(BaseModel):
    comando: str
    falar: bool = False
    client_id: Optional[str] = None


class ComandoResponse(BaseModel):
    resposta: str
    fala: str


def criar_api_app(
    processar_comando_uriel: Callable[[str, bool], Dict[str, str]],
    api_lock: Lock,
    token: Optional[str] = None,
) -> FastAPI:
    api_app = FastAPI(title=f"{APP_NAME} Remote API", version="1.0.0")
    token = (token or "").strip()
    if not token:
        raise ValueError("A API remota exige um token de autenticacao.")
    event_hub = SyncEventHub()
    api_app.state.event_hub = event_hub

    cors_origins = [
        origin.strip()
        for origin in (
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        )
        if origin.strip()
    ]
    extra_origins = (os.getenv("URIEL_CORS_ORIGINS") or "").split(",")
    cors_origins.extend(origin.strip() for origin in extra_origins if origin.strip())
    api_app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def _extrair_token_request(request: Request) -> str:
        auth_header = (request.headers.get("authorization") or "").strip()
        if auth_header.lower().startswith("bearer "):
            return auth_header[7:].strip()
        token_header = (request.headers.get("x-uriel-token") or "").strip()
        if token_header:
            return token_header
        return (request.headers.get("x-uriel-token") or "").strip()

    falhas_por_ip: Dict[str, list[float]] = {}
    falhas_lock = Lock()

    def _ip_cliente(client: Any) -> str:
        return client.host if client else "desconhecido"

    def _bloqueado(ip: str) -> bool:
        agora = time.monotonic()
        with falhas_lock:
            recentes = [t for t in falhas_por_ip.get(ip, []) if agora - t < JANELA_BLOQUEIO_S]
            falhas_por_ip[ip] = recentes
            return len(recentes) >= MAX_FALHAS_TOKEN

    def _registrar_falha(ip: str) -> None:
        with falhas_lock:
            falhas_por_ip.setdefault(ip, []).append(time.monotonic())

    def _token_valido(token_recebido: str, ip: str) -> bool:
        if _bloqueado(ip):
            return False
        if token_recebido and compare_digest(token_recebido, token):
            return True
        _registrar_falha(ip)
        return False

    def _validar_token(request: Request) -> None:
        ip = _ip_cliente(request.client)
        if _bloqueado(ip):
            raise HTTPException(status_code=429, detail="Muitas tentativas. Aguarde alguns minutos.")
        if not _token_valido(_extrair_token_request(request), ip):
            raise HTTPException(status_code=401, detail="Token invalido ou ausente.")

    @api_app.get("/", response_class=HTMLResponse)
    def interface_web() -> str:
        return (
            HTML_INTERFACE.replace("__APP_REMOTE_TITLE__", APP_REMOTE_TITLE)
            .replace("__APP_NAME__", APP_NAME)
            .replace("__APP_WEB_URL__", APP_WEB_URL)
            .replace("__TOKEN_STORAGE_KEY__", APP_TOKEN_STORAGE_KEY)
            .replace("__LEGACY_TOKEN_STORAGE_KEY__", "uriel_token")
        )

    @api_app.get("/health")
    def health() -> Dict[str, str]:
        return {
            "status": "ok",
            "name": APP_NAME,
            "version": APP_VERSION,
            "frontend_url": APP_WEB_URL,
        }

    @api_app.post("/comando", response_model=ComandoResponse)
    def comando_api(payload: ComandoRequest, request: Request) -> Dict[str, str]:
        _validar_token(request)
        with api_lock:
            resultado = processar_comando_uriel(payload.comando, falar=payload.falar)
        event_hub.publish(
            {
                "type": "command",
                "source": "api",
                "client_id": (payload.client_id or "").strip(),
                "command": payload.comando,
                "speak": payload.falar,
                "response": resultado.get("visual", ""),
                "voice": resultado.get("fala", ""),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        return {"resposta": resultado.get("visual", ""), "fala": resultado.get("fala", "")}

    @api_app.websocket("/sync")
    async def sync_socket(websocket: WebSocket) -> None:
        token_recebido = (
            (websocket.query_params.get("token") or "").strip()
            or (websocket.headers.get("authorization") or "").removeprefix("Bearer ").strip()
            or (websocket.headers.get("x-uriel-token") or "").strip()
            or (websocket.headers.get("x-uriel-token") or "").strip()
        )
        if not _token_valido(token_recebido, _ip_cliente(websocket.client)):
            await websocket.close(code=1008)
            return

        await websocket.accept()
        fila = await event_hub.connect()
        try:
            await websocket.send_text(
                json.dumps(
                    {
                        "type": "ready",
                        "name": APP_NAME,
                        "version": APP_VERSION,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                    ensure_ascii=False,
                )
            )
            while True:
                mensagem = await fila.get()
                await websocket.send_text(mensagem)
        except WebSocketDisconnect:
            pass
        finally:
            event_hub.disconnect(fila)

    return api_app


def iniciar_api_remota(api_app: FastAPI, host: str = "127.0.0.1", port: int = 8000) -> None:
    uvicorn.run(api_app, host=host, port=port, log_level="info")
