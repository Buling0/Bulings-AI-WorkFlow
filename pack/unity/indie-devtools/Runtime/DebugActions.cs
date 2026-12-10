#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using UnityEngine;

[assembly: System.Runtime.CompilerServices.InternalsVisibleTo("Bulings.Indie.DevTools.Editor")]

namespace Bulings.Indie.DevTools
{
    public static class DebugActions
    {
        private static readonly List<Entry> Entries = new List<Entry>();

        public static IDisposable Register(string group, string label, Action action)
        {
            if (string.IsNullOrWhiteSpace(group))
                throw new ArgumentException("A debug action needs a group.", nameof(group));
            if (string.IsNullOrWhiteSpace(label))
                throw new ArgumentException("A debug action needs a label.", nameof(label));
            if (action == null)
                throw new ArgumentNullException(nameof(action));

            var entry = new Entry(group, label, action);
            Entries.Add(entry);
            return entry;
        }

        internal static Entry[] Snapshot() => Entries.ToArray();

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void Reset() => Entries.Clear();

        internal sealed class Entry : IDisposable
        {
            internal readonly string Group;
            internal readonly string Label;
            internal readonly Action Run;

            internal Entry(string group, string label, Action run)
            {
                Group = group;
                Label = label;
                Run = run;
            }

            public void Dispose() => Entries.Remove(this);
        }
    }
}
#endif
