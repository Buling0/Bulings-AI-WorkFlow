---
name: buling-svn
description: 为功能或缺陷工单执行逐单 SVN 提交，并保持工单号、标题、链接三行格式。
---

# SVN 工单提交

验收后唯一提交入口为 `python .cursor/skills/buling-svn/svn_ticket_commit.py --project . --mark <单号> --title <完整标题> --url <原始链接> --file <文件> [--file <文件> ...]`。先读取 `.cursor/skills/buling-svn/SKILL.md`，逐单核对小亮详情中的编号、完整标题和链接（保留数字 ID）。禁止会话手写 `svn commit`、`svn ci` 或自建脚本代交。工具缺失、校验失败或执行异常时停止该单并报告，禁止降级提交。退出码 2 表示已提交但核验失败，只允许回读排查，禁止重提。

本规则适用于工作模式、独游模式和 bug 修复中有明确工单的 SVN 提交。用户已授权提交后，每个工单单独提交，message 必须是单号、完整标题、工单链接三行，真实换行，不加其他前后缀。读取单子或用户提供的原文核对完整标题与链接；没有可靠的单号、标题或链接时先询问，不编造、不退化为摘要。遵循 `.cursor/skills/buling-privacy/SKILL.md`，不得提交凭据或不允许进入版本历史的信息。

检查 `svn status`、diff 和工单归属，只选择本工单的具体文件；若一个文件混有其他工作或用户原有修改且无法安全分离，停止该单提交并说明。关联更改列表只是本地文件标签，不证明每一行属于同一单子。确认范围和用户授权后，使用 `python .cursor/skills/buling-svn/svn_ticket_commit.py --project <工程> --mark <单号> --title <完整标题> --url <工单链接> --file <文件> [--file <文件> ...]`。这个命令直接执行 SVN 提交；修改代码本身、自动测试通过或查看方案不表示授权提交。提交成功后记录单号和修订号并回读日志核对三行；回读失败时报告已提交但未验证，不重复提交。不要用手写简写 message 绕过此规则。命令不可用时报告，不要声称格式已受程序保证。
