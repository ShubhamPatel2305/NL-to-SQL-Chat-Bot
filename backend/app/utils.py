import re
import time
import threading
from collections import OrderedDict
from typing import Any


class TTLCache:
    def __init__(self, ttl_seconds: int, maxsize: int = 500):
        self.ttl = ttl_seconds
        self.maxsize = maxsize
        self._data: OrderedDict = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: Any) -> Any:
        now = time.time()
        with self._lock:
            item = self._data.get(key)
            if not item:
                return None
            if item["expires_at"] < now:
                self._data.pop(key, None)
                return None
            self._data.move_to_end(key)
            return item["value"]

    def set(self, key: Any, value: Any) -> None:
        with self._lock:
            self._data.pop(key, None)
            self._data[key] = {"value": value, "expires_at": time.time() + self.ttl}
            while len(self._data) > self.maxsize:
                self._data.popitem(last=False)


_CONV_PATTERNS = [
    (
        r"^(hi+|hello+|hey+|howdy|yo+|hola)$",
        "Hi! Ask me anything about the Chinook music store data — try \"top 5 selling artists\" or \"how many invoices were issued in 2010\".",
    ),
    (
        r"^(thanks?|thank\s*you|ty|thx|thnx|cheers)$",
        "You're welcome. Anything else?",
    ),
    (
        r"^(bye+|goodbye|see\s*ya|cya)$",
        "See you later.",
    ),
    (
        r"^(ok+|okay|got\s*it|cool|nice|great|sounds?\s*good)$",
        "Got it. Let me know if you want to query something else.",
    ),
    (
        r"^(help|what\s*can\s*you\s*do|who\s*are\s*you)$",
        "I can answer questions about the Chinook music store database — albums, artists, invoices, customers, tracks, genres. Just ask in plain English.",
    ),
]


def check_conversational(query: str) -> tuple[bool, str]:
    q = query.strip().lower()
    q = re.sub(r"\s+", " ", q)
    q = re.sub(r"[^a-z0-9\s]", "", q).strip()
    if not q:
        return True, _CONV_PATTERNS[0][1]
    for pattern, response in _CONV_PATTERNS:
        if re.fullmatch(pattern, q):
            return True, response
    return False, ""
