# Bulings AI WorkFlow

个人 Unity 开发工作流。工作模式：读策划案和预制体，整理成可逐项完成的任务，再写代码。独游模式面向小规模游戏：第一次先立框架，再按纵向切片做功能，每个切片都要挂在框架的扩展点上。开发说明和完成后的功能说明都可以单独开关、单独指定路径。

装进 Unity 工程后，可以在 Codex 或 Cursor 对话里使用；也可以用命令行在本机拉起 Cursor Agent。

完整的上手流程见 [使用指南](docs/使用指南.md)。

## Windows 一键配置

双击本仓库里的 `setup.cmd`，按提示输入 Unity 工程路径。也可以从 PowerShell 直接给出路径：

```powershell
.\setup.cmd "D:\你的 Unity 工程"
```

电脑需要已有 Python 3.10+ 和 Codex 或 Cursor。脚本会创建或复用仓库的 `.venv`、按需安装 PyYAML、安装对话 Skill 并生成缺失的项目配置。重新打开 Unity 工程的会话后，Codex 可用 `$buling-ai`、`$buling-indie`、`$buling-bug`，Cursor 可用对应的斜杠命令。运行基于 Cursor SDK 的命令行 Agent 时，再按后文安装完整依赖和设置 API Key。

目标工程已有团队提供的小亮 Skill（`.agents/skills/xiaoliang-pm/scripts/login.mjs`）且电脑有 Node.js 时，脚本会启动扫码登录。已有项目会话文件时会跳过扫码，可用 `.\setup.cmd "工程路径" --login` 重跑登录。首次接入时，小亮 Skill 若未随工程提供，先从团队渠道获取并装进工程。工程中已有的小亮会话只供本机使用，请勿复制或提交 `.session/`。只需要基础 Skill 时，在命令末尾加 `--skip-xiaoliang`。

一键配置会保留已有工作流配置及同名 MCP 服务。重复安装时自动更新未被人工修改的 Skill 和命令，遇到本地修改或来源不明的同名文件时列出路径供核对。退出码 `0` 表示完成，`1` 表示基础安装失败，`2` 表示基础 Skill 已装好、小亮仍待接入。Unity 编辑器操作仍需要安装并启动 Unity MCP，Codex 需单独连接。SVN 提交仍需要本机 SVN 客户端、工程工作副本和账号权限。

## 部署：交给 AI

用 Codex 打开本仓库，把下面的话发给 AI，将路径换成你的 Unity 工程路径：

```text
请把当前 Bulings AI WorkFlow 部署到 Unity 工程「D:\你的Unity工程」。
先检查工程的 AGENTS.md、现有 Skill 和工作区改动，再按工程规则运行一键配置；
保留现有配置和无关文件。需要登录小亮时，把扫码步骤交给我。安装后核对 Codex 的 buling-bug Skill，
告诉我如何在新会话中使用，以及哪些功能尚未接通。
```

AI 会检查工程约定并选择合适的安装方式。目标工程在当前可写目录之外时，可能需要授权；工程自己的安装或修改确认要求也仍然适用。不要把 API key、密码或小亮 token 发到对话中。

## 敏感信息

工作、独游和 bug 对话入口都会读取敏感信息处理规则：限制读取和发送范围，避免输出凭据、个人信息及无关的公司项目资料，并在日志、文档和版本提交前检查。bug 单标题或链接与保密要求冲突时，AI 会先询问如何处理。不要将带凭据或查询参数的链接交给命令行 bug 入口。

命令行 bug 输入会对常见 token、邮箱、手机号和 Windows 个人目录做有限脱敏，但规则无法识别所有敏感信息；其他工作流文件、AI 输出和第三方工具也未经过统一程序化脱敏。工单链接、必要的标题和项目资料仍可能被保存或发送给所用 AI 服务；使用前请核对服务权限和目标位置，敏感内容请人工检查，不要依赖自动脱敏保证安全。

## 极简部署：手动执行

以下以 Windows PowerShell 为例。需要 Python 3.10+，目标目录必须包含 `Assets` 和 `ProjectSettings`；在**本工作流仓库根目录**执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m bulings init --project "D:\你的Unity工程"
```

安装后重新打开 Codex 或 Cursor 会话，在 Unity 工程中使用下面的入口。对话不需要 `CURSOR_API_KEY`；需要访问小亮、Unity 或 SVN 时，仍需对应登录、服务和权限。

| 工作流 | Codex 对话 | Cursor 对话 |
| --- | --- | --- |
| 批量修复 bug | `$buling-bug` 或「开始修 Bug」 | `/BulingBug` 或「开始修 Bug」 |
| 工作模式功能开发 | `$buling-ai` + 策划案和预制体 | `/BulingAI` + 策划案和预制体 |
| 独游模式策划与开发 | `$buling-indie` + 玩法灵感或策划案 | `/BulingIndie` + 玩法灵感或策划案 |

批量 bug 修复默认连续调查、修改和验证，不逐步请求确认；遇到阻断时只暂停受影响的单子，其他单子继续。无法执行的验证会在汇报中注明。SVN 提交和单子状态更新仍以用户确认修复成功为前提；平台权限审批仍然适用。命令行 `--bug` 批处理跳过功能流程图门禁，也不强制提供预制体。

对话流水线会在修改干净的 SVN 文件前按工单编号建立本地更改列表，方便在 TortoiseSVN 中区分。每轮结束时会移除本轮新关联且没有修改的文件标签。提交前仍需核对列表与 diff。更改列表仅属于本地工作副本，同一文件只能属于一个列表，不能拆分多个工单在同一文件中的改动。新增、删除、冲突或归属不明的文件须单独处理，不会强行分组。

工作模式、独游模式和 bug 修复中，关联工单的 SVN 提交使用统一工具：取得用户提交授权并核对文件归属后，每张单独提交，message 为单号、完整标题、链接三行；缺少信息时不编造。共享文件、未版本控制或删除的文件需单独处理。用户和项目规则对提交时机的要求仍然适用。

本工作流源码仓库的修改完成并验证后，按 `feat: 描述`、`fix: 描述`、`perf: 描述` 等格式自动提交本次改动；该规则不随工作流部署到 Unity 工程，也不会自动 push 或带上其他任务的修改。

工作和独游模式由工程 `.bulings/workflow.yaml` 的 `mode: work` 或 `mode: indie` 决定。独游入口要求 `mode: indie`。两端的对话直接执行 Skill；`bulings run`、`design` 等命令行 Agent 仍使用 Cursor SDK，不会使用 Codex 后端。安装时把共享规则放在 `.cursor/skills/`，Codex 入口从该目录读取规则；不要删除该目录。

`init` 按文件安装和升级 Cursor Skill、快捷命令以及三个 Codex Skill 入口。`.bulings/install-state.json` 记录安装文件的内容指纹。已有的 `.bulings/workflow.yaml` 和 MCP 同名服务会保留。Codex 的 Unity MCP 需在 Codex 自己的配置中单独配置。

SVN 工程安装时会列出可忽略的生成物，使用 `init --svn-ignore` 或一键配置的 `--svn-ignore` 才会写入规则。排查提交窗口里的空差异可使用 `bulings svn-check --project <Unity工程> --file <路径>`。对纯 LF/CRLF 差异，可再加 `--svn-clean-eol` 修复。详见[使用指南](docs/使用指南.md#23-仅本地不提交)。

## 准备命令行运行环境

使用 `bulings run` 等 Cursor Agent 命令时，需要环境变量 `CURSOR_API_KEY`（Cursor Dashboard → Integrations 里的用户 API key）。命令行使用 Cursor Python SDK，只在本机运行，工作目录是 Unity 工程，并且只加载该工程里的项目配置。安装和 Codex 对话不需要此密钥。

在仓库根目录：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

激活虚拟环境后可以直接用 `bulings`。未激活时用：

```powershell
.\.venv\Scripts\python.exe -m bulings
```

运行前设置密钥：

```powershell
$env:CURSOR_API_KEY = "cursor_..."
```

## 装进 Unity 工程

目标目录要有 `Assets` 和 `ProjectSettings`。

```powershell
bulings init --project <Unity工程>
```

这会安装 Cursor Skill 和 Codex 的 `$buling-bug` Skill。如果还没有 `<工程>/.bulings/workflow.yaml`，会写入一份示例。再次执行的覆盖范围见上面的部署说明。

## 在 Codex 或 Cursor 里修复 bug

在 Unity 工程运行 `bulings init --project <Unity工程>` 后，在 Cursor 输入 `/BulingBug`，或在 Codex 使用 `$buling-bug`。也可以直接说「开始修 Bug」，`/BuingBug` 是兼容拼写。单独发命令会查询小亮中当前身份经办且状态为「待办」或「重新打开」的缺陷和优化工单，列出单号、标题、类型、状态和链接。回复「全部」「1、3」或具体单号即可开始修选中的工单，也可以回复「暂不修」。发命令时直接附上单号或链接，可按指定工单启动批量修复。

在每个 Unity 工程的 `.bulings/xiaoliang.json` 中设置对应的小亮项目数字 ID，例如 `{"projectId": "123"}`。可以从本项目已有工单的接口详情字段 `project_id.id` 获取该 ID。工作流只列出该项目的工单，缺少项目 ID 时会提示补充配置。默认使用工程内的小亮扫码登录账号，需要指定经办人时可在同一文件中加上 `"assigneeId": "12345"`。工单可见性由登录账号权限决定。可运行 `bulings bug-list --project <Unity工程>` 验证配置，并用 `--assignee-id <小亮用户ID>` 临时指定经办人。会话过期时通过工程已有的小亮登录脚本重新扫码。

### Codex 和 Cursor 的小亮、小闪 MCP

常规团队安装用 `setup.cmd "D:\UnityProject"`。安装器向 `.codex/config.toml` 和 `.cursor/mcp.json` 合并缺失的服务，保留 Unity 和同名配置。已有同名配置不同、被禁用或配置无法解析时请按提示核对。`bulings init` 不执行此注册步骤。

旧工程遇到 Skill 冲突时，用 `setup.cmd "D:\UnityProject" --mcp-only` 只注册服务，不覆盖 Skill，不执行登录。该模式直接引用本机工作流仓库和 Python 环境，请保持路径有效，不要提交含本机路径的配置。旧版指令可能仍优先运行脚本，可直接指定使用 MCP。

小闪服务 `bulings-xiaoshan` 依赖 Node.js 和工程内 `.agents/skills/xiaoshan-docs/scripts/` 下的 `lib.mjs`、`list.mjs`、`read.mjs`。缺少依赖时跳过。小闪文档登录独立于小亮，按需在工程根目录运行 `node .agents/skills/xiaoshan-docs/scripts/login.mjs`。用 `list_docs`、`read_doc` 传入节点 `uuid`，底层脚本可能在本地缓存或下载内容。只有元数据时无法确认正文。注册不验证远端权限或网络，重开可信工程后分别查询一条工单和有权限的文档验证。

手动配置小亮的示例如下，路径需换成本机实际值。

```toml
[mcp_servers.bulings-xiaoliang]
command = 'C:\path\to\python.exe'
args = ['D:\UnityProject\.cursor\skills\buling-bug\xiaoliang_mcp.py', '--project', 'D:\UnityProject']
tool_timeout_sec = 120
```

信任该工程并重新打开 Codex 会话后，可以直接说「通过小亮 MCP 列出我的待办缺陷」或「通过小亮 MCP 查 GAME-123」。两个工具分别查询经办的待办或重新打开的缺陷与优化工单，以及按编号读取当前项目的工单详情。它们复用工程扫码会话，配置中无需填写令牌。

对话会逐条调查和修复，统一汇报待验证结果与需要确认的问题。安装器同时部署 Codex/Cursor 的批次完成 Hook；工程 Hook 需要在客户端信任/启用，使用时重开会话。每次选单后以会话 ID 保存进度到 `.bulings/bug-batches/`，未完成的批次在 Stop 时自动续跑，连续无进展或达到重试上限时保留待办并暂停。用户明确验收修复通过后，每个 bug 单独提交一次 SVN，提交信息包含单号、标题和链接。若改动与其他 bug 或已有修改混在同一文件，须先处理提交范围。Codex 对话执行无需 Cursor API key，`bulings run` 使用 Cursor SDK。安装或更新技能后如未被发现，请重启会话。

静态分析不足时，Codex 可以添加以 bug 编号标记的临时日志（例如 `[BUG-123]`），在 Unity 中复现并检查客户端接收和处理的数据。无法自行复现时会说明需要的操作和日志；诊断结束后清理临时代码，后端数据疑似异常时提供证据并提请确认。

修复前会检查工单附件和描述里的内嵌媒体。小亮附件可通过 `bulings bug-attachments --project <Unity工程> --mark <单号>` 下载到临时目录，AI 需实际查看相关图片、视频或日志；关键附件不可读时会说明并继续处理不依赖它的单子。当前下载入口仅支持小亮静态资源域、单文件最多 30 MiB；其他附件需要可用的授权连接器或用户提供。临时附件可能含敏感信息，使用后应按项目规则清理，不提交版本库。

用户明确验收后，对话工作流逐单提交 SVN，使用工程本地 `local_xiaoliang.py accept --project <Unity工程> --mark <单号> --revision <SVN数字修订号> --screenshot <截图路径>`，将验收通过时的真实截图上传至小亮评论，回读确认后再更新为「开发完成待测试」。可重复传入 `--screenshot`（最多 8 张 PNG/JPEG，每张 10 MiB）。失败时保留原截图和修订号，重试前核对评论与状态，避免重复提交。独立的 `bulings bug-commit` 命令只提交 SVN。

每条 bug 验收并完成 SVN 提交后，Codex 还会检查已启用的知识库，按实际代码更新受影响页面，并将该 bug 的知识库改动单独提交到 Git。无需更新时不创建空提交；无法安全分离其他改动或找不到可用 Git 仓库时会保留现场并报告。独立的 `bulings bug-commit` 命令不会执行知识库更新或 Git 提交。

## 在 Cursor 里用

用 Cursor 打开这个 Unity 工程（先跑过一次 `bulings init`，`.cursor/skills/` 里有 Skill）。对话里输入 `/BulingAI`（同一条也在 `/buling-ai`）。一条消息里两种写法都可以，也可以混用：

```text
/BulingAI
--design <策划案路径> --prefab <预制体路径> --name <功能名>

/BulingAI
<把策划案正文贴在这里>
<把预制体路径、@预制体，或预制体 YAML 贴在这里>
```

`--prefab` 可以写多次。只贴正文、没有策划案文件时，会把正文写到工程的 `docs/AI/Designs/<功能名>.md`（已有 `Docs/AI` 时跟那个目录）。当前对话自己做，不另起命令行 Agent。

两条线也都能在对话里直接说：

- **工作模式**：给出策划案和预制体路径。先分析，然后**用户确认流程图**，再一次做一项任务，全部完成后写功能说明。
  - 分析阶段先做**缺失分析**：按「策划（策划案和配置补充）/ 后端（协议号和协议缺的数据）/ 美术（预制体和需求不符、缺 UI 或预制体）/ 前端（显示逻辑不清晰）」四类整理。阻断性的补齐之前不进入写代码；非阻断性的等流程结束后汇总告知。
  - 同时写一份**流程图** `.bulings/runs/<功能名>/flow.md`（页面交互 + 数据流 + Mermaid），写完停在 `flow` 阶段。看完图跑 `bulings resume --confirm-flow` 才进入实现；`--no-flow` 或 `docs.flow.enabled: false` 可跳过。
  - **预制体节点绑定优先在预制体内用脚本完成**：已有序列化引用 → 工程的绑定脚本/生成器 → 用 Unity MCP 生成并绑定；不用 `transform.Find` / `GameObject.Find` 这类运行时按名字查找兜底。绑不了就在开发说明的「预制体绑定」里列出要用户补哪几个预制体。
- **独游模式**：先给一句话玩法灵感，让 Agent 按 `indie-design` 一轮轮出选项、写策划案；定稿后再按 `indie-feature` 先立框架、再按切片做功能。切片前同样先做这套缺失分析。

提示里如果点了阶段或任务编号，就只做那一段。例如只写开发说明、只重做 `T3`，或只推进「剧情」这一轮。

对话和命令行的确定性校验不一样：命令行会拒掉没推进的轮次、不存在的选项 id；对话里靠 Skill 自带的自检清单。两边写的是同一份文件，交替使用不会被推翻——下一次 `bulings design` 会按同一套规则检查已经写下的 `design.json`。

Cursor 没自动读到 Skill 时，直接把路径给它，例如 `.cursor/skills/indie-design/SKILL.md`、`.cursor/skills/indie-feature/SKILL.md`。升级本仓库后要重新 `bulings init`，否则工程里还是旧 Skill。

## 命令行

```powershell
bulings run --project <Unity工程> --design <策划案> --prefab <预制体> [--prefab <预制体> ...] [--name <功能名>] [--dev-spec <路径>] [--feature-doc <路径>] [--no-dev-spec] [--no-feature-doc] [--no-framework] [--model <模型>]
```

Agent 在本机运行，工作目录是 Unity 工程。模型默认是 `composer-2.5`，可以用 `--model` 或 `workflow.yaml` 的 `model` 覆盖。`{feature}` 来自 `--name`，否则用策划案文件名。

- 任务列表写到 `.bulings/runs/<功能名>/tasks.json`。关掉开发说明时也会写它。
- 开发说明默认是 `Docs/AI/DevSpecs/<功能名>.md`。
- 任务全部完成后，功能说明默认是 `Docs/AI/Features/<功能名>.md`。
- 每一轮只交给 Agent 一项任务。这项结束后如果还不是 `done`，命令就停下来。
- `mode: work` 时至少要给一个 `--prefab`；`mode: indie` 时可以不给。

同一功能还有未完成的运行时，`run` 不会再开一个 Agent。接着做：

```powershell
bulings resume --project <Unity工程> --run <功能名> [--confirm-flow | --no-flow]
```

不依赖阻塞项的任务会先做。轮到阻塞项时停下。`resume` 会把当前这项改回 `in_progress` 再做，原来的阻塞原因会带进提示。中断留下的 `in_progress` 会重做那一项。`resume` 用运行建立时的模式，`workflow.yaml` 的 `mode` 被改过会先报错。

工作模式分析完会停在 `flow` 阶段等确认：看完 `.bulings/runs/<功能名>/flow.md` 后加 `--confirm-flow` 才进入实现；`--no-flow` 跳过这张图。流程图没写出来、没有 mermaid 图或明显是空壳时，`--confirm-flow` 会拒绝并列出问题。

例外是分析阶段：这时出现的 `blocked` 任务就是缺失分析判定的阻断项，命令直接退出 `2`、按类别列出来，不进入写代码。补齐后 `resume`，`blocked` 任务会改回 `in_progress` 重做。非阻断的缺失不拦流程，写进开发说明和功能说明的「缺失与待补齐」，并在流程结束时汇总告知。

## 只读命令

```powershell
bulings status --project <Unity工程> [--json]
bulings doctor --project <Unity工程>
bulings audit --project <Unity工程> [--json]
```

- `status`：一屏看完策划案（轮次 / 是否定稿 / 维度确认数）、框架（是否就绪、系统与扩展点、漂移）、所有运行（阶段、任务完成数、阻断项），并给出下一步建议。
- `doctor`：逐项检查 `[OK]/[WARN]/[FAIL]`——Unity 工程、`workflow.yaml`、Skill、`CURSOR_API_KEY`、Unity MCP 可达性、框架状态。有 `FAIL` 时退出 `1`。
- `audit`：用 `git status` 看工作区改动，报三类风险：命中 `protectedPaths`（错误级，退出 `1`）、动了 `.meta`（警告）、改动落在 `codeRoots` 之外（提示）。不是 git 仓库时跳过。

## 独游模式

新建 Unity 2022.3 工程后运行 `bulings init --project "<Unity工程>" --indie`，或在 Windows 用 `.\setup.cmd "<Unity工程>" --indie --skip-xiaoliang`。安装器会部署轻量主体框架、起步游戏、调试与协议模拟，以及 HybridCLR 和 Luban 的接入入口。Unity 打开 **Tools → Bulings → 创建起步场景** 即可开始。已有独游工程可直接重跑 `init` 安装，保留项目自有的游戏代码和表格。[独游工具包使用说明](docs/独游工具包.md)

`workflow.yaml` 写 `mode: indie` 就用独游流程。它比工作模式多两道阶段：先是**策划案迭代**（`bulings design`，见下一节），然后是 **run 里的框架阶段**：

1. **建立框架**：工程里还没有可用的 `.bulings/indie/framework.json` 时，先落一套能承接新玩法的骨架（启动与生命周期、服务、事件、状态、配置、存档），写框架清单和框架文档。这一阶段不写玩法功能。
2. **拆切片**：先做和工作模式同一套缺失分析（策划 / 后端 / 美术 / 前端，分阻断与非阻断），再按纵向切片拆功能，一项任务 = 一条能自己验收完的能力。每项必须写 `framework`，取值来自框架的系统 id 或扩展点名；框架里还没有的写 `new: <说明>`。
3. **实现切片**：一轮一项。优先复用已有扩展点，确实需要新的就往框架清单里追加登记。
4. **功能说明**：写清挂载了哪些框架点、新增了哪些扩展点、下一个功能从哪接。

新玩法先安排一条能跑完一轮核心循环的最小可玩切片。玩家可感知的切片在任务中保存试玩入口、步骤、预期结果和实际观察。试玩失败会阻塞任务。当前无法运行时可记录待人工试玩，用 `bulings status --project <Unity工程>` 查看。

```powershell
bulings run --project <Unity工程> --design <策划案> [--name <功能名>]
```

- 框架清单 `.bulings/indie/framework.json`（工程级，Agent 写、工作流校验）；框架文档默认 `Docs/AI/Frameworks/<工程目录名>.md`，框架阶段结束时会检查它真的写出来了（`indie.framework.docEnabled: false` 可关闭这项要求）。
- 框架没写好（不存在、不合法，或 `status` 仍是 `draft`）时命令退出 2，不进入功能代码。
- 已经有可用框架时直接进分析和实现，只对登记过但磁盘上找不到的路径打警告（`root` 也参与检查；路径必须是相对工程根的）。
- `--no-framework` 或 `indie.framework.enabled: false` 跳过框架阶段，切片仍然要写 `new:` 登记扩展点。
- 切片引用了框架里不存在的挂载点时，在写代码前就停下，并列出可用挂载点。
- 拆切片时发现阻断性缺失（规则没定、缺数据字段、缺资源节点、显示逻辑说不清）时同样停在分析阶段，按类别列出来等补齐。
- 每项任务都要写 `slice`；`dependsOn` 指向不存在的 id、自依赖或成环，都会在写代码前报错。
- 独游模式下 `bulings split` 会拒绝执行；`bulings kb` 可以照常用。

框架选型、最小基线、反模式和产物格式见 [docs/独游模式说明.md](docs/独游模式说明.md)，装进工程的规则在 `.cursor/skills/indie-feature/`。这一轮补的校验和只读命令（策划案留痕、框架文档检查、切片依赖校验、`status` / `doctor` / `audit`）的需求与验收标准见 [docs/独游模式需求补充.md](docs/独游模式需求补充.md)。

## 策划案迭代

只有玩法灵感、还没有策划案时，先跑这条流程。一轮推进一个维度（玩法 → 剧情 → 风格 → 流程 → 收尾），每轮给你几个有代价的选项，选完再写厚一点，最后定稿：

```powershell
bulings design --project <Unity工程> --idea <灵感文件或一段文字> [--name <策划案名>]
bulings design --project <Unity工程> --name <策划案名> --decide G1[,S2]
bulings design --project <Unity工程> --name <策划案名> --note "想再休闲一点"
bulings design --project <Unity工程> --name <策划案名> --finish [--force]
bulings design --project <Unity工程> --name <策划案名> --history [--json]
```

- 每轮结束会把当前选项和「下一步该敲什么」打印出来；不带参数再跑一次可以只看进度（含建议轮次，到了会提示可以 `--finish`）。
- `--idea` 既可以是文件路径，也可以直接是一段文字（这时要给 `--name`）。
- 选项 id 用阶段字母加序号：玩法 `G1`、剧情 `S1`、风格 `A1`、流程 `F1`。选了不存在的 id 会直接拒绝并列出可用选项。
- 工作流会校验这一轮真的推进了：`round` 必须是上一轮 +1、迭代中的一轮至少 2 个选项、带 `--decide` / `--note` 的那一轮必须在 `chosen` 里留下记录、选过的 id 必须记到本轮、定稿时 `status` 必须是 `done` 且不再给选项。
- 定稿要求四个维度都确认，确实要放行加 `--force`；每轮都会检查策划案正文有没有真的更新，没变会警告（不阻断）。
- `--history` 列出每轮的阶段、选项和选择；每轮结束都会把 `design.json` 快照到 `.bulings/design/<策划案名>/rounds/<轮次>.json`。
- 定稿后打印 `bulings run --design` 的下一步命令，直接进入框架和功能开发。

产物：设计状态 `.bulings/design/<策划案名>/design.json`、灵感原文同目录 `brief.md`、策划案正文默认 `Docs/AI/GameDesigns/<策划案名>.md`。规则在 `.cursor/skills/indie-design/`。

## 接入 Unity MCP

`bulings init` 会按 `workflow.yaml` 的 `unity.mcp` 把 Unity MCP 服务合并写入 `<工程>/.cursor/mcp.json`（已有同名条目不覆盖，`enabled: false` 则不写）。默认指向 `http://localhost:8080/mcp`；用 stdio 启动的服务，填 `command`/`args` 并清空 `url`（填了 `command` 就优先用它）。你需要先在 Unity 里安装并启动所选的 MCP 插件——工作流只写连接信息，不绑定具体插件。

条目已经存在时 `init` 不会覆盖，改地址要直接改 `.cursor/mcp.json`；改完重启 Cursor 让它重新加载。

配置好后，Cursor 对话和命令行 Agent 都能用 MCP 刷新编译、读控制台、在编辑器里绑定预制体；规则见 Skill 里的 `unity-mcp.md`。工作模式分析阶段只读；独游模式的框架、分析、实现三个阶段都会带上 MCP 说明。连不上时 Agent 会如实说明，不会假装验证。

## 前端分离

策划案同时含客户端和服务端内容时，先把客户端部分分出来：

```powershell
bulings split --project <Unity工程> --design <策划案> [--name <功能名>] [--output <路径>] [--model <模型>]
```

Agent 按 `client-split` Skill 逐条归类，写出客户端需求文档，默认 `Docs/AI/ClientSpecs/{feature}.md`（`clientSplit.path` 可改）。文档含客户端需求清单（带编号和策划案出处）、服务端依赖、依赖的配置、涉及的预制体、待确认、已排除。归属不明的条目进「待确认」，不会自行归入客户端。

之后把这份文档当策划案：`bulings run --design <客户端需求文档> --prefab ...`。在 Cursor 里也可以直接说“把这份策划案的客户端部分分离出来”。

## AI 知识库

知识库是写给 Agent 看的工程说明：地图、约定、架构、模块页，默认放在 `Docs/AI/Knowledge/`（`knowledge.root` 可改）。

```powershell
bulings kb --project <Unity工程> --action init
bulings kb --project <Unity工程> --action update --name <功能名>
bulings kb --project <Unity工程> --action check
```

- `init`：读代码建立知识库，已有页面只补缺，不覆盖人工内容。
- `update`：功能做完后，按该功能的 `tasks.json` 只更新受影响的页面。
- `check`：只读核对，把过期、缺失、冲突、孤儿页写到 `CHECK.md`，由你决定是否修复。

建好后（`MAP.md` 存在），`run` 会自动把地图交给 Agent，并在功能说明写完后提示它维护受影响的页面。`knowledge.enabled: false` 可整体关闭。内容以代码为准，读不到证据的写进「待核实」。

## 配置

`.bulings/workflow.yaml` 里，空字符串和空数组表示未配置。工作流会从工程推断目录、命名空间和程序集，写进开发说明的「推断的项目约定」，不把这些推断当成必须遵守的规范。

```yaml
mode: work              # work 或 indie
model: composer-2.5
unity:
  mcp:
    enabled: true
    server: unity
    url: http://localhost:8080/mcp
    command: ""
    args: []
knowledge:
  enabled: true
  root: Docs/AI/Knowledge
clientSplit:
  path: Docs/AI/ClientSpecs/{feature}.md
indie:
  framework:            # 仅 mode: indie 时使用
    enabled: true
    plan: .bulings/indie/framework.json
    doc: Docs/AI/Frameworks/{game}.md   # {game} 取工程目录名
    docEnabled: true   # false 时不要求写框架文档
    paradigm: ""       # 留空由 Agent 按 frameworks.md 选型
  design:               # 仅 mode: indie 时使用，bulings design 的配置
    path: Docs/AI/GameDesigns/{feature}.md
    rounds: 4          # 建议轮次：玩法 → 剧情 → 风格 → 流程
    options: 3         # 每轮给几个选项，2-5
docs:
  devSpec:
    enabled: true
    path: Docs/AI/DevSpecs/{feature}.md
  featureDoc:
    enabled: true
    path: Docs/AI/Features/{feature}.md
  flow:                 # 工作模式的流程图门禁
    enabled: true
    path: .bulings/runs/{feature}/flow.md
project:
  codeRoots: []
  namespaces: []
  asmdefs: []
  ui:
    framework: ""
    binding: ""
    notes: ""
  architecture: ""
  style: ""
  protectedPaths: []    # 这些路径不允许改
```

`mode: work` 是默认值，行为和之前一样。`mode: indie` 时先用 `bulings design` 迭代出策划案，`run` / `resume` 再走独游流程（先立框架，再按切片做功能），详见上文和 [独游模式说明](docs/独游模式说明.md)。

## 退出码

- `0`：完成
- `1`：没有启动（参数、配置、密钥，或启动 Agent 失败）；`doctor` 有 `FAIL`；`audit` 有错误级问题
- `2`：已经启动但没有做完（这一轮失败或被取消、任务阻塞，或 `tasks.json` / `framework.json` / `design.json` 不合法）

## 本版本不做的事

不调用 Unity 批处理编译（编辑器内的 MCP 刷新不受此限），也不自动创建 git commit。

Bug 修复完成并由用户验证成功后，可对每个 bug 分别执行 `bulings bug-commit --project <Unity工程> --run <slug> --file <修复文件>` 提交 SVN；多个文件重复使用 `--file`。执行该命令即表示用户确认验证通过，提交信息分三行使用单号、标题和链接；如原输入只有链接，需用 `--bug-title "<完整标题>"` 补充标题，否则不会提交。请逐个核对提交文件：命令不会自动区分同一文件中其他未提交改动。被删除的文件或尚未加入 SVN 的新文件需要先用 SVN 客户端处理。
