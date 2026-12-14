# 整体验证

- 先确认 Unity MCP 连的是当前工程，按工作模式 Skill 的 [Unity MCP 验证顺序](../../work-feature/unity-mcp.md#验证) 采集编译、测试和运行证据。仅在 Unity MCP 和项目已有测试或命令都无法覆盖所需桌面交互时使用 Computer Use。
- 只有生命周期为 `frozen` 时才能向用户声称整体完成。
- `06-validation/README.md` 须按任务说明填写验证方式、场景结果、未验证边界与残留风险。用到 Computer Use 时记录具体步骤和回退原因。
- 场景偏差不是「无」时不能把结论记为 `passed`。
