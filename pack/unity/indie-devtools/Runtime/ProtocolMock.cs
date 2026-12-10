#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace Bulings.Indie.DevTools
{
    /// <summary>Local simulation on Unity's main thread. Receives and emits no network traffic.</summary>
    public static class ProtocolMock
    {
        private static MockSettings settings;

        public static event Action<string, string> Incoming;

        /// <summary>Returns true when a rule consumed the request, including rules with zero responses.</summary>
        public static bool TryRespond(string requestId)
        {
            if (!Application.isPlaying)
                return false;

            if (settings == null)
            {
                try
                {
                    settings = MockSettings.Load();
                }
                catch (Exception exception) when (exception is IOException || exception is ArgumentException
                                                  || exception is UnauthorizedAccessException)
                {
                    Debug.LogError("Bulings 协议模拟配置无法读取：" + exception.Message);
                    settings = new MockSettings();
                }
            }

            return Dispatch(settings, requestId, message => Publish(message.id, message.payload));
        }

        /// <summary>Injects a message into registered local receive adapters during Play Mode.</summary>
        public static bool Inject(string messageId, string payload)
        {
            return Application.isPlaying && !string.IsNullOrWhiteSpace(messageId)
                && Publish(messageId.Trim(), payload ?? string.Empty);
        }

        internal static bool Dispatch(MockSettings config, string requestId, Action<MockMessage> publish)
        {
            if (!config.enabled || string.IsNullOrWhiteSpace(requestId))
                return false;
            foreach (var rule in config.rules)
            {
                if (!rule.enabled || !string.Equals(rule.request, requestId.Trim(), StringComparison.Ordinal))
                    continue;
                foreach (var message in rule.responses)
                    publish(message);
                return true;
            }
            return false;
        }

        internal static void Reload() => settings = null;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void Reset()
        {
            settings = null;
            Incoming = null;
        }

        private static bool Publish(string messageId, string payload)
        {
            var listeners = Incoming;
            if (listeners == null)
            {
                Debug.LogWarning("Bulings 协议模拟没有接收方：" + messageId);
                return false;
            }

            var delivered = false;
            foreach (Action<string, string> listener in listeners.GetInvocationList())
            {
                try
                {
                    listener(messageId, payload);
                    delivered = true;
                }
                catch (Exception exception)
                {
                    Debug.LogException(exception);
                }
            }
            return delivered;
        }
    }

    [Serializable]
    internal sealed class MockSettings
    {
        public bool enabled;
        public List<MockRule> rules = new List<MockRule>();

        internal static string FilePath => Path.GetFullPath(Path.Combine(
            Application.dataPath, "..", "UserSettings", "BulingsProtocolMock.json"));

        internal static MockSettings Load()
        {
            if (!File.Exists(FilePath))
                return new MockSettings();
            var loaded = JsonUtility.FromJson<MockSettings>(File.ReadAllText(FilePath));
            if (loaded == null)
                throw new IOException("配置文件不是规则对象。");
            loaded.Validate();
            return loaded;
        }

        internal void Save()
        {
            Validate();
            string path = FilePath;
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            string temporary = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
            try
            {
                File.WriteAllText(temporary, JsonUtility.ToJson(this, true));
                if (File.Exists(path))
                    File.Replace(temporary, path, null);
                else
                    File.Move(temporary, path);
            }
            finally
            {
                File.Delete(temporary);
            }
        }

        private void Validate()
        {
            if (rules == null)
                throw new ArgumentException("缺少规则列表。");
            foreach (var rule in rules)
            {
                if (rule == null || rule.responses == null || string.IsNullOrWhiteSpace(rule.request))
                    throw new ArgumentException("每条规则都需要请求 ID 和回包列表。");
                rule.request = rule.request.Trim();
                foreach (var message in rule.responses)
                {
                    if (message == null || string.IsNullOrWhiteSpace(message.id))
                        throw new ArgumentException("每条回包都需要消息 ID。");
                    message.id = message.id.Trim();
                    message.payload = message.payload ?? string.Empty;
                }
            }
        }
    }

    [Serializable]
    internal sealed class MockRule
    {
        public bool enabled = true;
        public string request = "";
        public List<MockMessage> responses = new List<MockMessage>();
    }

    [Serializable]
    internal sealed class MockMessage
    {
        public string id = "";
        public string payload = "{}";
    }
}
#endif
