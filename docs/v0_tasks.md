# TaskHive v0 开发任务单（单机版）

> 对应 [taskhive_roadmap.md](./taskhive_roadmap.md) 中的 `v0 单机版`（M0.1–M0.8），完整题单见 [taskhive_bagu_map.md](./taskhive_bagu_map.md)。
> 开发建议：按 `Task 1 -> Task 8` 顺序推进，**每完成一个 Task 跑通对应测试并提交一次 Git Commit**。v0 完成后再开启 v1 任务单。

---

## 目录结构约定（v0 阶段）

```text
src/taskhive/
├── __init__.py          # 导出 TaskHive（支持 from taskhive import TaskHive）
└── sdk/
    ├── __init__.py
    ├── app.py           # TaskHive 主类：任务注册表 + 执行器管理
    ├── task.py          # Task 包装类：__call__、delay、任务配置
    ├── result.py        # AsyncResult 结果句柄 + 任务状态定义
    └── executor.py      # 执行器抽象接口 + 手写线程池 + 标准库线程池对照版

tests/
├── test_v0_registry.py  # Task 1 ~ Task 2 测试
├── test_v0_execution.py # Task 3 ~ Task 4 测试
└── test_v0_lifecycle.py # Task 5 ~ Task 7 测试
```

---

## 任务列表

### [x] Task 1：应用实例与基础任务注册（对应 M0.1）

- **涉及文件**：`src/taskhive/sdk/app.py`、`src/taskhive/__init__.py`、`tests/test_v0_registry.py`
- **对应八股**：
  - `Python 面试题`：`1.10`（`type()` 与 `isinstance()`，`bool` 是 `int` 子类）、`4.1`（函数是一等对象）、`4.8`（`@decorator` 执行过程）、`6.1`（`self` 与实例方法绑定）、`6.3`（类属性 vs 实例属性共享可变对象问题）、`6.7`（`@property` 只读属性）
- **功能要求**：
  1. 实现 `TaskHive` 类，构造函数接收 `concurrency: int = 4`（校验 `concurrency >= 1`，否则抛 `ValueError`）。
  2. 每个 `TaskHive` 实例维护**独立**的任务注册表（`dict`），不能在多个 `TaskHive()` 实例之间串数据。
  3. 实现基础版 `@app.task` 装饰器：以函数名（`func.__name__`）作为默认任务名存入注册表，并提供 `app.get_task(name: str)` 查询已注册任务（未找到抛 `KeyError`）。
  4. 同一个 `app` 中重复注册同名任务时，抛出 `ValueError`。
  5. 被 `@app.task` 装饰后的对象仍可直接同步调用（如 `add(1, 2) == 3`）。
- **必写测试（`tests/test_v0_registry.py`）**：
  - 注册函数后能通过 `app.get_task("add")` 取回。
  - 直接调用 `add(1, 2)` 返回 `3`。
  - 两个不同的 `TaskHive()` 实例各自注册同名函数互不冲突；同一个实例重复注册同名函数抛 `ValueError`。

---

### [x] Task 2：带参装饰器与 `Task` 对象封装（对应 M0.2、M0.3 前半）

- **涉及文件**：`src/taskhive/sdk/task.py`、`src/taskhive/sdk/app.py`、`tests/test_v0_registry.py`
- **对应八股**：
  - `Python 面试题`：`4.2`（位置/关键字参数、`*args` 和 `**kwargs`）、`4.4–4.6`（LEGB 作用域与闭包）、`4.9`（带参装饰器）、`4.10`（`functools.wraps` 保留元信息）、`6.9`（特殊方法 `__call__`、`__repr__`）
- **功能要求**：
  1. 新建 `Task` 类，保存原函数 `func`、任务名 `name`、重试次数 `retries: int = 0`、所属 `app`。
  2. 实现 `Task.__call__(*args, **kwargs)`，同步执行原函数并返回结果；保留原函数的元信息（`__name__`、`__doc__`）。
  3. 升级 `@app.task`，**同时兼容以下三种写法**：
     - `@app.task`
     - `@app.task()`
     - `@app.task(name="custom_name", retries=3)`
  4. 参数校验：`retries < 0` 时抛出 `ValueError`。
- **必写测试（`tests/test_v0_registry.py`）**：
  - 三种装饰器写法都能成功注册为 `Task` 实例，且 `name`、`retries` 属性符合预期。
  - 被装饰后的对象 `add.__name__ == "add"`，docstring 未丢失。
  - `retries=-1` 时抛出 `ValueError`。

---

### [x] Task 3：`AsyncResult` 结果句柄与阻塞等待（对应 M0.5）

- **涉及文件**：`src/taskhive/sdk/result.py`、`tests/test_v0_execution.py`
- **对应八股**：
  - `Python 面试题`：`1.8`（`None` 判断为什么用 `is`，区分返回值为 `None` 与尚未完成）、`7.1–7.3`（异常捕获与重新 `raise`）
  - `操作系统面试题`：`进程管理 #20`（线程间通讯方式）、`进程管理 #22`（条件变量为什么要配合互斥锁，还要用 `while` 判断条件）
- **功能要求**：
  1. 定义任务状态（可用 `enum.StrEnum` 或字符串常量）：`"PENDING"`、`"RUNNING"`、`"SUCCESS"`、`"FAILURE"`。
  2. 实现 `AsyncResult` 类：
     - 属性 `task_id: str`（可用 `uuid.uuid4().hex` 生成）、`status: str`（初始为 `"PENDING"`）。
     - 供执行器调用的内部状态更新方法：标记开始运行（`RUNNING`）、标记成功并保存返回值（`SUCCESS`）、标记失败并保存异常实例（`FAILURE`）。
     - `get(timeout: float | None = None)`：
       - 若任务未完成，阻塞当前线程等待完成通知（**使用 `threading.Event` 或 `Condition`，禁止 `while` 循环忙等**）。
       - 若等待超过 `timeout` 秒仍未完成，抛出内置 `TimeoutError`。
       - 若状态为 `SUCCESS`，返回任务返回值（注意：返回值本身可能就是 `None`，不能用 `result is None` 判断是否完成）。
       - 若状态为 `FAILURE`，重新抛出保存的异常对象。
- **必写测试（`tests/test_v0_execution.py`）**：
  - 初始状态为 `PENDING`；未完成时调用 `get(timeout=0.05)` 抛出 `TimeoutError`。
  - 模拟后台线程稍后写入成功结果（含返回值为 `None` 的边界情况），主线程 `get()` 能被唤醒并拿到返回值，状态变为 `SUCCESS`。
  - 模拟后台线程写入 `ZeroDivisionError`，主线程 `get()` 抛出 `ZeroDivisionError`，状态为 `FAILURE`。

---

### [x] Task 4：手写线程池执行器与 `.delay()` 异步提交（对应 M0.3 后半、M0.4）

- **涉及文件**：`src/taskhive/sdk/executor.py`、`src/taskhive/sdk/task.py`、`src/taskhive/sdk/app.py`、`tests/test_v0_execution.py`
- **对应八股**：
  - `Python 面试题`：`9.1–9.7`（进程/线程/协程、GIL、线程安全、`Lock`/`RLock`、`queue.Queue`）
  - `操作系统面试题`：`进程管理 #1`（线程和进程区别）、`进程管理 #7`（多线程是不是越多越好）、`进程管理 #8`（并发和并行区别）、`锁 #1`（为什么并发执行线程要加锁）、`锁 #3–#4`（死锁条件与避免）
  - `数据结构与算法面试题`：`数据结构 #5`（队列和栈的区别）、`数据结构 #8`（常见队列及应用场景）
- **功能要求**：
  1. **暂不使用 `concurrent.futures.ThreadPoolExecutor`**，自己用 `queue.Queue` + `threading.Thread` 实现 `ManualThreadPoolExecutor(concurrency: int)`。
  2. 启动 `concurrency` 个工作线程，不断从队列取出待执行项，驱动 `AsyncResult` 完成 `PENDING -> RUNNING -> SUCCESS / FAILURE` 状态流转。
  3. 实现 `Task.delay(*args, **kwargs) -> AsyncResult`：将调用请求提交到 `app` 的执行器，**立即返回** `AsyncResult` 而不阻塞主线程。
  4. **异常隔离**：某个任务抛出异常时，只能让该任务的 `AsyncResult` 变为 `FAILURE`，**工作线程本身绝不能崩溃退出**，必须能继续处理后续任务。
- **必写测试（`tests/test_v0_execution.py`）**：
  - 慢任务（如 `time.sleep(0.2)`）调用 `.delay()` 的耗时远小于 `0.05s`（证明非阻塞），随后 `.get(timeout=1)` 拿到正确结果。
  - 批量提交 100 个计算任务，全部执行成功且结果准确。
  - 并发上限验证：`concurrency=3` 时同时提交 10 个耗时任务，在任务函数内用 `threading.Lock` 统计“当前正在运行的任务数峰值”，断言峰值 `<= 3` 且 `>= 2`。
  - 异常隔离验证：`concurrency=1` 时，先提交一个必抛异常的任务，再提交一个正常任务，第二个任务仍能正常返回结果。

---

### [x] Task 5：本地失败自动重试（对应 M0.6）

- **涉及文件**：`src/taskhive/sdk/executor.py`、`tests/test_v0_lifecycle.py`
- **对应八股**：
  - `Python 面试题`：`7.4`（`Exception` 和 `BaseException` 的区别，为什么不能随意捕获所有异常）、`7.5`（自定义异常与捕获边界）
- **功能要求**：
  1. 当任务的 `retries > 0` 且执行过程中抛出 `Exception` 时，在执行器中自动重试，最多重试 `retries` 次（总执行次数上限为 `1 + retries`）。
  2. 在重试尚未耗尽前，`AsyncResult` 不能提前进入终态（`SUCCESS` / `FAILURE`）唤醒 `get()`。
  3. 若某次重试成功，最终状态为 `SUCCESS` 并保存该次返回值；若所有重试均失败，最终状态为 `FAILURE` 并保存最后一次抛出的异常。
- **必写测试（`tests/test_v0_lifecycle.py`）**：
  - 构造一个带计数器的任务：前 2 次抛 `RuntimeError`，第 3 次返回 `"ok"`。当 `retries=2` 时，`get()` 返回 `"ok"`，总调用次数为 3。
  - 同样的任务当 `retries=1` 时，`get()` 抛出 `RuntimeError`，总调用次数为 2，状态为 `FAILURE`。

---

### [x] Task 6：优雅关闭与上下文管理器（对应 M0.7）

- **涉及文件**：`src/taskhive/sdk/executor.py`、`src/taskhive/sdk/app.py`、`tests/test_v0_lifecycle.py`
- **对应八股**：
  - `Python 面试题`：`7.6–7.7`（`with` 语句底层原理、`__enter__` 和 `__exit__`）
  - *（跨语言思路参考）* `Java并发编程面试题`：`线程池 #11`（线程池中 `shutdown()`、`shutdownNow()` 有什么作用）
- **功能要求**：
  1. 实现 `app.shutdown(wait: bool = True)`：
     - 一旦调用 `shutdown`，关闭提交入口，后续再调用任何任务的 `.delay()` 均抛出 `RuntimeError`。
     - `wait=True` 时，等待已入队的全部任务执行完毕，并确保所有工作线程正常退出（`join`）后才返回，不能卡死。
     - 重复调用 `app.shutdown()` 必须幂等（第二次调用直接安全返回，不报错不死锁）。
  2. 为 `TaskHive` 实现 `__enter__` 和 `__exit__`，支持 `with TaskHive(concurrency=2) as app:`，退出 `with` 代码块时自动执行 `app.shutdown(wait=True)`。
- **必写测试（`tests/test_v0_lifecycle.py`）**：
  - 提交若干慢任务后立即调用 `app.shutdown(wait=True)`，`shutdown` 返回时所有任务状态均为 `SUCCESS`，且工作线程均已 `is_alive() == False`。
  - `shutdown` 之后再次调用 `.delay()` 抛出 `RuntimeError`。
  - 连续调用两次 `app.shutdown()` 不报错；`with TaskHive() as app:` 块结束后自动完成关闭。

---

### [ ] Task 7：执行器接口抽象与 `ThreadPoolExecutor` 对照实现（对应 M0.8）

- **涉及文件**：`src/taskhive/sdk/executor.py`、`src/taskhive/sdk/app.py`、`tests/test_v0_lifecycle.py`
- **对应八股**：
  - `Python 面试题`：`6.5`（鸭子类型与多态）、`9.9`（线程池和进程池区别、`Future` 是什么）
  - `Python 自动化测试面试题`：`一、接口自动化 #6`（测试数据参数化 `@pytest.mark.parametrize`）、`#16`（并发测试）
- **功能要求**：
  1. 在 `executor.py` 中提炼出统一的 `BaseExecutor`（`ABC` 或 `Protocol`），规范 `submit(...)` 与 `shutdown(wait: bool = True)` 接口。
  2. 用标准库 `concurrent.futures.ThreadPoolExecutor` 实现 `StdThreadPoolExecutor`，具备与手写版一致的语义（状态流转、重试、异常保存、关闭后拒绝提交、幂等关闭）。
  3. `TaskHive` 支持切换执行器（例如 `TaskHive(concurrency=4, executor_cls=...)` 或 `executor_type="manual" | "threadpool"`）。
- **必写测试（`tests/test_v0_lifecycle.py`）**：
  - 使用 `@pytest.mark.parametrize` 参数化两种执行器，跑通提交、并发控制、异常处理、重试、优雅关闭全套用例。

---

### [ ] Task 8：v0 验收与复盘归档

- **涉及文件**：`docs/notes/v0_review.md`、`README.md`
- **对应八股**：
  - `Git 命令面试题`：`#4`（Git 工作区域流转）、`#21`（`git tag` 轻量标签与附注标签）
- **验收清单**：
  1. 运行 `uv run pytest`，全部测试通过，无残留未退出的后台线程。
  2. 新建 `docs/notes/v0_review.md`，记录手写 `Queue + Thread` 执行器与标准库 `ThreadPoolExecutor` 的实现差异（例如标准库是如何唤醒退出、如何用 `Future` 传递异常的）以及自己在实现过程中踩过的坑。
  3. 将 `README.md` 中的 `- [ ] v0 单机版` 改为 `- [x] v0 单机版`，更新 `docs/taskhive_roadmap.md` 末尾的进度表，提交代码并打上 `v0` 标签（`git tag v0`）。
