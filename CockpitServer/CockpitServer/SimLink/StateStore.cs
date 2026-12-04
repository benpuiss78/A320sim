using System.Collections.Generic;
using CockpitServer.Config;

namespace CockpitServer.SimLink
{
    /// <summary>Une valeur connue, avec sa version et son nombre de changements.</summary>
    public class StateEntry
    {
        public string Key;
        public VariableDef Def;
        public object Value;      // double ou string
        public long Version;      // numéro global du dernier changement
        public long Changes;      // combien de fois cette variable a changé
    }

    /// <summary>
    /// Dernier état connu de chaque variable. Écrit par SimConnectClient,
    /// lu par l'affichage (et plus tard par l'envoi UDP). Accès protégé par un verrou.
    /// </summary>
    public class StateStore
    {
        private readonly object _lock = new object();
        private readonly Dictionary<string, StateEntry> _entries = new Dictionary<string, StateEntry>();
        private long _version;

        public void Set(VariableDef def, object value)
        {
            lock (_lock)
            {
                StateEntry entry;

                if (_entries.TryGetValue(def.Key, out entry))
                {
                    if (Equals(entry.Value, value))
                        return;

                    entry.Value = value;
                    entry.Version = ++_version;
                    entry.Changes++;
                }
                else
                {
                    _entries[def.Key] = new StateEntry
                    {
                        Key = def.Key,
                        Def = def,
                        Value = value,
                        Version = ++_version,
                        Changes = 1
                    };
                }
            }
        }

        /// <summary>
        /// Copie des entrées demandées dont la version est strictement supérieure à sinceVersion.
        /// sinceVersion = 0 : tout l'état connu.
        /// </summary>
        public List<StateEntry> Collect(IList<string> keys, long sinceVersion, out long currentVersion)
        {
            var result = new List<StateEntry>();

            lock (_lock)
            {
                currentVersion = _version;

                for (int i = 0; i < keys.Count; i++)
                {
                    StateEntry e;

                    if (_entries.TryGetValue(keys[i], out e) && e.Version > sinceVersion)
                    {
                        result.Add(new StateEntry
                        {
                            Key = e.Key,
                            Def = e.Def,
                            Value = e.Value,
                            Version = e.Version,
                            Changes = e.Changes
                        });
                    }
                }
            }

            return result;
        }
    }
}
