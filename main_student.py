"""学生信息管理系统 —— FastAPI 入口。

用法（在 D:\pythoncode\FASTAPI 目录下，激活 .env 虚拟环境后）：
    python main_student.py
或：
    uvicorn main_student:app --host 127.0.0.1 --port 8000 --reload

接口文档：http://127.0.0.1:8000/docs
"""

import uvicorn

from app import create_app

app = create_app()


if __name__ == "__main__":
    uvicorn.run("main_student:app", host="127.0.0.1", port=8000, reload=True)
