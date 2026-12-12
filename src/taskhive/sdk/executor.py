"""TaskHive 手写线程池执行器（v0）。"""

import queue
import threading

from taskhive.sdk.result import AsyncResult


class ManualThreadPoolExecutor:
    """基于 queue.Queue + threading.Thread 手写的固定大小线程池。"""

    def __init__(self, concurrency: int = 4) -> None:
        if isinstance(concurrency, bool) or not isinstance(concurrency, int) or concurrency < 1:
            raise ValueError("concurrency must be an integer >= 1")

        self.concurrency = concurrency
        # 阻塞队列：存放待执行的任务元组 (func, args, kwargs, async_result)
        self._queue: queue.Queue = queue.Queue()
        self._workers: list[threading.Thread] = []

        for i in range(concurrency):
            worker = threading.Thread(
                target=self._worker_loop,
                name=f"taskhive-worker-{i}",
                daemon=True,
            )
            worker.start()
            self._workers.append(worker)

    def submit(self, func, *args, **kwargs) -> AsyncResult:
        """把任务放入队列，立即返回 AsyncResult 结果句柄（不阻塞调用方）。"""
        result = AsyncResult()
        self._queue.put((func, args, kwargs, result))
        return result

    def _worker_loop(self) -> None:
        """工作线程主循环：没活时在 queue.get() 上休眠，有活时取出执行并回写结果。"""
        while True:
            func, args, kwargs, result = self._queue.get()
            try:
                result.mark_running()
                value = func(*args, **kwargs)
                result.set_result(value)
            except Exception as exc:
                # 异常隔离：捕获普通异常记入该任务的 AsyncResult，工作线程本身不崩溃，继续取下一单
                result.set_exception(exc)
            finally:
                self._queue.task_done()
