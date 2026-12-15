"""v0 任务重试与优雅关闭生命周期单元测试（Task 5 ~ Task 6）。"""

import time

import pytest

from taskhive import TaskHive, TaskStatus


# ---------------------------------------------------------------------------
# Task 5：本地失败自动重试测试
# ---------------------------------------------------------------------------


def test_task_retries_until_success() -> None:
    attempts = 0

    with TaskHive(concurrency=2) as app:

        @app.task(retries=2)
        def flaky() -> str:
            nonlocal attempts
            attempts += 1
            if attempts < 3:
                raise RuntimeError(f"temporary failure #{attempts}")
            return "ok"

        res = flaky.delay()
        assert res.get(timeout=1.0) == "ok"
        assert res.status == TaskStatus.SUCCESS
        assert attempts == 3


def test_task_fails_after_exhausting_retries_and_raises_last_exception() -> None:
    attempts = 0

    with TaskHive(concurrency=2) as app:

        @app.task(retries=1)
        def always_fail() -> str:
            nonlocal attempts
            attempts += 1
            raise RuntimeError(f"failed on attempt {attempts}")

        res = always_fail.delay()
        with pytest.raises(RuntimeError, match="failed on attempt 2"):
            res.get(timeout=1.0)

        assert res.status == TaskStatus.FAILURE
        assert attempts == 2


def test_task_does_not_wake_caller_prematurely_during_retries() -> None:
    attempts = 0

    with TaskHive(concurrency=1) as app:

        @app.task(retries=2)
        def slow_flaky() -> str:
            nonlocal attempts
            attempts += 1
            time.sleep(0.03)
            if attempts < 3:
                raise ValueError("not ready yet")
            return "recovered"

        res = slow_flaky.delay()
        # 在重试进行中，get() 不会因为前两次失败提前报错，而是等到第 3 次成功才返回
        assert res.get(timeout=1.0) == "recovered"
        assert res.status == TaskStatus.SUCCESS
        assert attempts == 3


# ---------------------------------------------------------------------------
# Task 6：优雅关闭与上下文管理器测试
# ---------------------------------------------------------------------------


def test_shutdown_waits_for_queued_tasks_and_stops_all_workers() -> None:
    app = TaskHive(concurrency=2)

    @app.task
    def slow_double(n: int) -> int:
        time.sleep(0.04)
        return n * 2

    handles = [slow_double.delay(i) for i in range(6)]
    app.shutdown(wait=True)

    # shutdown(wait=True) 返回后，所有已入队任务都必须执行完，且所有工作线程都已退出
    assert [h.status for h in handles] == [TaskStatus.SUCCESS] * 6
    assert [h.get(timeout=0.01) for h in handles] == [i * 2 for i in range(6)]
    assert all(not worker.is_alive() for worker in app._executor._workers)


def test_submit_after_shutdown_raises_runtime_error() -> None:
    app = TaskHive(concurrency=2)

    @app.task
    def add(x: int, y: int) -> int:
        return x + y

    app.shutdown(wait=True)

    with pytest.raises(RuntimeError, match="shut down"):
        add.delay(1, 2)

    # 同步直接调用原函数不受执行器关闭影响
    assert add(1, 2) == 3


def test_shutdown_is_idempotent() -> None:
    app = TaskHive(concurrency=2)

    @app.task
    def slow_echo(msg: str) -> str:
        time.sleep(0.04)
        return msg

    handle = slow_echo.delay("hi")
    # 先非阻塞关闭，再阻塞等待关闭，再重复关闭：全程不报错、不死锁
    app.shutdown(wait=False)
    app.shutdown(wait=True)
    app.shutdown(wait=True)

    assert handle.status == TaskStatus.SUCCESS
    assert handle.get(timeout=0.01) == "hi"
    assert all(not worker.is_alive() for worker in app._executor._workers)


def test_context_manager_auto_shuts_down_on_exit() -> None:
    with TaskHive(concurrency=2) as app:

        @app.task
        def square(n: int) -> int:
            time.sleep(0.03)
            return n * n

        handle = square.delay(9)

    # 离开 with 块后自动完成优雅关闭
    assert handle.status == TaskStatus.SUCCESS
    assert handle.get(timeout=0.01) == 81
    assert all(not worker.is_alive() for worker in app._executor._workers)

    with pytest.raises(RuntimeError, match="shut down"):
        square.delay(10)


def test_context_manager_shuts_down_and_does_not_swallow_exception() -> None:
    captured_app = None

    with pytest.raises(ValueError, match="inner error"):
        with TaskHive(concurrency=2) as app:
            captured_app = app
            raise ValueError("inner error")

    assert captured_app is not None
    assert all(not worker.is_alive() for worker in captured_app._executor._workers)
