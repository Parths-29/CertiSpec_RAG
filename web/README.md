# CertiSpec-RAG Web Frontend

Minimalist brutalist frontend for **CertiSpec-RAG**, built with Vite, React, TypeScript, React Router, and plain CSS (`#0B1F3A` navy + `#F3ECDD` cream).

## Run locally

```bash
cd web
npm install
npm run dev
```

Open `http://localhost:5173`.

## Production build

```bash
cd web
npm run build
```

## Switching from mock data to the real FastAPI backend

All API requests flow through `src/api/client.ts` and conform to `../docs/api_contract.md` (`POST /ask`, `GET /health`, `POST /eval`).

By default (`VITE_USE_MOCK` unset or `"true"`), `/ask` resolves against deterministic typed mock data in `src/mocks/askMocks.ts`.

To point the UI at the live FastAPI backend:

1. Create `web/.env.local` (see `web/.env.example`):

   ```env
   VITE_USE_MOCK=false
   VITE_API_BASE_URL=http://localhost:8000
   ```

2. Start the backend server from the repo root (ensuring CORS allows `http://localhost:5173`, or proxy `/ask` in `vite.config.ts`).
3. Restart `npm run dev`.

> Note: Until the backend endpoints in `api/app.py` are implemented, `POST /ask` and `POST /eval` return HTTP `501 Not implemented`, which the UI surfaces in the error banner on `/ask`.
