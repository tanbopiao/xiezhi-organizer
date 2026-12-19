# Contributing / 贡献指南

感谢关注獬豸 Xiezhi。欢迎 issue 与 PR。

## 开发环境

```bash
git clone https://github.com/tanbopiao/xiezhi-organizer.git
cd xiezhi-organizer
pip install -e ".[dev,mcp]"
pytest
xiezhi-organizer --selftest
```

## 纪律（提交前自查）

1. **零第三方依赖红线**：`src/xiezhi_organizer/core.py` 只允许标准库。需要新依赖的功能放 optional extra 或独立模块。
2. **自检全绿**：`--selftest` 与 `pytest` 必须全过；修 bug 必须先补一个能复现的测试。
3. **凭据不入档**：任何 token、密码、内网地址不得出现在代码、测试、示例或 issue 中。
4. **跑完不等于成功**：新功能若产生「成功」结论，必须说明验收判据；能落盘校验的必须落盘校验。
5. **单文件克制**：核心保持单文件可复制形态，这是本项目的可用性承诺。

## 提交格式

`type(scope): summary`，type 取 `feat / fix / test / docs / refactor`。
