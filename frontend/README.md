# frontend

Next.js 14 (App Router) chat UI for the Chinook NL-to-SQL agent. Tailwind for styling, `react-markdown` + `remark-gfm` for rendering tables in agent responses. No other UI libraries.

## Layout

```
frontend/
├── app/
│   ├── layout.tsx     root layout, metadata
│   ├── page.tsx       header + chat slot + footer (your branding lives here)
│   └── globals.css    Tailwind base + minimal markdown styles
├── components/
│   └── Chat.tsx       message list, input, SQL viewer, feedback buttons
├── lib/
│   └── api.ts         backend fetch wrappers
└── .env.example
```

## Setup

1. Install deps:

   ```bash
   npm install
   ```

2. Copy env file and personalise the branding:

   ```bash
   cp .env.example .env.local
   ```

   Open `.env.local` and replace `Your Name` / `your-handle` with yours.

3. Run dev server:

   ```bash
   npm run dev
   ```

   Visit http://localhost:3000.

The backend must be running at the URL set in `NEXT_PUBLIC_BACKEND_URL` (default `http://localhost:8000`).

## Notes

- Branding (your name, GitHub link, repo link) is read from `NEXT_PUBLIC_*` env vars at build time.
- Sessions are tracked client-side; a new session id is generated per page load. Refreshing the page starts a fresh conversation, which clears follow-up context on the backend's TTL cache.
