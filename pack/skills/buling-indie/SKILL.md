---
name: buling-indie
description: 在 Cursor 或 Codex 中从玩法灵感迭代独游策划，并按框架和纵向切片开发 Unity 游戏。
---

# 独游模式

当前对话就是执行者。先读工程的 `AGENTS.md`（存在时）、`.bulings/workflow.yaml` 和项目约定，遵守项目规则。此入口要求 `mode: indie`；配置不同则提示用户如何切换，不擅自修改配置。

执行前读取并遵守 `.cursor/skills/buling-privacy/SKILL.md`，包括策划、文档、诊断和汇报。

功能关联工单且用户授权 SVN 提交时，读取并遵守 `.cursor/skills/buling-svn/SKILL.md`，逐单提交并使用单号、完整标题、链接三行格式。

需求明确、范围小、可回退且不覆盖用户已有改动的低风险修改，直接实施并验证，无需事先征求确认。涉及玩法选择、验收目标或无法安全处理已有改动时，询问必要的信息；策划定稿和工程明确要求的阶段门禁仍需遵循。

用户提供玩法灵感时，先读取并遵循 `.cursor/skills/indie-design/SKILL.md`，按轮次向用户提供选项，保存原始灵感和设计状态；在用户确认定稿前不要开始功能开发。已有定稿策划时读取 `.cursor/skills/indie-feature/SKILL.md`，按其框架、分析和纵向切片阶段执行。需要时读取同目录的模板和参考文件。已有工程框架或未完成状态先检查并复用，不覆盖用户已有内容。

策划或实现存在阻断性歧义时提出具体问题，不虚构要求；各阶段如实报告修改、验证及未完成事项。不要调用依赖 Cursor 的 `bulings run` 来代替当前对话执行。
