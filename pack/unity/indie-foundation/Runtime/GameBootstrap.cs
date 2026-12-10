using System;
using System.Linq;
using System.Reflection;
using UnityEngine;

namespace Bulings.Indie.Foundation
{
    [DisallowMultipleComponent]
    public sealed class GameBootstrap : MonoBehaviour
    {
        private const string EntryAssembly = "Bulings.Game.HotUpdate";
        private const string EntryType = "Bulings.Game.GameEntry";
        private static GameBootstrap active;
        private GameContext context;
        private IGameEntry entry;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void Reset() => active = null;

        private void Awake()
        {
            if (active != null)
            {
                Destroy(this);
                return;
            }
            active = this;
            DontDestroyOnLoad(gameObject);
            try
            {
                var type = LoadGameAssembly().GetType(EntryType, throwOnError: true);
                entry = (IGameEntry)Activator.CreateInstance(type);
                context = new GameContext();
                entry.Start(context);
            }
            catch (Exception exception)
            {
                Debug.LogError("Bulings 游戏启动失败。HybridCLR 构建请检查 DLL 和 AOT 元数据是否按目标平台导出。");
                Debug.LogException(exception, this);
                enabled = false;
            }
        }

        private void Update() => context?.Flow.Tick(Time.deltaTime);

        private void OnGUI() => entry?.Draw();

        private void OnDestroy()
        {
            if (active != this)
                return;
            try
            {
                entry?.Stop();
            }
            finally
            {
                try
                {
                    context?.Flow.Change(null);
                }
                finally
                {
                    active = null;
                }
            }
        }

        private static Assembly LoadGameAssembly()
        {
            var existing = AppDomain.CurrentDomain.GetAssemblies()
                .FirstOrDefault(assembly => assembly.GetName().Name == EntryAssembly);
            if (existing != null)
                return existing;
#if !UNITY_EDITOR
            var hot = Resources.Load<TextAsset>("BulingsHotUpdate/" + EntryAssembly + ".dll");
            if (hot != null)
            {
                var runtimeApi = Type.GetType("HybridCLR.RuntimeApi, HybridCLR.Runtime", throwOnError: true);
                var imageMode = runtimeApi.Assembly.GetType("HybridCLR.HomologousImageMode", throwOnError: true);
                var supplement = runtimeApi.GetMethod("LoadMetadataForAOTAssembly", new[] { typeof(byte[]), imageMode });
                var mode = Enum.Parse(imageMode, "SuperSet");
                foreach (var metadata in Resources.LoadAll<TextAsset>("BulingsHotUpdate/AOT"))
                {
                    int result = Convert.ToInt32(supplement.Invoke(null, new[] { (object)metadata.bytes, mode }));
                    if (result != 0)
                        throw new InvalidOperationException($"AOT 元数据 {metadata.name} 加载失败，错误码 {result}。");
                }
                return Assembly.Load(hot.bytes);
            }
#endif
            return Assembly.Load(EntryAssembly);
        }
    }
}
