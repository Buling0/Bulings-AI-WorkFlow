using System;
using System.IO;
using UnityEngine;

namespace Bulings.Indie.Foundation
{
    public sealed class JsonSave
    {
        private readonly string folder;

        internal JsonSave(string basePath) => folder = Path.Combine(basePath, "Saves");

        public T Read<T>(string slot) where T : class
        {
            string path = SlotPath(slot);
            if (!File.Exists(path))
                return null;
            return JsonUtility.FromJson<T>(File.ReadAllText(path))
                ?? throw new IOException("存档不是有效的 JSON 对象：" + slot);
        }

        public void Write<T>(string slot, T value) where T : class
        {
            if (value == null)
                throw new ArgumentNullException(nameof(value));
            string path = SlotPath(slot);
            Directory.CreateDirectory(folder);
            string temporary = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
            try
            {
                File.WriteAllText(temporary, JsonUtility.ToJson(value, true));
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

        private string SlotPath(string slot)
        {
            if (string.IsNullOrWhiteSpace(slot) || slot.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0
                || slot.Contains("/") || slot.Contains("\\") || slot == "." || slot == "..")
                throw new ArgumentException("请使用普通存档名。", nameof(slot));
            return Path.Combine(folder, slot + ".json");
        }
    }

    public static class LubanJson
    {
        public static T[] ReadRows<T>(TextAsset asset)
        {
            if (asset == null)
                throw new ArgumentNullException(nameof(asset));
            string json = asset.text.Trim().TrimStart('\uFEFF').TrimStart();
            if (!json.StartsWith("[", StringComparison.Ordinal) || !json.EndsWith("]", StringComparison.Ordinal))
                throw new ArgumentException("配置应为 Luban 生成的 JSON 数组：" + asset.name, nameof(asset));
            return JsonUtility.FromJson<Rows<T>>("{\"rows\":" + json + "}").rows;
        }

        [Serializable]
        private sealed class Rows<T>
        {
            public T[] rows = Array.Empty<T>();
        }
    }
}
