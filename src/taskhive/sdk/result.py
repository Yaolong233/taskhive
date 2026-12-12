"""TaskHive 异步执行结果句柄。"""

from enum import StrEnum
import threading
import uuid


class TaskStatus(StrEnum):
    """任务生命周期状态枚举（继承 StrEnum，可直接与普通字符串比较）。"""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"


class AsyncResult:
    """异步任务结果句柄（取餐号牌）：供调用方查询状态或阻塞等待结果。"""

    def __init__(self, task_id: str | None = None) -> None:
        self.task_id = uuid.uuid4().hex if task_id is None else task_id
        self._status = TaskStatus.PENDING
        self._result = None
        self._exception: BaseException | None = None
        self._lock = threading.Lock()
        # 完成信号灯：未完成时为暗（阻塞等待），成功或失败进入终态后点亮（唤醒所有等待线程）
        self._done_event = threading.Event()

    @property
    def status(self) -> TaskStatus:
        """当前任务状态。"""
        with self._lock:
            return self._status

    def mark_running(self) -> None:
        """供执行器调用：标记任务开始执行。"""
        with self._lock:
            if not self._done_event.is_set():
                self._status = TaskStatus.RUNNING

    def set_result(self, value) -> None:
        """供执行器调用：标记任务执行成功，保存返回值并唤醒等待方。"""
        with self._lock:
            self._result = value
            self._exception = None
            self._status = TaskStatus.SUCCESS
            self._done_event.set()

    def set_exception(self, exc: BaseException) -> None:
        """供执行器调用：标记任务执行失败，保存异常对象并唤醒等待方。"""
        with self._lock:
            self._exception = exc
            self._result = None
            self._status = TaskStatus.FAILURE
            self._done_event.set()

    def get(self, timeout: float | None = None):
        """阻塞等待任务完成并返回结果。

        - 超时未完成：抛出 TimeoutError
        - 任务失败：重新抛出任务执行时捕获的异常
        - 任务成功：返回任务结果（即使结果本身是 None 也能正确返回）
        """
        finished = self._done_event.wait(timeout=timeout)
        if not finished:
            raise TimeoutError(f"Task '{self.task_id}' did not complete within {timeout}s")

        with self._lock:
            if self._status == TaskStatus.FAILURE and self._exception is not None:
                raise self._exception
            return self._result

    def __repr__(self) -> str:
        return f"<AsyncResult task_id={self.task_id!r} status={self.status!r}>"
