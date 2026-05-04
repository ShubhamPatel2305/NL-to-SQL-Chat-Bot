import Chat from "../components/Chat";

const AUTHOR_NAME = process.env.NEXT_PUBLIC_AUTHOR_NAME || "Your Name";
const GITHUB_URL = process.env.NEXT_PUBLIC_GITHUB_URL || "https://github.com/your-handle";
const REPO_URL =
  process.env.NEXT_PUBLIC_REPO_URL ||
  "https://github.com/your-handle/langgraph-nl2sql-chinook";

export default function Home() {
  return (
    <main className="min-h-screen flex flex-col">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-4xl mx-auto px-6 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-base font-semibold tracking-tight">
              Chinook NL-to-SQL Agent
            </h1>
            <p className="text-xs text-slate-500 mt-0.5">
              Natural-language SQL over a multi-table SQLite schema.
            </p>
          </div>
          <nav className="flex items-center gap-4 text-sm">
            <a
              href={REPO_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="text-slate-600 hover:text-slate-900 transition-colors"
            >
              Source
            </a>
            <span className="text-slate-300">·</span>
            <a
              href={GITHUB_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="text-slate-600 hover:text-slate-900 transition-colors"
            >
              {AUTHOR_NAME}
            </a>
          </nav>
        </div>
      </header>

      <section className="flex-1 max-w-4xl w-full mx-auto px-6 py-6">
        <Chat />
      </section>

      <footer className="border-t border-slate-200 bg-white">
        <div className="max-w-4xl mx-auto px-6 py-3 text-xs text-slate-500 flex items-center justify-between">
          <span>
            Built by{" "}
            <a
              href={GITHUB_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="hover:text-slate-900 underline-offset-2 hover:underline"
            >
              {AUTHOR_NAME}
            </a>
          </span>
          <span className="font-mono">
            <a
              href={GITHUB_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="hover:text-slate-900"
            >
              {GITHUB_URL.replace("https://", "")}
            </a>
          </span>
        </div>
      </footer>
    </main>
  );
}
