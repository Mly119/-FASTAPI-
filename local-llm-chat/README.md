# 本地大模型问答服务

用 FastAPI 给本地 Ollama 模型做一个 HTTP 服务入口：浏览器提问，FastAPI 转发给本机 Ollama，qwen3:8b 在显卡上生成回答后原路返回。全程不联网、不花 API 费用。

## 架构

```text
浏览器 /docs 提问
  → FastAPI /chat（本服务，127.0.0.1:8000）
  → httpx 发 HTTP 请求到 127.0.0.1:11434
  → Ollama 服务 → qwen3:8b 生成回答
  → 原路返回，浏览器看到 answer
```

## 接口

- `GET /`：返回问候，确认服务活着
- `GET /health`：健康检查
- `POST /chat`：请求体 `{"question": "用一句话介绍你自己", "top_k": 3}`，返回 `{"question": ..., "answer": ..., "model": "qwen3:8b"}`。参数格式不对由 Pydantic 自动拦截并返回 422；`top_k` 是为后续 RAG 检索预留的参数，当前尚未生效。

## 运行

前提：已安装 Ollama 并拉取模型 `ollama pull qwen3:8b`，且 Ollama 服务在运行。

```powershell
python -m pip install -r requirements.txt
uvicorn main:app --reload
```

然后打开 http://127.0.0.1:8000/docs ，对 `/chat` 点 Try it out 提问。

## 踩过的坑

- httpx 默认读系统代理，连 127.0.0.1 也可能被绕进代理，返回空的 502。调本机服务时给 `httpx.AsyncClient` 加 `trust_env=False` 直连。
- 模型名必须一字不差：`qwen3:8b`，冒号两边不能有空格。
- 错误处理分开报：连不上 Ollama 返回 503，Ollama 返回错误返回 502，排查时一眼知道哪一环断了。

## 下一步

- 流式输出（回答逐字返回）
- RAG：文档切分、向量检索，让模型照着课程资料回答
