import math
import re
from pathlib import Path


DEFAULT_KNOWLEDGE_PATH = Path(__file__).resolve().parent / "knowledge" / "finance_guide.md"


def load_knowledge_chunks(file_path: Path = DEFAULT_KNOWLEDGE_PATH) -> list[dict]:
    """按二级标题 `## ` 切分知识库文档，返回片段列表。"""
    if not file_path.exists():
        return []

    raw_text = file_path.read_text(encoding="utf-8").strip()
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
            {
                "title": title,
                "content": content,
            }
        )

    return chunks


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


def search_finance_knowledge(query: str, top_k: int = 3) -> dict:
    """在个人理财与记账分类知识库中检索最相关的片段。"""
    chunks = load_knowledge_chunks()
    query_tokens = extract_tokens(query)

    if not chunks or not query_tokens:
        return {
            "query": query,
            "matched_count": 0,
            "results": [],
        }

    prepared_chunks = []
    doc_freq: dict[str, int] = {}

    for chunk in chunks:
        title_tokens = extract_tokens(chunk["title"])
        content_tokens = extract_tokens(chunk["content"])
        all_tokens = title_tokens | content_tokens

        for token in all_tokens:
            doc_freq[token] = doc_freq.get(token, 0) + 1

        prepared_chunks.append(
            {
                "title": chunk["title"],
                "content": chunk["content"],
                "title_tokens": title_tokens,
                "content_tokens": content_tokens,
            }
        )

    total_chunks = len(prepared_chunks)
    scored_results = []

    for item in prepared_chunks:
        score = 0.0
        for token in query_tokens:
            df = doc_freq.get(token, 0)
            if df == 0:
                continue

            # 越稀有的词（只在少数片段出现）权重越高
            idf = math.log((total_chunks + 1) / (df + 1)) + 1.0

            if token in item["title_tokens"]:
                score += 2.0 * idf
            elif token in item["content_tokens"]:
                score += 1.0 * idf

        if score > 0:
            scored_results.append(
                {
                    "title": item["title"],
                    "score": round(score, 2),
                    "content": item["content"],
                }
            )

    scored_results.sort(key=lambda item: item["score"], reverse=True)
    top_results = scored_results[:top_k]

    return {
        "query": query,
        "matched_count": len(top_results),
        "results": top_results,
    }


if __name__ == "__main__":
    test_queries = [
        "买网课和技术书算哪个分类",
        "看电影顺带买爆米花和奶茶算什么",
        "月度预算怎么科学分配 50/30/20",
        "购物预算超支了怎么办",
    ]

    for q in test_queries:
        print("=" * 50)
        print(f"查询：{q}")
        res = search_finance_knowledge(q, top_k=2)
        for idx, item in enumerate(res["results"], start=1):
            print(f"  Top {idx} [{item['score']}] -> {item['title']}")
