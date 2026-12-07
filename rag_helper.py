from dataclasses import dataclass
import math
import re
from pathlib import Path


DEFAULT_KNOWLEDGE_PATH = Path(__file__).resolve().parent / "knowledge" / "finance_guide.md"


@dataclass
class KnowledgeChunk:
    """单条知识库片段，保存标题、正文及预处理好的词集合。"""

    title: str
    content: str
    title_tokens: set[str]
    content_tokens: set[str]


class KnowledgeBase:
    """轻量级本地知识库：负责按标题切片、构建词频索引并执行 IDF 检索。"""

    def __init__(self, file_path: Path = DEFAULT_KNOWLEDGE_PATH):
        self.file_path = file_path
        self.chunks: list[KnowledgeChunk] = self._load_chunks()
        self.doc_freq: dict[str, int] = self._build_doc_freq()

    @property
    def chunk_count(self) -> int:
        return len(self.chunks)

    @staticmethod
    def extract_tokens(text: str) -> set[str]:
        """提取英文/数字词以及中文二字切片（2-gram），用于轻量级关键词匹配。"""
        lowered = text.lower()
        tokens = set()

        ascii_words = re.findall(r"[a-z0-9]+", lowered)
        for word in ascii_words:
            tokens.add(word)

        chinese_runs = re.findall(r"[\u4e00-\u9fff]+", lowered)
        for run in chinese_runs:
            if len(run) == 1:
                tokens.add(run)
            else:
                for i in range(len(run) - 1):
                    bigram = run[i : i + 2]
                    tokens.add(bigram)

        return tokens

    def _load_chunks(self) -> list[KnowledgeChunk]:
        """按二级标题 `## ` 切分知识库文档，返回 KnowledgeChunk 列表。"""
        if not self.file_path.exists():
            return []

        raw_text = self.file_path.read_text(encoding="utf-8").strip()
        if not raw_text:
            return []

        if raw_text.startswith("## "):
            sections = raw_text.split("\n## ")
        else:
            parts = raw_text.split("\n## ")
            sections = parts[1:]

        chunks = []
        for section in sections:
            cleaned = section.strip()
            if cleaned.startswith("## "):
                cleaned = cleaned[3:].strip()
            if not cleaned:
                continue

            lines = cleaned.splitlines()
            title = lines[0].strip()
            content = f"## {cleaned}"
            chunks.append(
                KnowledgeChunk(
                    title=title,
                    content=content,
                    title_tokens=self.extract_tokens(title),
                    content_tokens=self.extract_tokens(content),
                )
            )

        return chunks

    def _build_doc_freq(self) -> dict[str, int]:
        """统计每个词在多少个片段中出现过。"""
        doc_freq: dict[str, int] = {}
        for chunk in self.chunks:
            all_tokens = chunk.title_tokens | chunk.content_tokens
            for token in all_tokens:
                doc_freq[token] = doc_freq.get(token, 0) + 1
        return doc_freq

    def search(self, query: str, top_k: int = 3) -> dict:
        """在已加载的知识库片段中检索最相关的 top_k 条内容。"""
        query_tokens = self.extract_tokens(query)
        if not self.chunks or not query_tokens:
            return {
                "query": query,
                "matched_count": 0,
                "results": [],
            }

        total_chunks = self.chunk_count
        scored_results = []

        for chunk in self.chunks:
            score = 0.0
            for token in query_tokens:
                df = self.doc_freq.get(token, 0)
                if df == 0:
                    continue

                # 越稀有的词（只在少数片段出现）权重越高
                idf = math.log((total_chunks + 1) / (df + 1)) + 1.0

                if token in chunk.title_tokens:
                    score += 2.0 * idf
                elif token in chunk.content_tokens:
                    score += 1.0 * idf

            if score > 0:
                scored_results.append(
                    {
                        "title": chunk.title,
                        "score": round(score, 2),
                        "content": chunk.content,
                    }
                )

        scored_results.sort(key=lambda item: item["score"], reverse=True)
        top_results = scored_results[:top_k]

        return {
            "query": query,
            "matched_count": len(top_results),
            "results": top_results,
        }


def search_finance_knowledge(query: str, top_k: int = 3) -> dict:
    """兼容原有函数调用入口：创建 KnowledgeBase 并执行检索。"""
    kb = KnowledgeBase()
    return kb.search(query, top_k=top_k)


if __name__ == "__main__":
    kb = KnowledgeBase()
    print(f"已加载知识库片段数：{kb.chunk_count}")

    test_queries = [
        "买网课和技术书算哪个分类",
        "看电影顺带买爆米花和奶茶算什么",
        "月度预算怎么科学分配 50/30/20",
        "购物预算超支了怎么办",
    ]

    for q in test_queries:
        print("=" * 50)
        print(f"查询：{q}")
        res = kb.search(q, top_k=2)
        for idx, item in enumerate(res["results"], start=1):
            print(f"  Top {idx} [{item['score']}] -> {item['title']}")
