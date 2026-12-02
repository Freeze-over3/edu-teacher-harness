"""本机教学业务域：班级与课表、班级育人、作业讲评、待办。

这一层只读写教师自己机器上的 SQLite，不持有租户概念，也不发起任何网络请求。
"""

from __future__ import annotations

from app.domain.teaching import class_edu, homework, org, workflow

__all__ = ["class_edu", "homework", "org", "workflow"]
