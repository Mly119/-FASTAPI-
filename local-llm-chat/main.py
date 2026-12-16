from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import httpx

app = FastAPI()


@app.get("/")
def root():
    return {"message": "hello, LI"}


@app.get("/health")
def health():
    return {"status": "ok"}


class ChatRequest(BaseModel):
    question: str
    top_k: int = 3  # 预留给后续 RAG 检索，当前尚未生效


@app.post("/chat")
async def chat(req: ChatRequest):
    payload = {
        "model": "qwen3:8b",
        "messages": [{"role": "user", "content": req.question}],
        "stream": False,
        "think": False,
    }
    try:
        # trust_env=False：本机请求直连，不走系统代理
        async with httpx.AsyncClient(timeout=120, trust_env=False) as client:
            resp = await client.post(
                "http://127.0.0.1:11434/api/chat", json=payload
            )
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503, detail="连不上 Ollama，先确认它在运行"
        )
    if resp.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail=f"Ollama 返回 {resp.status_code}: {resp.text[:200]}",
        )
    data = resp.json()
    return {
        "question": req.question,
        "answer": data["message"]["content"],
        "model": "qwen3:8b",
    }
