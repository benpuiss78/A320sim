using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Net;
using System.Runtime.InteropServices;
using System.Text.RegularExpressions;
using System.Threading;
using CockpitServer.Config;
using CockpitServer.Output.Codecs;
using CockpitServer.SimLink;

namespace CockpitServer.Output
{
    /// <summary>
    /// Construit les DeviceSink depuis devices.json et les fait tourner dans un thread dédié.
    /// Calcule aussi la liste des variables à lire dans MSFS (union des clés demandées).
    /// </summary>
    public class DeviceManager : IDisposable
    {
        [DllImport("winmm.dll")] private static extern uint timeBeginPeriod(uint ms);
        [DllImport("winmm.dll")] private static extern uint timeEndPeriod(uint ms);

        private static readonly Regex ValidKey = new Regex("^[A-Za-z0-9_]+$");

        private readonly StateStore _store;
        private readonly Action<string> _log;
        private readonly List<DeviceSink> _sinks = new List<DeviceSink>();
        private readonly List<VariableDef> _required = new List<VariableDef>();

        private Thread _thread;
        private volatile bool _running;

        public IList<DeviceSink> Sinks { get { return _sinks; } }

        /// <summary>Variables à souscrire dans SimConnect (sans doublon).</summary>
        public List<VariableDef> RequiredVariables { get { return _required; } }

        /// <summary>Toutes les clés demandées par au moins un appareil.</summary>
        public List<string> RequiredKeys
        {
            get { return _required.ConvertAll(v => v.Key); }
        }

        public DeviceManager(List<DeviceDef> devices, Dictionary<string, VariableDef> catalog,
                             StateStore store, Action<string> log)
        {
            _store = store;
            _log = log;

            var seen = new HashSet<string>();

            foreach (DeviceDef dev in devices)
            {
                if (!dev.Enabled)
                {
                    _log("[" + dev.Id + "] désactivé (Enabled = false)");
                    continue;
                }

                IPAddress address;

                if (!IPAddress.TryParse(dev.Ip, out address))
                {
                    _log("[" + dev.Id + "] Adresse IP invalide : " + dev.Ip + " (appareil ignoré)");
                    continue;
                }

                IPacketCodec codec;

                try
                {
                    codec = CodecFactory.Create(dev.Codec);
                }
                catch (Exception ex)
                {
                    _log("[" + dev.Id + "] " + ex.Message + " (appareil ignoré)");
                    continue;
                }

                var validKeys = new List<string>();

                foreach (string key in dev.Keys)
                {
                    if (!ValidKey.IsMatch(key))
                    {
                        _log("[" + dev.Id + "] Clé invalide (lettres, chiffres, _ uniquement) : " + key);
                        continue;
                    }

                    VariableDef def;

                    if (!catalog.TryGetValue(key, out def))
                    {
                        _log("[" + dev.Id + "] Clé absente de variables.json : " + key);
                        continue;
                    }

                    validKeys.Add(key);

                    if (seen.Add(key))
                        _required.Add(def);
                }

                _sinks.Add(new DeviceSink(dev, validKeys, address, codec, _log));
                _log("[" + dev.Id + "] -> " + _sinks[_sinks.Count - 1].Target +
                     ", " + validKeys.Count + " variable(s), " + dev.RateHz + " Hz max.");
            }
        }

        public void Start()
        {
            if (_running)
                return;

            _running = true;

            // Résolution du timer Windows à 1 ms (sinon Sleep(1) dure ~15 ms)
            timeBeginPeriod(1);

            _thread = new Thread(Loop) { IsBackground = true, Name = "DeviceManager" };
            _thread.Start();
        }

        private void Loop()
        {
            Stopwatch clock = Stopwatch.StartNew();

            while (_running)
            {
                long now = clock.ElapsedMilliseconds;

                foreach (DeviceSink sink in _sinks)
                    sink.Tick(_store, now);

                Thread.Sleep(1);
            }
        }

        public void Stop()
        {
            if (!_running)
                return;

            _running = false;

            if (_thread != null)
                _thread.Join(500);

            timeEndPeriod(1);
        }

        public void Dispose()
        {
            Stop();

            foreach (DeviceSink sink in _sinks)
                sink.Dispose();
        }
    }
}
