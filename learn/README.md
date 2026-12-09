# learn/ 练习目录

每周一个子目录，每个练习配一个测试文件：

```
learn/
├── week01/
│   ├── refs.py
│   └── test_w01_refs.py
├── week02/
│   ├── vector.py
│   └── test_w02_vector.py
...
```

- 测试文件名带上周数前缀（如 `test_w02_vector.py`），避免不同目录下的测试文件重名导致 pytest 报错
- 测试文件和被测代码放在同一个目录里，直接 `from vector import Vector2D` 即可
- 运行某一周的测试：`uv run pytest learn/week02`
