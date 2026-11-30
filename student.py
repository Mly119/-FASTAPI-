"""学生数据模型：封装学生信息、字段校验与成绩计算。"""

from typing import Any, Dict, Optional

from exceptions import ValidationError


class Student:
    """学生实体类。

    负责保存学生基本信息与三科成绩，并在构造时进行合法性校验；
    同时提供总分、平均分的计算。
    """

    SUBJECTS = ("chinese", "math", "english")
    SUBJECT_NAMES = {"chinese": "语文", "math": "数学", "english": "英语"}

    def __init__(
        self,
        student_no: str,
        name: str,
        gender: str,
        age: int,
        chinese: float,
        math: float,
        english: float,
        student_id: Optional[int] = None,
    ) -> None:
        self.student_id = student_id
        self.student_no = student_no
        self.name = name
        self.gender = gender
        self.age = age
        self.chinese = chinese
        self.math = math
        self.english = english
        self.validate()

    def validate(self) -> None:
        """校验并规范化字段，不合法时抛出 ValidationError。"""
        if self.student_no is None or not str(self.student_no).strip():
            raise ValidationError("学号不能为空")
        self.student_no = str(self.student_no).strip()

        if self.name is None or not str(self.name).strip():
            raise ValidationError("姓名不能为空")
        self.name = str(self.name).strip()

        if self.gender not in ("男", "女"):
            raise ValidationError("性别只能是 '男' 或 '女'")

        if isinstance(self.age, bool) or not isinstance(self.age, int):
            raise ValidationError("年龄必须是整数")
        if not (1 <= self.age <= 150):
            raise ValidationError("年龄必须在 1~150 之间")

        for subject in self.SUBJECTS:
            value = getattr(self, subject)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValidationError(
                    f"{self.SUBJECT_NAMES[subject]}成绩必须是数值"
                )
            if not (0 <= value <= 100):
                raise ValidationError(
                    f"{self.SUBJECT_NAMES[subject]}成绩必须在 0~100 之间"
                )
            setattr(self, subject, float(value))

    @property
    def total_score(self) -> float:
        """三科总分。"""
        return round(self.chinese + self.math + self.english, 2)

    @property
    def average_score(self) -> float:
        """三科平均分。"""
        return round(self.total_score / 3, 2)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典，便于数据存取。"""
        return {
            "student_id": self.student_id,
            "student_no": self.student_no,
            "name": self.name,
            "gender": self.gender,
            "age": self.age,
            "chinese": self.chinese,
            "math": self.math,
            "english": self.english,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Student":
        """从字典构建 Student 实例。"""
        return cls(
            student_id=data.get("student_id"),
            student_no=data["student_no"],
            name=data["name"],
            gender=data["gender"],
            age=data["age"],
            chinese=data["chinese"],
            math=data["math"],
            english=data["english"],
        )

    def __repr__(self) -> str:
        return (
            f"学号:{self.student_no}  姓名:{self.name}  性别:{self.gender}  "
            f"年龄:{self.age}  语文:{self.chinese}  数学:{self.math}  "
            f"英语:{self.english}  平均:{self.average_score}"
        )
