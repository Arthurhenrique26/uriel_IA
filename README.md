# Uriel Assistant

Uriel e um assistente de inteligencia artificial open-source que combina interacao por voz, automacao do computador e ferramentas cientificas em uma unica plataforma.

## Funcionalidades

- Interacao por voz com Whisper, TTS por Piper/ElevenLabs e controle pela UI.
- Chat desktop em tempo real com copia de resposta, anexos e pre-visualizacao de imagens.
- Nova interface web moderna em `web/`, feita com Next.js, Tailwind CSS e TypeScript.
- Automacao WhatsApp Web com envio de audio, mensagens e arquivos.
- Automacao do sistema operacional para abrir apps, executar comandos, buscar na web e organizar arquivos.
- API remota (FastAPI) para controlar o Uriel pelo celular ou por outros dispositivos.
- CAD/3D, calculos avancados, clima, geolocalizacao e memoria de arquivos.
- Configuracao de voz, modelos LLM e inicializacao com Windows pela interface.

## Interface

![Interface principal do Uriel](docs/images/interface-principal.jpg)

## Frontend novo

O novo caminho visual do Uriel fica em `web/`.

```bash
cd web
cp .env.example .env.local
npm install
npm run dev
```

O frontend conversa com a API Python em `POST /comando` e usa `NEXT_PUBLIC_URIEL_API_URL` para apontar para o backend.

## Estrutura do projeto

```
.
+- src/
¦  +- uriel/
¦     +- __main__.py
¦     +- main.py
¦     +- core/
¦     +- app/
+- web/
¦  +- app/
¦  +- components/
¦  +- lib/
¦  +- package.json
+- scripts/
¦  +- whatsapp/
¦     +- teste.js
+- configs/
¦  +- apps.json
¦  +- groq_api_key.txt
¦  +- remote_api_token.txt
+- data/
¦  +- audios_temp/
¦  +- json/
¦  +- models/
¦  +- wwebjs_logs/
+- assets/
¦  +- piper/
+- requirements.txt
+- package.json
+- package-lock.json
```

## Como executar

### Entry point

```bash
python run_uriel.py
```

O `run_uriel.py` continua funcionando como compatibilidade.

### Python

```bash
pip install -r requirements.txt
python -m uriel
```

### Web

```bash
cd web
cp .env.example .env.local
npm install
npm run dev
```

### WhatsApp Web

O servidor `teste.js` inicia quando necessario. Ele usa `scripts/whatsapp/teste.js` e grava logs em `data/wwebjs_logs`.

Para rodar manualmente:

```bash
node scripts/whatsapp/teste.js
```

## Configuracao

- `configs/apps.json`: apps registrados
- `configs/groq_api_key.txt`: API key
- `configs/remote_api_token.txt`: token remoto
- `data/json/*.json`: configs do app, LLM e voz
- `json/voice_config.example.json`: exemplo seguro de configuracao de voz

Variaveis de ambiente:

- `URIEL_WWEBJS_DIR` padrao: `scripts/whatsapp`
- `URIEL_CHROME_PROFILE_DIR` padrao: `data/chrome_profile`
- `URIEL_DATA_DIR` padrao: `data`
- `URIEL_CORS_ORIGINS`: origens liberadas para o frontend separado, separadas por virgula
- `NEXT_PUBLIC_URIEL_API_URL`: URL da API Python usada pelo frontend web

## Observacoes

- Pastas `data/` e `dist/` sao artefatos locais e ficam fora do git.
- Nunca commite chaves reais ou tokens em JSON/TXT.
- Para CAD/3D, configure as bibliotecas em `G:\bibliotecas`.
- O entrypoint recomendado e `main_entry.py`; `main.py` agora e compatibilidade.
