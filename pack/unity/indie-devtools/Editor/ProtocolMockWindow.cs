using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace Bulings.Indie.DevTools.Editor
{
    internal sealed class ProtocolMockWindow : EditorWindow
    {
        private MockSettings draft;
        private Vector2 scroll;
        private int tab;
        private string messageId = "";
        private string payload = "{}";
        private string feedback = "";
        private MessageType feedbackType;

        [MenuItem("Tools/Bulings/协议模拟")]
        private static void Open() => GetWindow<ProtocolMockWindow>("Bulings 协议模拟");

        private void OnEnable() => Load();

        private void OnInspectorUpdate() => Repaint();

        private void OnGUI()
        {
            tab = GUILayout.Toolbar(tab, new[] { "下发消息", "回包规则" });
            scroll = EditorGUILayout.BeginScrollView(scroll);
            if (tab == 0)
                DrawInjection();
            else
                DrawRules();
            EditorGUILayout.EndScrollView();
            if (feedback.Length > 0)
                EditorGUILayout.HelpBox(feedback, feedbackType);
        }

        private void DrawInjection()
        {
            messageId = EditorGUILayout.TextField("下行 ID", messageId);
            EditorGUILayout.LabelField("JSON 内容");
            payload = EditorGUILayout.TextArea(payload, GUILayout.MinHeight(80));
            using (new EditorGUI.DisabledScope(!EditorApplication.isPlaying || string.IsNullOrWhiteSpace(messageId)))
            {
                if (GUILayout.Button("下发到本地客户端"))
                {
                    bool delivered = ProtocolMock.Inject(messageId, payload);
                    Report(delivered ? "已送达本地接收处理器。" : "未送达，请检查 Console 和接收方。",
                        delivered ? MessageType.Info : MessageType.Warning);
                }
            }
        }

        private void DrawRules()
        {
            using (new EditorGUILayout.HorizontalScope())
            {
                if (GUILayout.Button("重新读取"))
                    Load();
                if (draft != null && GUILayout.Button("保存并应用"))
                    Save();
            }
            if (draft == null)
                return;

            draft.enabled = EditorGUILayout.ToggleLeft("启用模拟（保存后生效）", draft.enabled);
            EditorGUILayout.HelpBox("同一请求使用第一条启用规则，依次送达回包。空回包列表模拟无回包。",
                MessageType.Info);
            var requestIds = new HashSet<string>(StringComparer.Ordinal);
            for (int index = 0; index < draft.rules.Count; index++)
            {
                var rule = draft.rules[index];
                using (new EditorGUILayout.VerticalScope(EditorStyles.helpBox))
                {
                    using (new EditorGUILayout.HorizontalScope())
                    {
                        rule.enabled = EditorGUILayout.ToggleLeft("启用", rule.enabled, GUILayout.Width(55));
                        rule.request = EditorGUILayout.TextField(rule.request);
                        if (index > 0 && GUILayout.Button("上移", GUILayout.Width(48)))
                        {
                            draft.rules[index] = draft.rules[index - 1];
                            draft.rules[index - 1] = rule;
                            break;
                        }
                        if (GUILayout.Button("删除", GUILayout.Width(48)))
                        {
                            draft.rules.RemoveAt(index);
                            break;
                        }
                    }
                    if (rule.enabled && !string.IsNullOrWhiteSpace(rule.request) && !requestIds.Add(rule.request.Trim()))
                        EditorGUILayout.HelpBox("与上方启用规则重复。", MessageType.Warning);
                    DrawResponses(rule);
                }
            }
            if (GUILayout.Button("添加规则"))
                draft.rules.Add(new MockRule());
        }

        private static void DrawResponses(MockRule rule)
        {
            for (int index = 0; index < rule.responses.Count; index++)
            {
                var response = rule.responses[index];
                response.id = EditorGUILayout.TextField($"回包 {index + 1} ID", response.id);
                response.payload = EditorGUILayout.TextArea(response.payload, GUILayout.MinHeight(42));
                if (GUILayout.Button("删除此回包"))
                {
                    rule.responses.RemoveAt(index);
                    break;
                }
            }
            if (GUILayout.Button("添加回包"))
                rule.responses.Add(new MockMessage());
        }

        private void Load()
        {
            try
            {
                draft = MockSettings.Load();
                Report("已读取本机规则。", MessageType.Info);
            }
            catch (Exception exception) when (exception is IOException || exception is ArgumentException
                                              || exception is UnauthorizedAccessException)
            {
                draft = null;
                Report("规则无法读取：" + exception.Message, MessageType.Error);
            }
        }

        private void Save()
        {
            try
            {
                draft.Save();
                ProtocolMock.Reload();
                Report("规则已保存并应用。", MessageType.Info);
            }
            catch (Exception exception) when (exception is IOException || exception is ArgumentException
                                              || exception is UnauthorizedAccessException)
            {
                Report("规则未保存：" + exception.Message, MessageType.Error);
            }
        }

        private void Report(string message, MessageType type)
        {
            feedback = message;
            feedbackType = type;
        }
    }
}
