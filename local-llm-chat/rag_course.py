"""RAG v3：从演示文档换成课程资料（文件版 + 可连续提问）。

和 v2 的区别只有三处，核心链路没变：
1. 资料不再写死在代码里，改成读同目录的 course.txt
2. 按段落切块（一段一个知识点；固定 300 字会把多个知识点揉在一起稀释语义）
3. 从问一句就退出，改成循环提问，输入 q 退出

运行：先确认 Ollama 在运行，再 python rag_course.py
"""
import json
from pathlib import Path

import httpx

OLLAMA = "http://127.0.0.1:11434"
COURSE_FILE = Path(__file__).with_name("course.txt")


# ---------- 第 1 步：文档切分（和 v2 同一个函数，只是参数变大） ----------
def split_text(text: str) -> list[str]:
    """按空行分段切块：一段一个知识点，块的边界对齐知识点的边界。"""
    chunks = []
    for para in text.split("\n\n"):
        para = para.strip()
        if para:
            chunks.append(para)
    return chunks


# ---------- 第 2 步：向量化（bge-m3，和 v2 一模一样） ----------
def embed(text: str) -> list[float]:
    resp = httpx.post(
        f"{OLLAMA}/api/embed",
        json={"model": "bge-m3", "input": text},
        timeout=60, trust_env=False,
    )
    resp.raise_for_status()
    return resp.json()["embeddings"][0]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


# ---------- 第 3 步：检索 top_k（和 v2 一模一样） ----------
def retrieve(question, chunks, chunk_vecs, top_k=3):
    q_vec = embed(question)
    scored = [(cosine(q_vec, v), i) for i, v in enumerate(chunk_vecs)]
    scored.sort(reverse=True)
    return [(chunks[i], round(score, 3)) for score, i in scored[:top_k]]


# ---------- 第 4 步：拼提示词（防编造，和 v2 一模一样） ----------
def build_prompt(question: str, hits) -> str:
    context = "\n".join(f"[{i + 1}] {c}" for i, (c, _) in enumerate(hits))
    return (
        "你是一个问答助手。只根据下面提供的资料回答问题，"
        "资料里没有的内容就说「资料中没有提到」，不要自己编。\n\n"
        f"资料：\n{context}\n\n问题：{question}\n回答："
    )


# ---------- 第 5 步：流式回答（和 v2 一模一样） ----------
def stream_answer(prompt: str):
    payload = {
        "model": "qwen3:8b",
        "messages": [{"role": "user", "content": prompt}],
        "stream": True,
        "think": False,
    }
    try:
        with httpx.stream(
            "POST", f"{OLLAMA}/api/chat",
            json=payload, timeout=120, trust_env=False,
        ) as resp:
            for line in resp.iter_lines():
                if not line:
                    continue
                data = json.loads(line)
                print(data["message"]["content"], end="", flush=True)
    except httpx.ConnectError:
        print("[连不上 Ollama，先确认它在运行]")
    print()


if __name__ == "__main__":
    document = COURSE_FILE.read_text(encoding="utf-8")
    chunks = split_text(document)
    print(f"正在建库：{COURSE_FILE.name} 共 {len(document)} 字，切成 {len(chunks)} 块……")
    chunk_vecs = [embed(c) for c in chunks]
    print(f"建库完成，向量维度 {len(chunk_vecs[0])}。输入问题回车，输入 q 退出。\n")

    while True:
        question = input("问题：").strip()
        if question.lower() in {"q", "quit", "exit"}:
            break
        if not question:
            continue
        hits = retrieve(question, chunks, chunk_vecs, top_k=3)
        print("检索到的资料：")
        for chunk, score in hits:
            preview = chunk.replace("\n", " ")[:80]
            print(f"  [{score}] {preview}……")
        print("\n模型回答：")
        stream_answer(build_prompt(question, hits))
        print()
