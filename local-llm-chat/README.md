# 本地大模型问答服务

用 FastAPI 给本地 Ollama 模型做一个 HTTP 服务入口：浏览器提问，FastAPI 转发给本机 Ollama，qwen3:8b 在显卡上生成回答后原路返回。全程不联网、不花 API 费用。支持普通问答和流式输出两种方式。

## 架构

```text
浏览器 /docs 提问
  → FastAPI /chat 或 /chat/stream（本服务，127.0.0.1:8000）
  → httpx 发 HTTP 请求到 127.0.0.1:11434
  → Ollama 服务 → qwen3:8b 生成回答
  → 原路返回（普通版一次返回整包，流式版一段段返回）
```

## 接口

- `GET /`：返回问候，确认服务活着
- `GET /health`：健康检查
- `POST /chat`：请求体 `{"question": "用一句话介绍你自己", "top_k": 3}`，等模型全部生成完后一次返回 `{"question": ..., "answer": ..., "model": "qwen3:8b"}`。参数格式不对由 Pydantic 自动拦截并返回 422；`top_k` 是为后续 RAG 检索预留的参数，当前尚未生效。
- `POST /chat/stream`：流式版。payload 里 `stream: True` 让 Ollama 逐行发 JSON，服务端用 `httpx` 的 `client.stream` + `aiter_lines()` 一行行接、只把文字 `yield` 出去，FastAPI 用 `StreamingResponse` 一段段发给客户端，不等全部生成完。

## 运行

前提：已安装 Ollama 并拉取模型 `ollama pull qwen3:8b`，且 Ollama 服务在运行。

```powershell
python -m pip install -r requirements.txt
uvicorn main:app --reload
```

然后打开 http://127.0.0.1:8000/docs ，对 `/chat` 点 Try it out 提问。

验证流式效果（新开一个终端）：

```powershell
python test_stream.py
```

它量出收到的小段数、第一个字等待时间和全部说完时间。实测（RTX 4060，热机后）：56 小段、首字 0.66 秒 / 全部 2.09 秒；62 小段、首字 0.57 秒 / 全部 2.17 秒。首字明显快于说完，就是流式生效。第一次跑模型要加载进显存，首字会慢很多，跑两次以第二次为准。

## 踩过的坑

- httpx 默认读系统代理，连 127.0.0.1 也可能被绕进代理，返回空的 502。调本机服务时给 `httpx.AsyncClient` 加 `trust_env=False` 直连。
- 模型名必须一字不差：`qwen3:8b`，冒号两边不能有空格。
- 错误处理分开报：连不上 Ollama 返回 503，Ollama 返回错误返回 502，排查时一眼知道哪一环断了。流式版一旦开始发状态码已定为 200，错误只能写成文字混在流里。
- `StreamingResponse(gen(), ...)` 传的是 `gen()` 生成器对象，不是 `gen` 函数本身；传函数会报 `TypeError: 'function' object is not iterable`。
- payload 里 `"content": req.question` 不能加引号，加了引号模型收到的是字面字符串 `req.question`，会回英文说消息不完整。引号里是死文字，不加引号才是变量。
- import 拼写：`from fastapi.responses import StreamingResponse`，是复数 `responses`，少个 s 就报 `ModuleNotFoundError`。

## 下一步

- RAG：文档切分、向量检索（`top_k` 生效），让模型照着课程资料回答，回答仍走流式输出

## RAG 第一版（rag_chat.py）

`rag_chat.py` 是独立脚本，把 RAG 整条链串起来演示：文档切分（带 overlap）→ 向量化 → 检索 top_k → 拼提示词（只照资料答、没有就说没有）→ 调本机 Ollama 流式回答。不需要开 uvicorn，Ollama 在运行即可：

```powershell
python rag_chat.py
```

当前向量化是玩具版（两字片段哈希进 128 维，只看字面重叠），先验证整条链；下一步换真 embedding 模型 bge-m3（只替换 `embed()` 一个函数），资料换成课程文档。实测：演示文档切成 3 块，问「天津有什么好吃的早餐」检索命中相似度 0.271 / 0.239 两块，模型照资料流式回答。

## RAG 第二版：真语义向量 bge-m3

向量化已从玩具版（两字片段哈希）换成 bge-m3 真语义模型，只替换了 `embed()` 一个函数：调本机 Ollama 的 `/api/embed`，返回 1024 维向量（已归一化，点积即余弦相似度）。使用前先拉模型：

```powershell
ollama pull bge-m3
```

实测（2026-12-20）：故意用字面对不上的问法「天津早上吃啥」，煎饼果子块相似度 0.648 排第一，模型照资料回答。下一步：换课程资料、向量持久化、接回 FastAPI 接口让 top_k 生效。

## RAG v3：课程资料版（rag_course.py + course.txt）

资料从写死的演示文档换成读 `course.txt` 文件，可连续提问（输入 q 退出）。切块按段落切分（一段一个知识点）：固定 300 字切分曾把多个知识点揉在一块里稀释语义，导致「分组后过滤用哪个词」误捞事务块；改按段落后 SQL 块回到第一（0.516），回答干净为 HAVING。防编造复验通过：问资料外问题最高分仅 0.329，模型答「资料中没有提到」。

```powershell
python rag_course.py
```

## RAG 接进 FastAPI（main.py 新增 /rag、/rag/stream）

`top_k` 占位参数正式生效：请求写几就捞几块资料。建库懒加载只做一次（读 course.txt、按段落切块、bge-m3 向量化存内存）。`/rag` 返回 answer + sources 出处与分数；`/rag/stream` 先发出处再流式发回答。实测（2026-12-21）：/docs 问「分组之后再过滤用哪个词」top_k=2，200，answer=HAVING，sources 两条第一为 SQL 块 0.516。浏览器 -> FastAPI -> bge-m3 检索 -> qwen3 回答全链闭环，离线可用。
