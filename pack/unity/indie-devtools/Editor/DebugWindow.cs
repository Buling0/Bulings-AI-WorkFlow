using System;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Bulings.Indie.DevTools.Editor
{
    internal sealed class DebugWindow : EditorWindow
    {
        private Vector2 scroll;
        private string feedback = "";
        private int? originalFrameRate;
        private float? originalTimeScale;

        [MenuItem("Tools/Bulings/调试工具")]
        private static void Open() => GetWindow<DebugWindow>("Bulings 调试");

        private void OnEnable() => EditorApplication.playModeStateChanged += OnPlayModeChanged;

        private void OnDisable()
        {
            EditorApplication.playModeStateChanged -= OnPlayModeChanged;
            Restore();
        }

        private void OnInspectorUpdate() => Repaint();

        private void OnPlayModeChanged(PlayModeStateChange state)
        {
            if (state == PlayModeStateChange.ExitingPlayMode)
                Restore();
            feedback = "";
            Repaint();
        }

        private void OnGUI()
        {
            if (!EditorApplication.isPlaying)
            {
                EditorGUILayout.HelpBox("进入 Play 模式后使用调试按钮。", MessageType.Info);
                return;
            }

            EditorGUILayout.LabelField("场景", SceneManager.GetActiveScene().name);
            if (Time.unscaledDeltaTime > 0f)
                EditorGUILayout.LabelField("上一帧", $"{Time.unscaledDeltaTime * 1000f:F1} ms");
            var rate = EditorGUILayout.DelayedIntField("帧率上限 (-1 为默认)", Application.targetFrameRate);
            if (rate != Application.targetFrameRate && (rate == -1 || rate > 0))
            {
                originalFrameRate ??= Application.targetFrameRate;
                Application.targetFrameRate = rate;
            }
            if (QualitySettings.vSyncCount > 0)
                EditorGUILayout.HelpBox("当前启用垂直同步，编辑器可能忽略帧率上限。", MessageType.Info);
            EditorGUI.BeginChangeCheck();
            var scale = EditorGUILayout.Slider("时间缩放", Time.timeScale, 0f, 4f);
            if (EditorGUI.EndChangeCheck() && !Mathf.Approximately(scale, Time.timeScale))
            {
                originalTimeScale ??= Time.timeScale;
                Time.timeScale = scale;
            }
            if ((originalFrameRate.HasValue || originalTimeScale.HasValue) && GUILayout.Button("恢复本次调试修改"))
                Restore();

            var actions = DebugActions.Snapshot();
            if (actions.Length == 0)
                EditorGUILayout.HelpBox("游戏可通过 DebugActions.Register 注册项目按钮。", MessageType.Info);
            scroll = EditorGUILayout.BeginScrollView(scroll);
            foreach (var group in actions.GroupBy(action => action.Group))
            {
                EditorGUILayout.LabelField(group.Key, EditorStyles.boldLabel);
                foreach (var action in group)
                {
                    if (!GUILayout.Button(action.Label))
                        continue;
                    try
                    {
                        action.Run();
                        feedback = "已执行：" + action.Label;
                    }
                    catch (Exception exception)
                    {
                        feedback = "执行失败：" + exception.Message;
                        Debug.LogException(exception);
                    }
                }
            }
            EditorGUILayout.EndScrollView();
            if (feedback.Length > 0)
                EditorGUILayout.HelpBox(feedback, MessageType.None);
        }

        private void Restore()
        {
            if (originalFrameRate.HasValue)
                Application.targetFrameRate = originalFrameRate.Value;
            if (originalTimeScale.HasValue)
                Time.timeScale = originalTimeScale.Value;
            originalFrameRate = null;
            originalTimeScale = null;
        }
    }
}
