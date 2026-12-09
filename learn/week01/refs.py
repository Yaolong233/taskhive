# 第 1 周练习 1：对象、引用与可变性
# 任务：阅读下面 5 个 *_buggy 函数，找出其中的 bug，并完成对应的 *_fixed 函数。

# 1. 给任务打标签
def register_task_buggy(name: str, tags: list[str] = []) -> dict:
    tags.append("default")
    return {"name": name, "tags": tags}


def register_task_fixed(name: str, tags: list[str] | None = None) -> dict:
    # TODO: 修复可变默认参数 bug
    raise NotImplementedError


# 2. 基于默认配置生成一份新配置，并追加一个重试延迟
DEFAULT_CONFIG = {
    "timeout": 30,
    "retry": {"max_attempts": 3, "delays": [1, 2, 4]},
}


def make_config_buggy(extra_delay: int) -> dict:
    cfg = DEFAULT_CONFIG.copy()
    cfg["retry"]["delays"].append(extra_delay)
    return cfg


def make_config_fixed(extra_delay: int) -> dict:
    # TODO: 修复浅拷贝污染 DEFAULT_CONFIG 的 bug
    raise NotImplementedError


# 3. 初始化一个 rows × cols 的全 0 二维矩阵
def create_board_buggy(rows: int, cols: int) -> list[list[int]]:
    return [[0] * cols] * rows


def create_board_fixed(rows: int, cols: int) -> list[list[int]]:
    # TODO: 修复多行共享同一个列表引用的 bug
    raise NotImplementedError


# 4. 返回追加了汇总行的新列表（调用方不希望原 records 被改动）
def append_summary_buggy(records: list[dict]) -> list[dict]:
    total = sum(r["score"] for r in records)
    records.append({"name": "TOTAL", "score": total})
    return records


def append_summary_fixed(records: list[dict]) -> list[dict]:
    # TODO: 修复原地修改调用方传入列表的 bug
    raise NotImplementedError


# 5. 判断端口号是否等于期望值
def is_target_port_buggy(port: int, expected: int) -> bool:
    return port is expected


def is_target_port_fixed(port: int, expected: int) -> bool:
    # TODO: 修复用 is 比较值的 bug
    raise NotImplementedError
