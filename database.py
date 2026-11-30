"""数据访问层：封装 SQLite 连接管理与学生表的增删改查。"""

import sqlite3
from contextlib import contextmanager
from typing import Iterator, List, Optional

from exceptions import (
    DatabaseError,
    DuplicateStudentError,
    StudentNotFoundError,
)
from student import Student


class StudentDatabase:
    """负责 SQLite 的连接、建表与学生记录的 CRUD。"""

    def __init__(self, db_path: str = "students.db") -> None:
        self.db_path = db_path
        self._create_table()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """获取连接；自动提交、异常回滚、最终关闭。"""
        conn: Optional[sqlite3.Connection] = None
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            if conn is not None:
                conn.rollback()
            raise DatabaseError(f"数据库操作失败：{exc}") from exc
        finally:
            if conn is not None:
                conn.close()

    def _create_table(self) -> None:
        """创建学生表（若不存在）。"""
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS students (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_no TEXT    NOT NULL UNIQUE,
                    name       TEXT    NOT NULL,
                    gender     TEXT    NOT NULL,
                    age        INTEGER NOT NULL,
                    chinese    REAL    NOT NULL,
                    math       REAL    NOT NULL,
                    english    REAL    NOT NULL
                )
                """
            )

    @staticmethod
    def _row_to_student(row: sqlite3.Row) -> Student:
        """将查询结果行转换为 Student 实例。"""
        data = dict(row)
        data["student_id"] = data.pop("id")
        return Student.from_dict(data)

    def insert(self, student: Student) -> int:
        """新增学生，返回自增主键 id。"""
        with self._connect() as conn:
            try:
                cursor = conn.execute(
                    """
                    INSERT INTO students
                        (student_no, name, gender, age, chinese, math, english)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        student.student_no,
                        student.name,
                        student.gender,
                        student.age,
                        student.chinese,
                        student.math,
                        student.english,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise DuplicateStudentError(
                    f"学号 {student.student_no} 已存在"
                ) from exc
            return int(cursor.lastrowid)

    def get_by_id(self, student_id: int) -> Optional[Student]:
        """按主键查询，未找到返回 None。"""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM students WHERE id = ?", (student_id,)
            ).fetchone()
            return self._row_to_student(row) if row else None

    def get_by_student_no(self, student_no: str) -> Optional[Student]:
        """按学号精确查询，未找到返回 None。"""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM students WHERE student_no = ?", (student_no,)
            ).fetchone()
            return self._row_to_student(row) if row else None

    def get_all(self) -> List[Student]:
        """查询全部学生。"""
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM students").fetchall()
            return [self._row_to_student(row) for row in rows]

    def search(self, keyword: str) -> List[Student]:
        """按学号或姓名模糊查询。"""
        pattern = f"%{keyword}%"
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM students
                WHERE student_no LIKE ? OR name LIKE ?
                """,
                (pattern, pattern),
            ).fetchall()
            return [self._row_to_student(row) for row in rows]

    def update(self, student: Student) -> None:
        """按主键更新学生信息。"""
        with self._connect() as conn:
            try:
                cursor = conn.execute(
                    """
                    UPDATE students
                    SET student_no = ?, name = ?, gender = ?, age = ?,
                        chinese = ?, math = ?, english = ?
                    WHERE id = ?
                    """,
                    (
                        student.student_no,
                        student.name,
                        student.gender,
                        student.age,
                        student.chinese,
                        student.math,
                        student.english,
                        student.student_id,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise DuplicateStudentError(
                    f"学号 {student.student_no} 已存在"
                ) from exc
            if cursor.rowcount == 0:
                raise StudentNotFoundError(
                    f"未找到 id 为 {student.student_id} 的学生"
                )

    def delete(self, student_id: int) -> None:
        """按主键删除学生。"""
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM students WHERE id = ?", (student_id,)
            )
            if cursor.rowcount == 0:
                raise StudentNotFoundError(
                    f"未找到 id 为 {student_id} 的学生"
                )
