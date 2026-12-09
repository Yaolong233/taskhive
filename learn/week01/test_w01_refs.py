from refs import (
    DEFAULT_CONFIG,
    append_summary_buggy,
    append_summary_fixed,
    create_board_buggy,
    create_board_fixed,
    is_target_port_buggy,
    is_target_port_fixed,
    make_config_buggy,
    make_config_fixed,
    register_task_buggy,
    register_task_fixed,
)


def test_register_task():
    # TODO: 证明 buggy 版本有 bug，并验证 fixed 版本正确
    raise NotImplementedError


def test_make_config():
    # TODO: 证明 buggy 版本会污染 DEFAULT_CONFIG，并验证 fixed 版本不会
    # 提示：测试完 buggy 版本后注意恢复 DEFAULT_CONFIG，避免影响后续测试
    raise NotImplementedError


def test_create_board():
    # TODO: 证明 buggy 版本改一格会影响其他行，并验证 fixed 版本各行独立
    raise NotImplementedError


def test_append_summary():
    # TODO: 证明 buggy 版本会修改原 records，并验证 fixed 版本不污染原数据
    raise NotImplementedError


def test_is_target_port():
    # TODO: 用大整数（如 int("8080")）证明 buggy 版本会出错，并验证 fixed 版本正确
    raise NotImplementedError
