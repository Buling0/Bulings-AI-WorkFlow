using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Bulings.Indie.Foundation.Editor
{
    public static class StarterScene
    {
        private const string ScenePath = "Assets/_Game/Scenes/Bootstrap.unity";

        [MenuItem("Tools/Bulings/创建起步场景")]
        public static void Create()
        {
            if (EditorApplication.isPlaying)
                throw new System.InvalidOperationException("请退出 Play 模式后创建起步场景。");
            var asset = AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath);
            if (asset != null)
            {
                Selection.activeObject = asset;
                EditorGUIUtility.PingObject(asset);
                return;
            }
            if (File.Exists(ScenePath))
                throw new IOException("起步场景路径已经被占用：" + ScenePath);

            bool untitled = false;
            for (int index = 0; index < SceneManager.sceneCount; index++)
                untitled |= string.IsNullOrEmpty(SceneManager.GetSceneAt(index).path);
            if (untitled && !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())
                return;

            Directory.CreateDirectory(Path.GetDirectoryName(ScenePath));
            var previous = SceneManager.GetActiveScene();
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,
                untitled ? NewSceneMode.Single : NewSceneMode.Additive);
            try
            {
                SceneManager.SetActiveScene(scene);
                var bootstrap = new GameObject("Game Bootstrap", typeof(GameBootstrap));
                if (!EditorSceneManager.SaveScene(scene, ScenePath))
                    throw new IOException("无法保存起步场景：" + ScenePath);
                Selection.activeObject = bootstrap;
            }
            finally
            {
                if (previous.isLoaded)
                    SceneManager.SetActiveScene(previous);
            }
            Debug.Log("起步场景已创建：" + ScenePath + "。打开它并进入 Play 即可运行示例。");
        }
    }
}
