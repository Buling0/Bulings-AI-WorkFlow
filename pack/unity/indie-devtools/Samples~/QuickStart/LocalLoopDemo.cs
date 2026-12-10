using UnityEngine;

namespace Bulings.Indie.DevTools.Samples
{
    public sealed class LocalLoopDemo : MonoBehaviour
    {
#if UNITY_EDITOR
        private System.IDisposable requestButton;
        private System.IDisposable injectButton;

        private void OnEnable()
        {
            if (!Application.isPlaying)
                return;

            ProtocolMock.Incoming += Receive;
            requestButton = DebugActions.Register("示例", "发送 demo.ping", Send);
            injectButton = DebugActions.Register("示例", "直接下发 demo.pong",
                () => ProtocolMock.Inject("demo.pong", "{\"message\":\"本地下发\"}"));
        }

        private void OnDisable()
        {
            ProtocolMock.Incoming -= Receive;
            requestButton?.Dispose();
            injectButton?.Dispose();
        }

        private static void Send()
        {
            if (!ProtocolMock.TryRespond("demo.ping"))
                Debug.Log("没有命中 demo.ping 的本地规则。示例没有服务器连接。");
        }

        private static void Receive(string messageId, string payload)
        {
            if (messageId != "demo.pong")
                return;

            var response = JsonUtility.FromJson<Pong>(payload);
            Debug.Log("收到 demo.pong：" + response.message);
        }

        [System.Serializable]
        private sealed class Pong
        {
            public string message = "";
        }
#endif
    }
}
