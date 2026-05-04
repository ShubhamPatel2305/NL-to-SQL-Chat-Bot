import json
import re
from pathlib import Path
from threading import Lock

import yaml


_STOPWORDS = {
    "a", "an", "and", "the", "of", "in", "on", "is", "are", "was", "were",
    "to", "for", "by", "with", "what", "how", "many", "show", "list", "give",
    "me", "all", "do", "does", "did", "have", "has", "had", "be", "been",
    "this", "that", "these", "those", "from", "as", "at", "or", "tell",
}


def tokenize(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {t for t in tokens if t not in _STOPWORDS and len(t) > 1}


class FewShotStore:
    def __init__(self, seed_path: Path, approved_path: Path, rejected_path: Path):
        self.seed_path = seed_path
        self.approved_path = approved_path
        self.rejected_path = rejected_path
        self._lock = Lock()
        self._examples: list[dict] = []
        self._load()

    def _load(self) -> None:
        examples: list[dict] = []
        if self.seed_path.exists():
            with open(self.seed_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or []
                for item in data:
                    if item.get("question") and item.get("sql"):
                        examples.append({
                            "question": item["question"],
                            "sql": item["sql"],
                            "tokens": tokenize(item["question"]),
                        })
        if self.approved_path.exists():
            try:
                with open(self.approved_path, "r", encoding="utf-8") as f:
                    data = json.load(f) or []
                for item in data:
                    if item.get("question") and item.get("sql"):
                        examples.append({
                            "question": item["question"],
                            "sql": item["sql"],
                            "tokens": tokenize(item["question"]),
                        })
            except Exception:
                pass
        self._examples = examples

    def retrieve(self, question: str, top_k: int = 3) -> list[dict]:
        qt = tokenize(question)
        if not qt or not self._examples:
            return []
        scored: list[tuple[float, dict]] = []
        for ex in self._examples:
            overlap = len(qt & ex["tokens"])
            union = len(qt | ex["tokens"]) or 1
            score = overlap / union
            if score >= 0.15:
                scored.append((score, ex))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [{"question": ex["question"], "sql": ex["sql"]} for _, ex in scored[:top_k]]

    def add_approved(self, question: str, sql: str, query_id: str) -> None:
        self._append_to_file(self.approved_path, {
            "query_id": query_id,
            "question": question,
            "sql": sql,
            "status": "approved",
        })
        with self._lock:
            self._examples.append({
                "question": question,
                "sql": sql,
                "tokens": tokenize(question),
            })

    def add_rejected(self, question: str, sql: str, query_id: str) -> None:
        self._append_to_file(self.rejected_path, {
            "query_id": query_id,
            "question": question,
            "sql": sql,
            "status": "rejected",
        })

    def _append_to_file(self, path: Path, entry: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            entries: list[dict] = []
            if path.exists():
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        entries = json.load(f) or []
                except Exception:
                    entries = []
            entries.append(entry)
            tmp = path.with_suffix(path.suffix + ".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(entries, f, indent=2)
            tmp.replace(path)


def format_few_shot(matches: list[dict], max_chars: int = 1200) -> str:
    if not matches:
        return ""
    lines = ["VERIFIED PAST EXAMPLES (use as reference patterns; adapt to current question):"]
    used = sum(len(line) for line in lines)
    for m in matches:
        block = f"\nQ: {m['question']}\nSQL: {m['sql']}"
        if used + len(block) > max_chars:
            break
        lines.append(block)
        used += len(block)
    return "\n".join(lines) + "\n\n"
