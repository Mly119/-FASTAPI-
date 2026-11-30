"""API 数据模型：定义请求与响应的输入输出结构（Pydantic v2）。"""

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StudentBase(BaseModel):
    """学生基础字段（新增/修改共用的校验规则）。"""

    student_no: str = Field(..., min_length=1, max_length=50, description="学号")
    name: str = Field(..., min_length=1, max_length=50, description="姓名")
    gender: str = Field(..., description="性别（男/女）")
    age: int = Field(..., ge=1, le=150, description="年龄")
    chinese: float = Field(..., ge=0, le=100, description="语文成绩")
    math: float = Field(..., ge=0, le=100, description="数学成绩")
    english: float = Field(..., ge=0, le=100, description="英语成绩")

    @field_validator("student_no", "name", mode="before")
    @classmethod
    def _strip_str(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip()
        return value

    @field_validator("gender")
    @classmethod
    def _check_gender(cls, value: str) -> str:
        if value not in ("男", "女"):
            raise ValueError("性别只能是 '男' 或 '女'")
        return value


class StudentCreate(StudentBase):
    """新增学生的请求体。"""


class StudentUpdate(BaseModel):
    """修改学生的请求体：所有字段可选，仅更新传入的字段。"""

    student_no: Optional[str] = Field(None, min_length=1, max_length=50)
    name: Optional[str] = Field(None, min_length=1, max_length=50)
    gender: Optional[str] = None
    age: Optional[int] = Field(None, ge=1, le=150)
    chinese: Optional[float] = Field(None, ge=0, le=100)
    math: Optional[float] = Field(None, ge=0, le=100)
    english: Optional[float] = Field(None, ge=0, le=100)

    @field_validator("student_no", "name", mode="before")
    @classmethod
    def _strip_str(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip() or None
        return value

    @field_validator("gender")
    @classmethod
    def _check_gender(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and value not in ("男", "女"):
            raise ValueError("性别只能是 '男' 或 '女'")
        return value

    def changed_fields(self) -> dict:
        """返回所有非 None 的字段，用于部分更新。"""
        return {
            key: value
            for key, value in self.model_dump().items()
            if value is not None
        }


class StudentOut(StudentBase):
    """学生响应的完整结构（含数据库 id 与计算字段）。"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., validation_alias="student_id", description="数据库主键")
    total_score: float = Field(..., description="总分")
    average_score: float = Field(..., description="平均分")


class AverageOut(BaseModel):
    """班级平均分响应。"""

    count: int = Field(..., description="学生人数")
    class_average: Optional[float] = Field(None, description="班级平均分")
