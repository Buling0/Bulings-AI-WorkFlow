# Bulings 独游调试工具

Unity 2022.3 中打开 **Tools → Bulings**。

## 调试工具

Play 模式下查看场景和帧耗时、设置帧率上限和时间缩放。窗口关闭或退出 Play 时恢复该窗口修改过的值。游戏可以通过 `DebugActions.Register(组名, 按钮名, 回调)` 添加按钮，返回的 `IDisposable` 在 `OnDisable` 里释放。

## 协议模拟

在游戏接收层订阅 `ProtocolMock.Incoming`，把消息 ID 和原始 JSON 交给现有接收处理器，并在离开时解绑。在发送适配层调用 `ProtocolMock.TryRespond(请求 ID)`。返回 true 表示该次请求已被模拟规则消费。用于模拟丢包或超时时，保留空回包列表。

- **下发消息**在 Play 模式直接调用本地接收处理器。
- **回包规则**按列表顺序使用第一条启用且匹配请求 ID 的规则，依次发出它的回包。关闭模拟或没有命中时，发送适配层自行决定如何继续。启用后点击保存，规则存入本机 `UserSettings/BulingsProtocolMock.json`。
- 游戏代码引用调试或模拟 API 时包在 `#if UNITY_EDITOR` 中。自定义 asmdef 需引用 `Bulings.Indie.DevTools`。

Unity Package Manager 中选中 **Bulings Indie Dev Tools**，导入 Samples 的「本地调试示例」。在测试场景空物体上挂 `LocalLoopDemo`。进入 Play 后，调试面板可以直接发送 `demo.pong`，也可以触发 `demo.ping`。在规则页给 `demo.ping` 添加 `demo.pong` 回包，例如 `{"message":"本地回包"}`，保存并启用后可在 Console 看到实际接收结果。

**Tools → Bulings → 运行工具自检**可验证按钮注册、规则优先级、回包顺序和空回包规则。
