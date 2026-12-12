"""TaskHive —— 一个用来学习的分布式任务调度平台。"""

from taskhive.sdk.app import TaskHive
from taskhive.sdk.result import AsyncResult, TaskStatus
from taskhive.sdk.task import Task

__version__ = "0.1.0"
__all__ = ["AsyncResult", "Task", "TaskHive", "TaskStatus", "__version__", "main"]


def main() -> None:
    print(f"TaskHive {__version__}")
