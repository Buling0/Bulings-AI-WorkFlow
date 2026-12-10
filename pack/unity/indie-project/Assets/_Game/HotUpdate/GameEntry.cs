using System;
using Bulings.Indie.Foundation;
using UnityEngine;

namespace Bulings.Game
{
    public sealed class GameEntry : IGameEntry
    {
        private GameContext game;
        private Progress progress;
        private State menu;
        private State playing;
        private string title = "Bulings 独游起步";
#if UNITY_EDITOR
        private IDisposable debugAction;
#endif

        public void Start(GameContext context)
        {
            game = context;
            var table = Resources.Load<TextAsset>("BulingsConfig/game_tbdemo");
            if (table != null)
            {
                var rows = LubanJson.ReadRows<DemoConfig>(table);
                if (rows.Length > 0)
                    title = rows[0].title;
            }

            progress = game.Save.Read<Progress>("start-demo") ?? new Progress();
            game.Events.Add<RoundFinished>(SaveRound);
            menu = new State("开始一局", () => game.Flow.Change(playing));
            playing = new State("结束本局", () =>
            {
                game.Events.Publish(new RoundFinished());
                game.Flow.Change(menu);
            });
            game.Flow.Change(menu);
#if UNITY_EDITOR
            debugAction = Bulings.Indie.DevTools.DebugActions.Register("起步框架", "记录当前完成局数",
                () => Debug.Log($"已完成 {progress.rounds} 局"));
#endif
        }

        public void Draw()
        {
            if (!(game?.Flow.Current is State state))
                return;
            GUILayout.BeginArea(new Rect(24, 24, 320, 160), GUI.skin.box);
            GUILayout.Label(title);
            GUILayout.Label($"已完成 {progress.rounds} 局");
            if (GUILayout.Button(state.ButtonLabel))
                state.Click();
            GUILayout.EndArea();
        }

        public void Stop()
        {
#if UNITY_EDITOR
            debugAction?.Dispose();
#endif
            game?.Events.Remove<RoundFinished>(SaveRound);
        }

        private void SaveRound(RoundFinished message)
        {
            progress.rounds++;
            game.Save.Write("start-demo", progress);
        }

        private readonly struct RoundFinished { }

        [Serializable]
        private sealed class Progress
        {
            public int rounds;
        }

        [Serializable]
        private sealed class DemoConfig
        {
            public int id;
            public string title;
        }

        private sealed class State : IGameState
        {
            internal readonly string ButtonLabel;
            internal readonly Action Click;

            internal State(string buttonLabel, Action click)
            {
                ButtonLabel = buttonLabel;
                Click = click;
            }

            public void Enter() { }
            public void Tick(float deltaTime) { }
            public void Exit() { }
        }
    }
}
