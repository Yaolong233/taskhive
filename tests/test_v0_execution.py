"""v0 异步结果句柄与手写线程池执行单元测试（Task 3 ~ Task 4）。"""

import threading
import time

import pytest

from taskhive import AsyncResult, TaskHive, TaskStatus


def test_initial_status_is_pending_and_timeout_raises() -> None:
    res = AsyncResult()

    assert res.status == "PENDING"
    assert res.status == TaskStatus.PENDING
    assert len(res.task_id) == 32

    with pytest.raises(TimeoutError):
        res.get(timeout=0.05)


def test_background_thread_sets_result_and_wakes_caller() -> None:
    res = AsyncResult()

    def worker() -> None:
        res.mark_running()
        time.sleep(0.05)
        res.set_result(42)

    t = threading.Thread(target=worker)
    t.start()

    assert res.get(timeout=1.0) == 42
    assert res.status == "SUCCESS"
    # 已完成后再次调用 get() 无需阻塞，立即拿到同一个结果
    assert res.get(timeout=0.01) == 42
    t.join()


def test_none_return_value_is_handled_as_valid_success() -> None:
    res = AsyncResult()

    def worker() -> None:
        time.sleep(0.02)
        res.set_result(None)

    t = threading.Thread(target=worker)
    t.start()

    assert res.get(timeout=1.0) is None
    assert res.status == TaskStatus.SUCCESS
    t.join()


def test_background_thread_sets_exception_and_reraises_on_get() -> None:
    res = AsyncResult()

    def worker() -> None:
        res.mark_running()
        time.sleep(0.03)
        try:
            _ = 1 / 0
        except ZeroDivisionError as exc:
            res.set_exception(exc)

    t = threading.Thread(target=worker)
    t.start()

    with pytest.raises(ZeroDivisionError):
        res.get(timeout=1.0)

    assert res.status == "FAILURE"
    t.join()


def test_mark_running_updates_status_before_completion() -> None:
    res = AsyncResult(task_id="custom-id-001")
    assert res.status == "PENDING"

    res.mark_running()
    assert res.status == "RUNNING"
    assert "custom-id-001" in repr(res)

    res.set_result("done")
    # 已经进入终态后，再误调 mark_running 不会把状态倒退回 RUNNING
    res.mark_running()
    assert res.status == "SUCCESS"


# ---------------------------------------------------------------------------
# Task 4：手写线程池执行器与 .delay() 异步提交测试
# ---------------------------------------------------------------------------


def test_delay_returns_immediately_and_computes_in_background() -> None:
    app = TaskHive(concurrency=2)

    @app.task
    def slow_add(x: int, y: int) -> int:
        time.sleep(0.15)
        return x + y

    start = time.monotonic()
    res = slow_add.delay(10, 20)
    submit_elapsed = time.monotonic() - start

    # .delay() 必须立刻返回，不能阻塞等待 0.15s
    assert submit_elapsed < 0.05
    assert isinstance(res, AsyncResult)
    assert res.get(timeout=1.0) == 30
    assert res.status == TaskStatus.SUCCESS


def test_batch_100_tasks_all_complete_accurately() -> None:
    app = TaskHive(concurrency=4)

    @app.task
    def square(n: int) -> int:
        return n * n

    handles = [square.delay(i) for i in range(100)]
    values = [h.get(timeout=2.0) for h in handles]

    assert values == [i * i for i in range(100)]


def test_concurrency_limit_is_strictly_respected() -> None:
    app = TaskHive(concurrency=3)
    lock = threading.Lock()
    active_count = 0
    peak_active = 0

    @app.task
    def io_work(idx: int) -> int:
        nonlocal active_count, peak_active
        with lock:
            active_count += 1
            if active_count > peak_active:
                peak_active = active_count

        time.sleep(0.06)

        with lock:
            active_count -= 1
        return idx

    handles = [io_work.delay(i) for i in range(10)]
    results = [h.get(timeout=3.0) for h in handles]

    assert results == list(range(10))
    # 确实跑起了多线程并发（峰值 >= 2），同时严格不超过 concurrency=3
    assert 2 <= peak_active <= 3


def test_worker_thread_survives_task_exception() -> None:
    # 故意只开 1 个工作线程：如果异常把线程炸死了，后面的正常任务就会永远卡死超时
    app = TaskHive(concurrency=1)

    @app.task
    def boom() -> None:
        raise ValueError("something went wrong")

    @app.task
    def double(x: int) -> int:
        return x * 2

    bad_res = boom.delay()
    with pytest.raises(ValueError, match="something went wrong"):
        bad_res.get(timeout=1.0)
    assert bad_res.status == TaskStatus.FAILURE

    good_res = double.delay(21)
    assert good_res.get(timeout=1.0) == 42
    assert good_res.status == TaskStatus.SUCCESS
