"""v0 任务注册表与 Task 包装器单元测试（Task 1 ~ Task 2）。"""

import pytest

from taskhive import Task, TaskHive


def test_register_and_get_task() -> None:
    app = TaskHive()

    @app.task
    def add(x: int, y: int) -> int:
        return x + y

    assert isinstance(add, Task)
    assert app.get_task("add") is add
    assert "add" in app.tasks
    assert add.app is app
    assert add.name == "add"
    assert add.retries == 0


def test_three_decorator_styles_all_register_tasks() -> None:
    app = TaskHive()

    @app.task
    def bare_task(x: int) -> int:
        return x + 1

    @app.task()
    def empty_parens_task(x: int) -> int:
        return x + 2

    @app.task(name="math.triple", retries=3)
    def configured_task(x: int) -> int:
        return x * 3

    assert isinstance(bare_task, Task)
    assert bare_task.name == "bare_task"
    assert bare_task.retries == 0

    assert isinstance(empty_parens_task, Task)
    assert empty_parens_task.name == "empty_parens_task"
    assert empty_parens_task.retries == 0

    assert isinstance(configured_task, Task)
    assert configured_task.name == "math.triple"
    assert configured_task.retries == 3
    assert app.get_task("math.triple") is configured_task
    assert configured_task(4) == 12


def test_decorated_function_remains_directly_callable() -> None:
    app = TaskHive()

    @app.task(retries=2)
    def multiply(x: int, y: int = 2, *extra: int, offset: int = 0) -> int:
        result = x * y
        for item in extra:
            result *= item
        return result + offset

    assert multiply(3, 4) == 12
    assert multiply(5) == 10
    assert multiply(2, 3, 4, offset=1) == 25


def test_task_preserves_function_metadata_and_repr() -> None:
    app = TaskHive()

    @app.task(name="custom_greet", retries=1)
    def greet(user: str) -> str:
        """向指定用户返回问候语。"""
        return f"hello, {user}"

    assert greet.__name__ == "greet"
    assert greet.__doc__ == "向指定用户返回问候语。"
    assert greet.name == "custom_greet"
    assert "custom_greet" in repr(greet)
    assert "retries=1" in repr(greet)


def test_duplicate_task_registration_raises_value_error() -> None:
    app = TaskHive()

    @app.task
    def job() -> str:
        return "first"

    with pytest.raises(ValueError, match="already registered"):

        @app.task
        def job() -> str:  # noqa: F811
            return "second"

    with pytest.raises(ValueError, match="already registered"):

        @app.task(name="job")
        def another_fn() -> str:
            return "collision"


def test_registries_are_isolated_between_app_instances() -> None:
    app1 = TaskHive()
    app2 = TaskHive()

    @app1.task
    def ping() -> str:
        return "pong1"

    @app2.task
    def ping() -> str:  # noqa: F811
        return "pong2"

    assert app1.get_task("ping")() == "pong1"
    assert app2.get_task("ping")() == "pong2"


def test_get_unknown_task_raises_key_error() -> None:
    app = TaskHive()

    with pytest.raises(KeyError):
        app.get_task("missing_task")


@pytest.mark.parametrize("bad_concurrency", [0, -1, -10, False, True])
def test_invalid_concurrency_raises_value_error(bad_concurrency: int) -> None:
    with pytest.raises(ValueError, match="concurrency"):
        TaskHive(concurrency=bad_concurrency)


@pytest.mark.parametrize("bad_retries", [-1, -3, False, True])
def test_invalid_retries_raises_value_error(bad_retries: int) -> None:
    app = TaskHive()

    with pytest.raises(ValueError, match="retries"):

        @app.task(retries=bad_retries)
        def sample() -> None:
            pass


@pytest.mark.parametrize("bad_name", ["", "   "])
def test_empty_custom_name_raises_value_error(bad_name: str) -> None:
    app = TaskHive()

    with pytest.raises(ValueError, match="task name"):

        @app.task(name=bad_name)
        def sample() -> None:
            pass
