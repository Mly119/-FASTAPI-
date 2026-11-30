"""FastAPI 应用工厂：组装路由、异常处理与跨域配置。

注意：为兼容 FastAPI 0.165（新版 include_router 存在路由复制缺陷），
这里不使用 include_router，而是把 api 模块中的处理函数直接注册到 app 实例上。
"""

from fastapi import FastAPI, HTTPException, Request, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, HTMLResponse, RedirectResponse

from exceptions import StudentSystemError
from schemas import AverageOut, StudentCreate, StudentOut, StudentUpdate

# 复用路由层的处理函数（不含装饰器副作用）
import api as _api


def create_app() -> FastAPI:
    app = FastAPI(
        title="学生信息管理系统 API",
        description="基于 FastAPI + SQLite 的学生信息管理 RESTful 接口，"
                    "支持增删改查、平均分与排序。",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(StudentSystemError)
    async def _handle_student_error(request: Request, exc: StudentSystemError):
        return JSONResponse(status_code=500, content={"detail": str(exc)})

    @app.exception_handler(HTTPException)
    async def _handle_http_error(request: Request, exc: HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    # ---- 根路径：友好导航页 + 跳转到接口文档 ----

    @app.get("/", response_class=HTMLResponse, include_in_schema=False, summary="首页导航")
    def index():
        return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>学生信息管理系统 API</title>
<style>
  body { font-family: -apple-system, "Microsoft YaHei", sans-serif; max-width: 720px; margin: 60px auto; padding: 0 20px; color: #333; }
  h1 { color: #0b5cad; }
  a { color: #0b5cad; }
  code { background: #f2f4f7; padding: 2px 6px; border-radius: 4px; }
  .card { border: 1px solid #e3e5e8; border-radius: 8px; padding: 16px 20px; margin: 12px 0; }
</style>
</head>
<body>
<h1>🎓 学生信息管理系统 API</h1>
<p>已成功启动！以下是可用入口：</p>
<div class="card">
  <strong>📖 接口文档（Swagger UI）</strong>：<a href="/docs">/docs</a> —— 推荐先打开这里，可直接在网页上测试每个接口。
</div>
<div class="card">
  <strong>🔁 替代文档（ReDoc）</strong>：<a href="/redoc">/redoc</a>
</div>
<div class="card">
  <strong>📚 主要接口</strong>：
  <ul>
    <li><code>GET/POST /students</code> —— 查询/新增学生</li>
    <li><code>GET/PUT/PATCH/DELETE /students/{id}</code> —— 单条操作</li>
    <li><code>GET /students/sort</code> —— 按成绩排序</li>
    <li><code>GET /average</code> —— 班级平均分</li>
  </ul>
</div>
<p><a href="/docs">点此前往接口文档 →</a></p>
</body>
</html>"""

    @app.get("/api", include_in_schema=False, summary="跳转到文档")
    def go_docs():
        return RedirectResponse(url="/docs")

    # ---- 直接注册路由（绑定 api.py 中的处理函数） ----
    app.post("/students", response_model=StudentOut,
             status_code=status.HTTP_201_CREATED, summary="新增学生")(_api.create_student)
    app.get("/students", response_model=list[StudentOut],
            summary="查询学生列表")(_api.list_students)
    app.get("/students/sort", response_model=list[StudentOut],
            summary="按成绩排序")(_api.sort_students)
    app.get("/students/{student_id}", response_model=StudentOut,
            summary="按 id 查询学生")(_api.get_student)
    app.put("/students/{student_id}", response_model=StudentOut,
            summary="全量修改学生")(_api.replace_student)
    app.patch("/students/{student_id}", response_model=StudentOut,
              summary="部分修改学生")(_api.patch_student)
    app.delete("/students/{student_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="删除学生")(_api.delete_student)
    app.get("/average", response_model=AverageOut,
            summary="计算班级平均分")(_api.class_average)

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
