"""TaskHive 任务包装类。"""

from functools import update_wrapper

from taskhive.sdk.result import AsyncResult


class Task:
    """给普通函数套上一层外壳，用来保存任务配置（名称、重试次数）并提供异步提交入口。"""

    def __init__(self, func, app, name: str | None = None, retries: int = 0) -> None:
        if not callable(func):
            raise TypeError("func must be callable")
        if isinstance(retries, bool) or not isinstance(retries, int) or retries < 0:
            raise ValueError("retries must be an integer >= 0")

        task_name = func.__name__ if name is None else name
        if not isinstance(task_name, str) or not task_name.strip():
            raise ValueError("task name must be a non-empty string")

        self.func = func
        self.app = app
        self.name = task_name
        self.retries = retries
        # 把原函数的 __name__、__doc__ 等元信息拷贝到当前 Task 实例上
        update_wrapper(self, func)

    def __call__(self, *args, **kwargs):
        """让 Task 实例依然可以像普通函数一样直接同步调用：add(1, 2)。"""
        return self.func(*args, **kwargs)

    def delay(self, *args, **kwargs) -> AsyncResult:
        """异步提交任务到后台线程池执行，立即返回 AsyncResult 结果句柄。"""
        return self.app._submit(self, *args, **kwargs)

    def __repr__(self) -> str:
        return f"<Task name={self.name!r} retries={self.retries}>"
