"""TaskHive 应用核心类与任务注册表。"""

from taskhive.sdk.executor import ManualThreadPoolExecutor
from taskhive.sdk.result import AsyncResult
from taskhive.sdk.task import Task


class TaskHive:
    """TaskHive 总管家：维护当前应用的任务花名册与后台执行器。"""

    def __init__(self, concurrency: int = 4) -> None:
        if isinstance(concurrency, bool) or not isinstance(concurrency, int) or concurrency < 1:
            raise ValueError("concurrency must be an integer >= 1")
        self.concurrency = concurrency
        self._tasks: dict[str, Task] = {}
        self._executor = ManualThreadPoolExecutor(concurrency=concurrency)

    @property
    def tasks(self) -> dict[str, Task]:
        """返回已注册任务字典的浅拷贝，防止外部直接篡改内部注册表。"""
        return dict(self._tasks)

    def task(self, func=None, *, name: str | None = None, retries: int = 0):
        """将函数注册为 Task 对象的装饰器。

        兼容三种写法：
        1. @app.task
        2. @app.task()
        3. @app.task(name="custom_name", retries=3)
        """
        if isinstance(retries, bool) or not isinstance(retries, int) or retries < 0:
            raise ValueError("retries must be an integer >= 0")
        if name is not None and (not isinstance(name, str) or not name.strip()):
            raise ValueError("task name must be a non-empty string")

        def decorator(fn) -> Task:
            wrapped = Task(fn, app=self, name=name, retries=retries)
            if wrapped.name in self._tasks:
                raise ValueError(f"Task '{wrapped.name}' is already registered")
            self._tasks[wrapped.name] = wrapped
            return wrapped

        # 没加括号（@app.task）：func 直接拿到了被装饰函数，立刻包装并返回
        if func is not None:
            return decorator(func)
        # 加了括号（@app.task() 或 @app.task(retries=3)）：把内层装饰器返回出去接函数
        return decorator

    def get_task(self, name: str) -> Task:
        """按任务名查找已注册的 Task，不存在时抛出 KeyError。"""
        return self._tasks[name]

    def _submit(self, task: Task, *args, **kwargs) -> AsyncResult:
        """内部提交入口：将任务交给后台执行器排队执行。"""
        return self._executor.submit(task, *args, **kwargs)

    def shutdown(self, wait: bool = True) -> None:
        """优雅关闭后台执行器：停止接收新任务，wait=True 时等待已提交任务全部执行完成。"""
        self._executor.shutdown(wait=wait)

    def __enter__(self) -> "TaskHive":
        """支持 with TaskHive() as app: 上下文管理器写法。"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """退出 with 代码块时自动优雅关闭执行器，返回 None 不吞掉块内异常。"""
        self.shutdown(wait=True)
