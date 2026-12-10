using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

namespace Bulings.Indie.DevTools.Editor
{
    public static class DevToolsSelfTest
    {
        [MenuItem("Tools/Bulings/运行工具自检")]
        public static void Run()
        {
            var initialCount = DebugActions.Snapshot().Length;
            var executions = 0;
            using (DebugActions.Register("自检", "计数", () => executions++))
            {
                var actions = DebugActions.Snapshot();
                Require(actions.Length == initialCount + 1, "调试按钮注册失败。");
                actions[initialCount].Run();
            }
            Require(executions == 1 && DebugActions.Snapshot().Length == initialCount, "调试按钮执行或注销失败。");

            var config = new MockSettings
            {
                rules = new List<MockRule>
                {
                    new MockRule { request = "demo.ping", enabled = false },
                    new MockRule
                    {
                        request = "demo.ping",
                        responses = new List<MockMessage>
                        {
                            new MockMessage { id = "demo.pong", payload = "{\"value\":1}" },
                            new MockMessage { id = "demo.updated", payload = "{\"value\":2}" }
                        }
                    },
                    new MockRule { request = "demo.ping" },
                    new MockRule { request = "demo.timeout" }
                }
            };
            var received = new List<string>();
            Action<MockMessage> capture = message => received.Add(message.id + ":" + message.payload);
            Require(!ProtocolMock.Dispatch(config, "demo.ping", capture), "总开关关闭时不应消费请求。");
            config.enabled = true;
            config = JsonUtility.FromJson<MockSettings>(JsonUtility.ToJson(config));
            Require(ProtocolMock.Dispatch(config, "demo.ping", capture), "请求没有命中模拟规则。");
            Require(received.Count == 2 && received[0] == "demo.pong:{\"value\":1}"
                && received[1] == "demo.updated:{\"value\":2}", "回包顺序或 JSON 内容不一致。");
            Require(ProtocolMock.Dispatch(config, "demo.timeout", capture) && received.Count == 2,
                "空回包规则应消费请求。");
            Require(!ProtocolMock.Dispatch(config, "demo.unmatched", capture), "未匹配请求不应被消费。");
            Debug.Log("BULINGS_INDIE_DEVTOOLS_SELF_TEST_PASS");
        }

        private static void Require(bool condition, string message)
        {
            if (!condition)
                throw new InvalidOperationException(message);
        }
    }
}
