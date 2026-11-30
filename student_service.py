"""业务逻辑层：面向用例的学生信息服务。"""

from statistics import mean
from typing import List, Optional

from database import StudentDatabase
from exceptions import StudentNotFoundError, ValidationError
from student import Student

# 允许更新的字段集合
_UPDATE_FIELDS = {"student_no", "name", "gender", "age", "chinese", "math", "english"}


class StudentService:
    """学生信息管理服务：组合数据访问层，提供高层业务接口。"""

    def __init__(self, db_path: str = "students.db") -> None:
        self.db = StudentDatabase(db_path)

    # ---- 新增 ----
    def add_student(self, **fields) -> Student:
        """新增学生，返回写入后的 Student（含数据库 id）。"""
        student = Student(**fields)
        student.student_id = self.db.insert(student)
        return student

    # ---- 查询 ----
    def get_student(self, student_id: int) -> Student:
        """按主键查询，未找到抛出 StudentNotFoundError。"""
        student = self.db.get_by_id(student_id)
        if student is None:
            raise StudentNotFoundError(f"未找到 id 为 {student_id} 的学生")
        return student

    def find_by_student_no(self, student_no: str) -> Student:
        """按学号查询，未找到抛出 StudentNotFoundError。"""
        student = self.db.get_by_student_no(student_no)
        if student is None:
            raise StudentNotFoundError(f"未找到学号为 {student_no} 的学生")
        return student

    def search(self, keyword: str) -> List[Student]:
        """按学号或姓名关键字模糊查询。"""
        return self.db.search(keyword.strip())

    def list_all(self) -> List[Student]:
        """返回全部学生。"""
        return self.db.get_all()

    # ---- 修改 ----
    def update_student(self, student_id: int, **fields) -> Student:
        """按主键更新学生信息，未提供的字段保持原值。"""
        unknown = set(fields) - _UPDATE_FIELDS
        if unknown:
            raise ValidationError(f"存在未知字段：{', '.join(sorted(unknown))}")
        existing = self.get_student(student_id)
        merged = existing.to_dict()
        merged.update(fields)
        student = Student(**merged)
        self.db.update(student)
        return student

    # ---- 删除 ----
    def delete_student(self, student_id: int) -> None:
        """按主键删除学生。"""
        self.db.delete(student_id)

    # ---- 统计 ----
    def class_average(self) -> Optional[float]:
        """计算全班平均分（每个学生三科平均分的平均值）。"""
        students = self.db.get_all()
        if not students:
            return None
        return round(mean(s.average_score for s in students), 2)

    # ---- 排序 ----
    def sort_by_score(self, key: str = "average", reverse: bool = True) -> List[Student]:
        """按指定依据排序。

        key 可选：average（平均分，默认）、total（总分）、chinese/math/english（单科）。
        reverse=True 为降序。
        """
        students = self.db.get_all()
        return sorted(
            students, key=lambda s: self._sort_key(s, key), reverse=reverse
        )

    @staticmethod
    def _sort_key(student: Student, key: str) -> float:
        if key in Student.SUBJECTS:
            return getattr(student, key)
        if key == "total":
            return student.total_score
        return student.average_score
