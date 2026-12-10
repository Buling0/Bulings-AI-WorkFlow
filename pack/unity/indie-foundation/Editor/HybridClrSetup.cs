using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.PackageManager;
using UnityEditor.PackageManager.Requests;
using UnityEngine;

namespace Bulings.Indie.Foundation.Editor
{
    internal static class HybridClrSetup
    {
        private const string AssemblyName = "Bulings.Game.HotUpdate";
        private const string AssemblyPath = "Assets/_Game/HotUpdate/Bulings.Game.HotUpdate.asmdef";
        private const string GitPackage = "https://github.com/focus-creative-games/hybridclr_unity.git#v8.6.0";
        private const string Output = "Assets/_Game/Resources/BulingsHotUpdate";
        private static AddRequest installation;

        [MenuItem("Tools/Bulings/HybridCLR/1 安装官方包 (Unity 2022.3)")]
        private static void Install()
        {
            if (FindType("HybridCLR.Editor.Settings.HybridCLRSettings") != null || installation != null)
            {
                Debug.Log("HybridCLR 已安装或正在安装。");
                return;
            }
            installation = Client.Add(GitPackage);
            EditorApplication.update += Poll;
        }

        private static void Poll()
        {
            if (!installation.IsCompleted)
                return;
            EditorApplication.update -= Poll;
            if (installation.Status == StatusCode.Success)
                Debug.Log("HybridCLR 包已安装。请使用 HybridCLR > Installer 安装目标平台所需的 IL2CPP。");
            else
                Debug.LogError("HybridCLR 安装失败：" + installation.Error?.message);
            installation = null;
        }

        [MenuItem("Tools/Bulings/HybridCLR/2 注册热更程序集与配置 IL2CPP")]
        private static void Configure()
        {
            var type = RequireType("HybridCLR.Editor.Settings.HybridCLRSettings");
            var settings = new SerializedObject((UnityEngine.Object)type.GetProperty("Instance").GetValue(null));
            var assembly = AssetDatabase.LoadAssetAtPath<UnityEditorInternal.AssemblyDefinitionAsset>(AssemblyPath);
            if (assembly == null)
                throw new FileNotFoundException("找不到独游热更程序集定义。", AssemblyPath);

            var hotDefinitions = settings.FindProperty("hotUpdateAssemblyDefinitions");
            bool containsAssembly = false;
            for (int index = 0; index < hotDefinitions.arraySize; index++)
                containsAssembly |= hotDefinitions.GetArrayElementAtIndex(index).objectReferenceValue == assembly;
            if (!containsAssembly)
            {
                int index = hotDefinitions.arraySize;
                hotDefinitions.InsertArrayElementAtIndex(index);
                hotDefinitions.GetArrayElementAtIndex(index).objectReferenceValue = assembly;
            }

            var aot = settings.FindProperty("patchAOTAssemblies");
            foreach (var name in new[] { "mscorlib", "System", "System.Core", "Bulings.Indie.Foundation" })
            {
                bool exists = false;
                for (int index = 0; index < aot.arraySize; index++)
                    exists |= aot.GetArrayElementAtIndex(index).stringValue == name;
                if (!exists)
                {
                    int index = aot.arraySize;
                    aot.InsertArrayElementAtIndex(index);
                    aot.GetArrayElementAtIndex(index).stringValue = name;
                }
            }
            settings.FindProperty("enable").boolValue = true;
            settings.ApplyModifiedPropertiesWithoutUndo();
            type.GetMethod("Save").Invoke(null, null);
            var group = BuildPipeline.GetBuildTargetGroup(EditorUserBuildSettings.activeBuildTarget);
            PlayerSettings.SetScriptingBackend(NamedBuildTarget.FromBuildTargetGroup(group), ScriptingImplementation.IL2CPP);
            Debug.Log("已配置当前目标平台的 IL2CPP，并注册热更程序集：" + AssemblyName);
        }

        [MenuItem("Tools/Bulings/HybridCLR/3 生成并导出本地热更资源")]
        private static void GenerateAndExport()
        {
            if (!EditorBuildSettings.scenes.Any(scene => scene.enabled
                    && AssetDatabase.LoadAssetAtPath<SceneAsset>(scene.path) != null))
                throw new InvalidOperationException("请先在 Build Settings 添加并启用一个已保存的场景。");
            var target = EditorUserBuildSettings.activeBuildTarget;
            var util = RequireType("HybridCLR.Editor.SettingsUtil");
            var settings = RequireType("HybridCLR.Editor.Settings.HybridCLRSettings");
            var instance = settings.GetProperty("Instance").GetValue(null);
            var definitions = (UnityEngine.Object[])settings.GetField("hotUpdateAssemblyDefinitions").GetValue(instance);
            if (definitions == null || !definitions.Any(item => item != null && AssetDatabase.GetAssetPath(item) == AssemblyPath))
                throw new InvalidOperationException("请先注册独游热更程序集。");
            RequireType("HybridCLR.Editor.Commands.PrebuildCommand").GetMethod("GenerateAll").Invoke(null, null);

            string hotDir = (string)util.GetMethod("GetHotUpdateDllsOutputDirByTarget").Invoke(null, new object[] { target });
            string aotDir = (string)util.GetMethod("GetAssembliesPostIl2CppStripDir").Invoke(null, new object[] { target });
            var aot = (string[])settings.GetField("patchAOTAssemblies").GetValue(instance);
            var copies = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                { Path.Combine(Output, AssemblyName + ".dll.bytes"), Path.Combine(hotDir, AssemblyName + ".dll") }
            };
            foreach (var name in aot ?? Array.Empty<string>())
            {
                if (string.IsNullOrWhiteSpace(name) || Path.GetFileName(name) != name)
                    throw new InvalidOperationException("无效的 AOT 程序集名称：" + name);
                copies[Path.Combine(Output, "AOT", name + ".dll.bytes")] = Path.Combine(aotDir, name + ".dll");
            }
            foreach (var source in copies.Values)
            {
                if (!File.Exists(source))
                    throw new FileNotFoundException("未生成目标平台所需的 DLL。", source);
            }
            var aotOutput = Path.Combine(Output, "AOT");
            if (Directory.Exists(aotOutput) &&
                Directory.GetFiles(aotOutput, "*.dll.bytes").Any(file => !copies.ContainsKey(file)))
                throw new InvalidOperationException("AOT 输出目录含非当前配置的 DLL，请核对并移走旧产物后重试。");
            foreach (var copy in copies)
            {
                Directory.CreateDirectory(Path.GetDirectoryName(copy.Key));
                File.Copy(copy.Value, copy.Key, overwrite: true);
            }
            AssetDatabase.Refresh();
            Debug.Log($"已导出 {target} 的热更 DLL 和 AOT 元数据到 {Output}。");
        }

        private static Type RequireType(string name) => FindType(name)
            ?? throw new InvalidOperationException("请先安装官方 HybridCLR 包：" + name);

        private static Type FindType(string name) => AppDomain.CurrentDomain.GetAssemblies()
            .Select(assembly => assembly.GetType(name)).FirstOrDefault(type => type != null);
    }
}
