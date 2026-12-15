"""TaskHive 手写线程池执行器（v0）。"""

import queue
import threading

from taskhive.sdk.result import AsyncResult

# 哨兵对象（Poison Pill）：放入队列用于通知阻塞在 queue.get() 上的工作线程优雅退出
_STOP_SIGNAL = object()


def _execute_with_retries(func, args, kwargs, result: AsyncResult) -> None:
    """执行任务并按 retries 次数自动重试，耗尽重试仍失败才写入 FAILURE。"""
    max_retries = getattr(func, "retries", 0)
    result.mark_running()

    last_exc: Exception | None = None
    for _ in range(max_retries + 1):
        try:
            value = func(*args, **kwargs)
            result.set_result(value)
            return
        except Exception as exc:
            # 仅捕获普通 Exception，不误吞 KeyboardInterrupt / SystemExit 等 BaseException
            last_exc = exc

    if last_exc is not None:
        result.set_exception(last_exc)


class ManualThreadPoolExecutor:
    """基于 queue.Queue + threading.Thread 手写的固定大小线程池。"""

    def __init__(self, concurrency: int = 4) -> None:
        if isinstance(concurrency, bool) or not isinstance(concurrency, int) or concurrency < 1:
            raise ValueError("concurrency must be an integer >= 1")

        self.concurrency = concurrency
        # 阻塞队列：存放待执行的任务元组 (func, args, kwargs, async_result) 或退出哨兵
        self._queue: queue.Queue = queue.Queue()
        self._lock = threading.Lock()
        self._shutdown = False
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
        with self._lock:
            if self._shutdown:
                raise RuntimeError("Executor has been shut down; cannot submit new tasks")
            result = AsyncResult()
            # 在持有锁期间入队，保证所有被接收的任务一定排在退出哨兵之前
            self._queue.put((func, args, kwargs, result))
            return result

    def shutdown(self, wait: bool = True) -> None:
        """优雅关闭线程池（幂等）：拒绝新任务，可选等待已入队任务执行完毕并回收线程。"""
        with self._lock:
            if not self._shutdown:
                self._shutdown = True
                # 放入与工作线程数量相等的退出哨兵：队列 FIFO 保证已入队任务先跑完，每个线程最后拿到一个哨兵退出
                for _ in self._workers:
                    self._queue.put(_STOP_SIGNAL)

        if wait:
            # 释放锁后再 join，避免持锁等待引发死锁
            current = threading.current_thread()
            for worker in self._workers:
                if worker is not current:
                    worker.join()

    def _worker_loop(self) -> None:
        """工作线程主循环：没活时在 queue.get() 上休眠，收到哨兵时干净退出。"""
        while True:
            item = self._queue.get()
            try:
                if item is _STOP_SIGNAL:
                    return
                func, args, kwargs, result = item
                _execute_with_retries(func, args, kwargs, result)
            finally:
                self._queue.task_done()
