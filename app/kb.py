"""知识库加载与检索：字符级 BM25 + 标签加权，纯 Python 实现，无需额外依赖。"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from functools import lru_cache

from .config import KB_PATH

_TOKEN = re.compile(r"[\u4e00-\u9fa5]|[A-Za-z]+|\d+")


def tokenize(text: str) -> list[str]:
    """中文按字切分，英文与数字按词切分，再补二元组以增强中文短语匹配。"""
    raw = _TOKEN.findall(text.lower())
    grams = list(raw)
    cjk = [t for t in raw if len(t) == 1 and "\u4e00" <= t <= "\u9fa5"]
    grams += [cjk[i] + cjk[i + 1] for i in range(len(cjk) - 1)]
    return grams


class KB:
    def __init__(self, docs: list[dict]):
        self.docs = docs
        self.df: Counter = Counter()
        self.tfs: list[Counter] = []
        for d in docs:
            text = " ".join([d["title"], " ".join(d.get("tags", [])), d["content"]])
            tf = Counter(tokenize(text))
            self.tfs.append(tf)
            for w in tf:
                self.df[w] += 1
        self.n = len(docs)
        self.avg_len = sum(sum(tf.values()) for tf in self.tfs) / max(self.n, 1)

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        q = Counter(tokenize(query))
        k1, b = 1.5, 0.75
        scored = []
        for i, doc in enumerate(self.docs):
            tf = self.tfs[i]
            dl = sum(tf.values())
            s = 0.0
            for w, qn in q.items():
                if w not in tf:
                    continue
                idf = math.log(1 + (self.n - self.df[w] + 0.5) / (self.df[w] + 0.5))
                f = tf[w]
                s += qn * idf * f * (k1 + 1) / (f + k1 * (1 - b + b * dl / self.avg_len))
            # 标签命中给一点额外权重
            for tag in doc.get("tags", []):
                if tag.lower() in query.lower():
                    s += 1.5
            if s > 0:
                scored.append((s, doc))
        scored.sort(key=lambda x: -x[0])
        return [{"id": d["id"], "title": d["title"], "source": d["source"],
                 "content": d["content"], "score": round(s, 4)}
                for s, d in scored[:top_k]]


@lru_cache(maxsize=1)
def load_kb() -> KB:
    data = json.loads(KB_PATH.read_text(encoding="utf-8"))
    return KB(data["docs"])
