"""RAG 完整链路演示：切分 -> 向量化 -> 检索 -> 拼提示词 -> 流式回答。

向量化是玩具版（两字片段哈希，只看字面重叠），先把整条链跑通；
下一步换真 embedding 模型 bge-m3 时，只替换 embed() 一个函数。
"""
import hashlib
import json
import math

import httpx

# ---------- 第 1 步：文档切分 ----------
def split_text(text: str, chunk_size: int = 60, overlap: int = 12) -> list[str]:
    """把长文本切成小块，相邻块重叠 overlap 个字，防止话被切断。"""
    chunks = []
    step = chunk_size - overlap
    for start in range(0, len(text), step):
        chunks.append(text[start:start + chunk_size])
        if start + chunk_size >= len(text):
            break
    return chunks

# ---------- 第 2 步：向量化（玩具版） ----------
DIM = 128

def embed(text: str) -> list[float]:
    """把文字变成 128 维向量。玩具版只看字面，真模型才懂语义。"""
    vec = [0.0] * DIM
    for i in range(len(text) - 1):
        bigram = text[i:i + 2]
        idx = int(hashlib.md5(bigram.encode()).hexdigest(), 16) % DIM
        vec[idx] += 1.0
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]

def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))

# ---------- 第 3 步：检索 top_k ----------
def retrieve(question, chunks, chunk_vecs, top_k=2):
    q_vec = embed(question)  # 问题也转成向量，进同一个空间
    scored = [(cosine(q_vec, v), i) for i, v in enumerate(chunk_vecs)]
    scored.sort(reverse=True)
    return [(chunks[i], round(score, 3)) for score, i in scored[:top_k]]

# ---------- 第 4 步：拼提示词 ----------
def build_prompt(question: str, hits) -> str:
    context = "\n".join(f"[{i + 1}] {c}" for i, (c, _) in enumerate(hits))
    return (
        "你是一个问答助手。只根据下面提供的资料回答问题，"
        "资料里没有的内容就说「资料中没有提到」，不要自己编。\n\n"
        f"资料：\n{context}\n\n问题：{question}\n回答："
    )

# ---------- 第 5 步：发给 Ollama，流式打印 ----------
def stream_answer(prompt: str):
    payload = {
        "model": "qwen3:8b",
        "messages": [{"role": "user", "content": prompt}],
        "stream": True,
        "think": False,
    }
    try:
        with httpx.stream(
            "POST", "http://127.0.0.1:11434/api/chat",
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
    # 资料：先用天津介绍当演示文档，以后换成你的课程资料
    document = (
        "天津是华北的港口城市，海河穿城而过。"
        "煎饼果子是天津的招牌早餐，绿豆面摊的饼皮裹着油条或薄脆。"
        "五大道有许多小洋楼，适合慢慢逛。"
        "天津之眼是建在桥上的摩天轮，晚上亮灯后很好看。"
        "狗不理包子是天津的老字号，十八街麻花也是天津特产。"
    )
    chunks = split_text(document)
    chunk_vecs = [embed(c) for c in chunks]   # 建库：切分 + 向量化
    print(f"资料切成 {len(chunks)} 块，已向量化。\n")

    question = "天津有什么好吃的早餐"
    hits = retrieve(question, chunks, chunk_vecs, top_k=2)
    print("检索到的资料：")
    for chunk, score in hits:
        print(f"  [{score}] {chunk}")
    print("\n模型回答：")
    stream_answer(build_prompt(question, hits))
