# Security Policy / 安全策略

## Supported Versions

| Version | Supported |
| --- | --- |
| 0.1.x | ✅ |

## Reporting a Vulnerability

请通过 [GitHub Security Advisories](https://github.com/tanbopiao/xiezhi-organizer/security/advisories/new) 私密报告，不要在公开 issue 中披露细节。我们会在 7 天内确认收到，并在修复后致谢报告者（如愿意）。

## 安全设计要点

- **凭据不入库**：引擎不持有任何凭据。注册表只描述节点与策略，认证信息由执行器侧自行持有并通过适配器注入。
- **错误信息不外泄**：执行器异常只回传错误码与截断后的摘要（120 字符），不回显堆栈。
- **零依赖面**：核心仅使用 Python 标准库，供应链攻击面最小化。MCP 封装为可选 extra，不装不引入。
- **探活最小权限**：TCP 探活只做连接测试，不发送业务数据。
