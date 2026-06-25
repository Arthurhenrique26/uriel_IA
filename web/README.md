# Uriel Web

Frontend moderno do Uriel com Next.js, Tailwind CSS e TypeScript.

## Desenvolvimento

```bash
cd web
npm install
npm run dev
```

## Configuracao

Crie `web/.env.local` com:

```bash
NEXT_PUBLIC_URIEL_API_URL=http://127.0.0.1:8000
```

O backend Python continua em `src/uriel`, e esta interface conversa com a rota `POST /comando`.
