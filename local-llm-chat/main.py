import json

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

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


@app.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    payload = {
        "model": "qwen3:8b",
        "messages": [{"role": "user", "content": req.question}],
        "stream": True,  # 让 Ollama 一段段发，不要攒齐
        "think": False,
    }

    async def gen():
        # async def + yield = 异步生成器：吐一段、暂停、等下一次再继续
        try:
            async with httpx.AsyncClient(
                timeout=120, trust_env=False
            ) as client:
                async with client.stream(
                    "POST", "http://127.0.0.1:11434/api/chat", json=payload
                ) as resp:
                    if resp.status_code != 200:
                        yield f"[Ollama 返回 {resp.status_code}]"
                        return
                    async for line in resp.aiter_lines():
                        if not line:
                            continue
                        data = json.loads(line)
                        yield data["message"]["content"]
        except httpx.ConnectError:
            # 流式一旦开始发，状态码已定为 200，错误只能写成文字混在流里
            yield "[连不上 Ollama，先确认它在运行]"

    # 传 gen() 生成器对象，不是 gen 函数本身
    return StreamingResponse(gen(), media_type="text/plain; charset=utf-8")
