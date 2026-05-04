const BACKEND_URL =
  process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

export type HistoryItem = { message: string; is_assistant: boolean };

export type ChatRequest = {
  query: string;
  session_id?: string;
  history?: HistoryItem[];
};

export type ChatResponse = {
  output: string;
  sql: string | null;
  query_id: string;
  route: string;
};

export async function sendChat(req: ChatRequest): Promise<ChatResponse> {
  const res = await fetch(`${BACKEND_URL}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Backend error (${res.status}): ${text || res.statusText}`);
  }
  return res.json();
}

export async function sendFeedback(
  queryId: string,
  kind: "approve" | "reject"
): Promise<void> {
  const res = await fetch(`${BACKEND_URL}/api/feedback/${kind}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query_id: queryId }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Feedback error (${res.status}): ${text}`);
  }
}
