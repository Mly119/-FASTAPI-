"""自定义异常：统一学生信息管理系统的错误类型。"""


class StudentSystemError(Exception):
    """所有自定义异常的基类。"""


class ValidationError(StudentSystemError):
    """输入数据校验失败。"""


class StudentNotFoundError(StudentSystemError):
    """未找到指定学生。"""


class DuplicateStudentError(StudentSystemError):
    """学号重复。"""


class DatabaseError(StudentSystemError):
    """数据库操作失败。"""
