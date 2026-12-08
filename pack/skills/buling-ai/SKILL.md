---
name: buling-ai
description: >-
  在 Cursor 或 Codex 对话里按工作模式或独游模式开发 Unity 功能。用户提供策划案、
  预制体、--design、--prefab 或 --name 时使用。
disable-model-invocation: true
---

# BulingAI

当前 Cursor 或 Codex 对话就是执行者，不另起 `bulings run`。先读工程的 `AGENTS.md`（存在时）、`.bulings/workflow.yaml` 和项目约定；遵守工程规则及用户明确要求。工作模式读 `.cursor/skills/work-feature/SKILL.md`；`mode: indie` 时读 `.cursor/skills/indie-feature/SKILL.md`。如果独游模式输入是玩法灵感而非已定稿策划案，先按 `.cursor/skills/indie-design/SKILL.md` 迭代并定稿，再按独游功能 Skill 建框架和切片。需要的规则或输入不可用时说明，不要假装完成。

执行前读取并遵守 `.cursor/skills/buling-privacy/SKILL.md`；适用于 Cursor 和 Codex、所有阶段及生成的文档。

功能关联工单且用户授权 SVN 提交时，读取并遵守 `.cursor/skills/buling-svn/SKILL.md`，逐单提交并使用单号、完整标题、链接三行格式。

需求明确、范围小、可回退且不会覆盖用户已有改动的低风险修改，直接实施并做适当验证，无需事先征求确认。仅在需求歧义会影响结果、存在无法安全处理的已有改动、超出授权范围或工具要求审批时停下说明。工作模式流程图门禁和独游策划定稿等已有阶段确认仍按用户及工程的明确要求执行。

当前目录没有 `Assets` 和 `ProjectSettings` 时停下来，请用户在 Cursor 或 Codex 打开 Unity 工程后再发这条指令。

## 输入

同一条消息里两种写法都可以，也可以混用。`--prefab` 可以写多次。

```text
--design <策划案路径>
--prefab <预制体路径>
--name <功能名>
```

直接贴入时：

- 策划案是去掉参数行之后的正文，或消息里的策划文档。
- 预制体是 `@` 引用、附件、以 `.prefab` 结尾的路径，或整段以 `%YAML` 开头的预制体文本。可以有多个。

## 整理成路径

- 有 `--design` 或策划文档路径：用那个路径。
- 只有贴进来的正文：写入策划案文件。工程里已有 `docs/AI` 或 `Docs/AI` 时跟已有目录，否则用 `docs/AI/Designs/<功能名>.md`。已存在则覆盖这一次贴入的正文，并在回复里写明路径。
- 预制体优先用工程里的 `.prefab`。只有 YAML、对不上已有文件时，不要写入 `Assets`，停下来问要改哪一个预制体。
- 功能名用 `--name`。没有则用策划案文件名（不含扩展名）。贴入正文时用第一个一级标题；还没有就用 `未命名功能`，并在回复里写明这个名字。

工作模式缺策划案或必要预制体时说明缺什么；独游模式允许没有预制体。不要猜内容。

## 阶段

消息里点了阶段或任务编号时，只做那一段，规则与对应 Skill 相同。没点名就从分析做到完成，一次一项任务。
