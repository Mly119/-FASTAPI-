"""路由层：定义所有 HTTP 接口，调用业务层并统一错误处理。"""

from typing import Callable, List

from fastapi import APIRouter, HTTPException, Query, status

from exceptions import (
    DuplicateStudentError,
    StudentNotFoundError,
    StudentSystemError,
    ValidationError,
)
from schemas import AverageOut, StudentCreate, StudentOut, StudentUpdate
from student_service import StudentService

router = APIRouter()

# 排序依据的合法取值（映射到业务层）：
# average=平均分, total=总分, chinese/math/english=单科
_VALID_SORT_KEYS = {"average", "total", "chinese", "math", "english"}


def _to_out(action: Callable[[], object]) -> StudentOut:
    """执行业务操作并转换为响应模型；统一把业务异常映射为 HTTP 错误。"""
    try:
        return StudentOut.model_validate(action())
    except StudentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except DuplicateStudentError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        )
    except StudentSystemError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)
        )


@router.post(
    "/students",
    response_model=StudentOut,
    status_code=status.HTTP_201_CREATED,
    summary="新增学生",
)
def create_student(payload: StudentCreate):
    """新增一名学生，成功后返回带 id 的完整信息。"""
    return _to_out(
        lambda: StudentService().add_student(
            student_no=payload.student_no,
            name=payload.name,
            gender=payload.gender,
            age=payload.age,
            chinese=payload.chinese,
            math=payload.math,
            english=payload.english,
        )
    )


@router.get("/students", response_model=List[StudentOut], summary="查询学生列表")
def list_students(
    keyword: str = Query(None, description="按学号或姓名模糊过滤（可选）"),
):
    """返回全部学生；传入 keyword 时按学号/姓名模糊过滤。"""
    service = StudentService()
    students = service.search(keyword) if keyword else service.list_all()
    return [StudentOut.model_validate(s) for s in students]


@router.get(
    "/students/{student_id}", response_model=StudentOut, summary="按 id 查询学生"
)
def get_student(student_id: int):
    """按数据库主键查询单个学生，未找到返回 404。"""
    return _to_out(lambda: StudentService().get_student(student_id))


@router.put(
    "/students/{student_id}", response_model=StudentOut, summary="全量修改学生"
)
def replace_student(student_id: int, payload: StudentCreate):
    """用请求体全量覆盖指定学生信息。"""
    return _to_out(
        lambda: StudentService().update_student(
            student_id,
            student_no=payload.student_no,
            name=payload.name,
            gender=payload.gender,
            age=payload.age,
            chinese=payload.chinese,
            math=payload.math,
            english=payload.english,
        )
    )


@router.patch(
    "/students/{student_id}", response_model=StudentOut, summary="部分修改学生"
)
def patch_student(student_id: int, payload: StudentUpdate):
    """仅更新请求体中提供的字段，其余字段保持不变。"""
    return _to_out(
        lambda: StudentService().update_student(
            student_id, **payload.changed_fields()
        )
    )


@router.delete(
    "/students/{student_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除学生",
)
def delete_student(student_id: int):
    """按 id 删除学生，成功返回 204。"""
    try:
        StudentService().delete_student(student_id)
    except StudentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except StudentSystemError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)
        )


@router.get("/average", response_model=AverageOut, summary="计算班级平均分")
def class_average():
    """返回学生人数与班级平均分（无学生时为 null）。"""
    service = StudentService()
    students = service.list_all()
    return AverageOut(count=len(students), class_average=service.class_average())


# 注意：该路由须定义在 /students/{student_id} 之后，避免 "sort" 被当作 student_id 解析；
# 但 path 参数是 int 类型，FastAPI 会校验，不会误匹配。为稳妥起见放在这里。
@router.get(
    "/students/sort", response_model=List[StudentOut], summary="按成绩排序"
)
def sort_students(
    key: str = Query("average", description="排序依据：average/total/chinese/math/english"),
    order: str = Query("desc", description="排序方向：desc(降序)/asc(升序)"),
):
    """按指定科目/平均分/总分排序，支持升降序。"""
    if key not in _VALID_SORT_KEYS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"排序依据只能是 {'/'.join(sorted(_VALID_SORT_KEYS))}",
        )
    if order not in ("desc", "asc"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="排序方向只能是 desc 或 asc",
        )
    reverse = order == "desc"
    students = StudentService().sort_by_score(key=key, reverse=reverse)
    return [StudentOut.model_validate(s) for s in students]
