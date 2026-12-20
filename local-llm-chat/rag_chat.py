"""RAG 完整链路：切分 -> 向量化(bge-m3 真语义) -> 检索 -> 拼提示词 -> 流式回答。"""
import json

import httpx

OLLAMA = "http://127.0.0.1:11434"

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

# ---------- 第 2 步：向量化（bge-m3 真语义向量） ----------
def embed(text: str) -> list[float]:
    """调本机 Ollama 的 bge-m3，把文字变成 1024 维语义向量。"""
    resp = httpx.post(
        f"{OLLAMA}/api/embed",
        json={"model": "bge-m3", "input": text},
        timeout=60, trust_env=False,
    )
    resp.raise_for_status()
    return resp.json()["embeddings"][0]

def cosine(a: list[float], b: list[float]) -> float:
    # bge-m3 返回的向量已归一化，点积就是余弦相似度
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
    document = (
        "天津是华北的港口城市，海河穿城而过。"
        "煎饼果子是天津的招牌早餐，绿豆面摊的饼皮裹着油条或薄脆。"
        "五大道有许多小洋楼，适合慢慢逛。"
        "天津之眼是建在桥上的摩天轮，晚上亮灯后很好看。"
        "狗不理包子是天津的老字号，十八街麻花也是天津特产。"
    )
    chunks = split_text(document)
    chunk_vecs = [embed(c) for c in chunks]   # 建库：切分 + 向量化
    print(f"资料切成 {len(chunks)} 块，已向量化（维度 {len(chunk_vecs[0])}）。\n")

    # 故意用字面对不上的问法，验证语义检索
    question = "天津早上吃啥"
    hits = retrieve(question, chunks, chunk_vecs, top_k=2)
    print(f"问题：{question}\n检索到的资料：")
    for chunk, score in hits:
        print(f"  [{score}] {chunk}")
    print("\n模型回答：")
    stream_answer(build_prompt(question, hits))
