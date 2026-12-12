"""v0 异步结果句柄单元测试（Task 3）。"""

import threading
import time

import pytest

from taskhive import AsyncResult, TaskStatus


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
