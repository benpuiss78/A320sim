using System;
using System.Collections.Generic;
using System.Net;
using System.Net.Sockets;
using System.Threading;
using CockpitServer.Config;
using CockpitServer.Output.Codecs;
using CockpitServer.SimLink;

namespace CockpitServer.Output
{
    /// <summary>Envoie à UN appareil le sous-ensemble de variables qu'il a demandé.</summary>
    public class DeviceSink : IDisposable
    {
        private readonly DeviceDef _def;
        private readonly List<string> _keys;
        private readonly IPacketCodec _codec;
        private readonly UdpClient _udp;
        private readonly IPEndPoint _endpoint;
        private readonly Action<string> _log;

        private readonly long _intervalMs;
        private readonly long _fullIntervalMs;

        private long _seq;
        private long _lastVersion;
        private long _nextSendMs;
        private long _lastFullMs = long.MinValue / 2;
        private long _lastErrorLogMs = long.MinValue / 2;
        private long _packetsSent;

        public string Id { get { return _def.Id; } }
        public string Target { get { return _endpoint.ToString(); } }
        public long PacketsSent { get { return Interlocked.Read(ref _packetsSent); } }

        public DeviceSink(DeviceDef def, List<string> keys, IPAddress address, IPacketCodec codec, Action<string> log)
        {
            _def = def;
            _keys = keys;
            _codec = codec;
            _log = log;

            _endpoint = new IPEndPoint(address, def.Port);
            _udp = new UdpClient();

            _intervalMs = Math.Max(1, 1000 / Math.Max(1, def.RateHz));
            _fullIntervalMs = Math.Max(50, def.FullStateIntervalMs);
        }

        /// <summary>Appelé en boucle par DeviceManager. Envoie si l'échéance est atteinte.</summary>
        public void Tick(StateStore store, long nowMs)
        {
            if (nowMs < _nextSendMs)
                return;

            _nextSendMs = nowMs + _intervalMs;

            bool full = (nowMs - _lastFullMs) >= _fullIntervalMs;

            long current;
            List<StateEntry> entries = store.Collect(_keys, full ? 0 : _lastVersion, out current);

            _lastVersion = current;

            if (full)
                _lastFullMs = nowMs;

            if (entries.Count == 0)
                return;

            foreach (byte[] packet in _codec.Encode(entries, full, ref _seq))
            {
                try
                {
                    _udp.Send(packet, packet.Length, _endpoint);
                    Interlocked.Increment(ref _packetsSent);
                }
                catch (Exception ex)
                {
                    // Au plus un message toutes les 5 s pour ne pas inonder le journal
                    if (nowMs - _lastErrorLogMs > 5000)
                    {
                        _lastErrorLogMs = nowMs;
                        _log("[" + _def.Id + "] Erreur UDP : " + ex.Message);
                    }
                }
            }
        }

        public void Dispose()
        {
            _udp.Close();
        }
    }
}
