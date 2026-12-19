import time

import httpx

start = time.time()
first_chunk_at = None
chunks = 0

with httpx.stream(
    "POST",
    "http://127.0.0.1:8000/chat/stream",
    json={"question": "用三句话介绍天津", "top_k": 3},
    timeout=120,
    trust_env=False,
) as resp:
    print("状态码:", resp.status_code)
    for piece in resp.iter_text():
        if not piece:
            continue
        if first_chunk_at is None:
            first_chunk_at = time.time() - start
        chunks += 1
        print(piece, end="", flush=True)

total = time.time() - start
print()
if chunks == 0:
    print("--- 一段都没收到 ---")
else:
    print(f"--- 收到 {chunks} 小段 | 第一个字等了 {first_chunk_at:.2f} 秒 | 全部说完 {total:.2f} 秒 ---")
