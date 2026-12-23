"""檢索評估：用 golden_qa.md 標註的條文算 Hit / Recall / 全中率 / MRR，結果寫進 EVALUATION.md。

執行：python -m tests.eval_retrieval（不呼叫 LLM，不需要 API Key）
"""
import re
from pathlib import Path
from retrieval.bm25 import BM25Retriever
from retrieval.chunker import chunk_document
from models.chunk import Source
from services.document_service import DocumentService
from services.rag_service import RAGService
from settings import DOCUMENTS_DIR, ROOT

FILES = {"G": "gym_contract.md", "I": "insurance_policy.md"}
KS = (1, 3, 4, 5, 6, 7, 8)
DIGITS = "一二三四五六七八九"


def parse_clauses(text: str) -> set[str]:
    """「第一、七條」「第三至六條」→ {"一", "七"}、{"三", "四", "五", "六"}"""
    body = text.strip().removeprefix("第").removesuffix("條")
    if "至" in body:
        start, end = (DIGITS.index(x) for x in body.split("至"))
        return set(DIGITS[start:end + 1])
    return set(body.split("、"))


def load_questions(path: Path) -> list[dict]:
    questions = []
    for block in re.split(r"^### ", path.read_text(encoding="utf-8"), flags=re.M)[1:]:
        block = block.split("\n## ")[0]
        qid, name = block.splitlines()[0].split("　", 1)
        clauses = re.search(r"\*\*條文\*\*：(第[^。]*條)。", block)
        questions.append({"id": qid, "name": name, "question": re.search(r"\*\*問\*\*：(.*)", block).group(1),
                          "file": FILES[qid[0]], "gold": parse_clauses(clauses.group(1)) if clauses else set()})
    return questions


def clause_of(chunk) -> str | None:
    match = re.search(r"第([一二三四五六七八九])條", chunk.section)
    return match.group(1) if match else None


def evaluate() -> tuple[list[dict], int, int]:
    documents = DocumentService(DOCUMENTS_DIR).list_documents()
    chunks = [chunk for document in documents for chunk in chunk_document(document)]
    retriever = BM25Retriever()
    retriever.build_index(chunks)
    available = {(c.file, clause_of(c)) for c in chunks}
    rows = []
    for item in load_questions(ROOT / "tests" / "golden_qa.md"):
        if not item["gold"]:
            continue  # 文件沒寫答案的題目沒有正確條文，不列入檢索指標
        missing = [c for c in item["gold"] if (item["file"], c) not in available]
        assert not missing, f"{item['id']} 標註的條文不存在：{missing}"
        ranked = [(c.file, clause_of(c)) for c in retriever.retrieve(item["question"], len(chunks))]
        ranks = {clause: next((i for i, hit in enumerate(ranked, 1) if hit == (item["file"], clause)), None)
                 for clause in sorted(item["gold"], key=DIGITS.index)}
        lengths = {k: len(RAGService.build_prompt(item["question"], tuple(
            Source(i, c) for i, c in enumerate(retriever.retrieve(item["question"], k), 1)))) for k in KS}
        rows.append({**item, "ranks": ranks, "lengths": lengths})
    return rows, len(chunks), len(documents)


def metrics(rows: list[dict], k: int) -> tuple[float, float, float]:
    found = [sum(rank is not None and rank <= k for rank in r["ranks"].values()) for r in rows]
    total = [len(r["ranks"]) for r in rows]
    n = len(rows)
    return (sum(f > 0 for f in found) / n, sum(f / t for f, t in zip(found, total)) / n,
            sum(f == t for f, t in zip(found, total)) / n)


def extra(rows: list[dict], k: int) -> float:
    """平均每題有幾段是答題用不到的。"""
    return sum(k - sum(rank is not None and rank <= k for rank in r["ranks"].values()) for r in rows) / len(rows)


def mrr(rows: list[dict]) -> float:
    return sum(1 / min(ranks) if (ranks := [x for x in r["ranks"].values() if x]) else 0 for r in rows) / len(rows)


def summary_table(rows: list[dict]) -> str:
    lines = ["| K | Hit@K | Recall@K | 全中率@K | 多餘段落 | 提示詞平均字數 |", "|---:|---:|---:|---:|---:|---:|"]
    lines += [f"| {k} | " + " | ".join(f"{value:.1%}" for value in metrics(rows, k))
              + f" | {extra(rows, k):.1f} | {sum(r['lengths'][k] for r in rows) / len(rows):,.0f} |" for k in KS]
    return "\n".join(lines)


def report(rows: list[dict], chunk_count: int, document_count: int) -> str:
    ceiling = sum(1 / len(r["ranks"]) for r in rows) / len(rows)
    details = []
    for r in rows:
        ranks = "、".join(f"第{c}條：{rank or '未找到'}" for c, rank in r["ranks"].items())
        worst = max((rank or 10 ** 6) for rank in r["ranks"].values())
        details.append(f"| {r['id']} | {r['name']} | {ranks} | {worst if worst < 10 ** 6 else '—'} |")
    llm_results = (ROOT / "tests" / "llm_results.md").read_text(encoding="utf-8").strip()  # 實測紀錄，手動維護
    return f"""# 評估結果

由 `python -m tests.eval_retrieval` 產生，請不要手動修改；問答結果是實測紀錄，要改請改 `tests/llm_results.md`。

{llm_results}

## 檢索評估

這裡只評估「有沒有找到該看的條文」，不評估 LLM 的回答。

- 檢索方法：BM25（單字加雙字詞，沒有向量模型）
- 知識庫：{document_count} 份文件、{chunk_count} 個段落
- 題目：[黃金問答集](tests/golden_qa.md) 中有標註條文的 {len(rows)} 題；文件沒寫答案的題目不列入

### 消融實驗：Top K 要設多少

只改 Top K，其他都不變。採用 **6**：條文剛好全部找齊；7 和 8 的指標沒有再變好，只多了用不到的段落和 Token。

MRR：**{mrr(rows):.3f}**

{summary_table(rows)}

- **Hit@K**：前 K 段裡至少有一條正確條文的題目比例。
- **Recall@K**：每題需要的條文有幾成出現在前 K 段，再取各題平均。
- **全中率@K**：需要的條文全部出現在前 K 段的題目比例。跨條文的計算題要全中才有機會答對。
- **多餘段落**：平均每題有幾段是答題用不到的。
- **提示詞平均字數**：送給模型的完整提示詞字數，用來估計 Token 用量，不是實際的 Token 數。
- **MRR**：第一條正確條文排名的倒數，取各題平均；1 代表每題都排第一。

很多題需要 2 到 4 條條文，只看 1 段不可能全找到，所以 Recall@1 的理論上限是 {ceiling:.1%}。

### 各題排名

| 題號 | 題目 | 各條文的排名 | 全中需要的 K |
|---|---|---|---:|
{chr(10).join(details)}

## 限制

題數少，題目、標註和示範文件都是同一個來源編的，知識庫也很小。這些數字適合比較設定（例如 Top K）的差別，不代表在真實文件上的表現。
"""


if __name__ == "__main__":
    result = evaluate()
    (ROOT / "EVALUATION.md").write_text(report(*result), encoding="utf-8")
    print(f"MRR {mrr(result[0]):.3f}\n{summary_table(result[0])}\n已寫入 EVALUATION.md")
