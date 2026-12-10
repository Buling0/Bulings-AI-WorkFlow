using System;
using System.Collections.Generic;
using UnityEngine;

namespace Bulings.Indie.Foundation
{
    public sealed class GameContext
    {
        public GameFlow Flow { get; } = new GameFlow();
        public GameEvents Events { get; } = new GameEvents();
        public JsonSave Save { get; } = new JsonSave(Application.persistentDataPath);
    }

    public interface IGameEntry
    {
        void Start(GameContext game);
        void Draw();
        void Stop();
    }

    public interface IGameState
    {
        void Enter();
        void Tick(float deltaTime);
        void Exit();
    }

    public sealed class GameFlow
    {
        public IGameState Current { get; private set; }

        public void Change(IGameState next)
        {
            if (ReferenceEquals(Current, next))
                return;
            Current?.Exit();
            Current = next;
            Current?.Enter();
        }

        internal void Tick(float deltaTime) => Current?.Tick(deltaTime);
    }

    public sealed class GameEvents
    {
        private readonly Dictionary<Type, Delegate> subscribers = new Dictionary<Type, Delegate>();

        public void Add<T>(Action<T> listener)
        {
            if (listener == null)
                throw new ArgumentNullException(nameof(listener));
            subscribers.TryGetValue(typeof(T), out var existing);
            subscribers[typeof(T)] = Delegate.Combine(existing, listener);
        }

        public void Remove<T>(Action<T> listener)
        {
            if (!subscribers.TryGetValue(typeof(T), out var existing))
                return;
            var remaining = Delegate.Remove(existing, listener);
            if (remaining == null)
                subscribers.Remove(typeof(T));
            else
                subscribers[typeof(T)] = remaining;
        }

        public void Publish<T>(T message)
        {
            if (subscribers.TryGetValue(typeof(T), out var listener))
                ((Action<T>)listener)(message);
        }
    }
}
