"""本地大模型服务：普通聊天 + 流式聊天 + RAG 课程资料问答。

链路：浏览器 -> FastAPI -> Ollama(qwen3:8b 回答 / bge-m3 检索)
RAG 接口：POST /rag（普通）、POST /rag/stream（流式），top_k 决定捞几块资料。
"""
import json
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

app = FastAPI()
OLLAMA = "http://127.0.0.1:11434"
COURSE_FILE = Path(__file__).with_name("course.txt")


@app.get("/")
def root():
    return {"message": "hello, LI"}


@app.get("/health")
def health():
    return {"status": "ok"}


class ChatRequest(BaseModel):
    question: str
    top_k: int = 3  # RAG 接口用：检索捞几块资料


# ---------- RAG 资料库：第一次提问时建库，之后复用 ----------
_chunks: list[str] = []
_chunk_vecs: list[list[float]] = []


def split_text(text: str) -> list[str]:
    """按空行分段切块：一段一个知识点。"""
    return [p.strip() for p in text.split("\n\n") if p.strip()]


async def embed(text: str) -> list[float]:
    async with httpx.AsyncClient(timeout=60, trust_env=False) as client:
        resp = await client.post(
            f"{OLLAMA}/api/embed",
            json={"model": "bge-m3", "input": text},
        )
    resp.raise_for_status()
    return resp.json()["embeddings"][0]


async def ensure_index():
    """建库只做一次：读 course.txt -> 切块 -> 全部向量化存内存。"""
    global _chunks, _chunk_vecs
    if _chunks:
        return
    _chunks = split_text(COURSE_FILE.read_text(encoding="utf-8"))
    _chunk_vecs = [await embed(c) for c in _chunks]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


async def retrieve(question: str, top_k: int):
    await ensure_index()
    q_vec = await embed(question)
    scored = [(cosine(q_vec, v), i) for i, v in enumerate(_chunk_vecs)]
    scored.sort(reverse=True)
    return [(_chunks[i], round(score, 3)) for score, i in scored[:top_k]]


def build_prompt(question: str, hits) -> str:
    context = "\n".join(f"[{i + 1}] {c}" for i, (c, _) in enumerate(hits))
    return (
        "你是一个问答助手。只根据下面提供的资料回答问题，"
        "资料里没有的内容就说「资料中没有提到」，不要自己编。\n\n"
        f"资料：\n{context}\n\n问题：{question}\n回答："
    )


# ---------- 普通聊天（不查资料） ----------
@app.post("/chat")
async def chat(req: ChatRequest):
    payload = {
        "model": "qwen3:8b",
        "messages": [{"role": "user", "content": req.question}],
        "stream": False,
        "think": False,
    }
    try:
        async with httpx.AsyncClient(timeout=120, trust_env=False) as client:
            resp = await client.post(f"{OLLAMA}/api/chat", json=payload)
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="连不上 Ollama，先确认它在运行")
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Ollama 返回 {resp.status_code}: {resp.text[:200]}")
    return {"question": req.question, "answer": resp.json()["message"]["content"], "model": "qwen3:8b"}


# ---------- 流式聊天（不查资料） ----------
@app.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    payload = {
        "model": "qwen3:8b",
        "messages": [{"role": "user", "content": req.question}],
        "stream": True,
        "think": False,
    }

    async def gen():
        try:
            async with httpx.AsyncClient(timeout=120, trust_env=False) as client:
                async with client.stream("POST", f"{OLLAMA}/api/chat", json=payload) as resp:
                    if resp.status_code != 200:
                        yield f"[Ollama 返回 {resp.status_code}]"
                        return
                    async for line in resp.aiter_lines():
                        if not line:
                            continue
                        yield json.loads(line)["message"]["content"]
        except httpx.ConnectError:
            yield "[连不上 Ollama，先确认它在运行]"

    return StreamingResponse(gen(), media_type="text/plain; charset=utf-8")


# ---------- RAG 问答（查课程资料，top_k 生效） ----------
@app.post("/rag")
async def rag(req: ChatRequest):
    try:
        hits = await retrieve(req.question, req.top_k)
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="连不上 Ollama，先确认它在运行")
    payload = {
        "model": "qwen3:8b",
        "messages": [{"role": "user", "content": build_prompt(req.question, hits)}],
        "stream": False,
        "think": False,
    }
    async with httpx.AsyncClient(timeout=120, trust_env=False) as client:
        resp = await client.post(f"{OLLAMA}/api/chat", json=payload)
    return {
        "question": req.question,
        "answer": resp.json()["message"]["content"],
        "sources": [{"score": s, "text": c[:60]} for c, s in hits],
    }


@app.post("/rag/stream")
async def rag_stream(req: ChatRequest):
    try:
        hits = await retrieve(req.question, req.top_k)
    except httpx.ConnectError:
        hits = []
    prompt = build_prompt(req.question, hits)
    payload = {
        "model": "qwen3:8b",
        "messages": [{"role": "user", "content": prompt}],
        "stream": True,
        "think": False,
    }

    async def gen():
        # 先把出处发出来，再流式发回答
        for chunk, score in hits:
            yield f"[出处 {score}] {chunk[:40]}……\n"
        yield "回答："
        try:
            async with httpx.AsyncClient(timeout=120, trust_env=False) as client:
                async with client.stream("POST", f"{OLLAMA}/api/chat", json=payload) as resp:
                    async for line in resp.aiter_lines():
                        if not line:
                            continue
                        yield json.loads(line)["message"]["content"]
        except httpx.ConnectError:
            yield "[连不上 Ollama，先确认它在运行]"

    return StreamingResponse(gen(), media_type="text/plain; charset=utf-8")
