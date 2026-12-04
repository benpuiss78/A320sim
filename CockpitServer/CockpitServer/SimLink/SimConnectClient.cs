using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using Microsoft.FlightSimulator.SimConnect;
using CockpitServer.Config;

namespace CockpitServer.SimLink
{
    /// <summary>
    /// Une seule connexion SimConnect. Souscrit à chaque variable du catalogue demandée
    /// par au moins un appareil, et range les valeurs reçues dans le StateStore.
    /// </summary>
    public class SimConnectClient : IDisposable
    {
        public const int WM_USER_SIMCONNECT = 0x0402;

        // Identifiants SimConnect générés dynamiquement (BaseId + index de la variable)
        private enum SimId : int { }
        private const int BaseId = 1000;

        [StructLayout(LayoutKind.Sequential, Pack = 1)]
        private struct DoubleValue
        {
            public double Value;
        }

        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Ansi, Pack = 1)]
        private struct StringValue
        {
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)]
            public string Value;
        }

        private SimConnect _sc;
        private readonly IntPtr _windowHandle;
        private readonly List<VariableDef> _variables;
        private readonly StateStore _store;
        private readonly Action<string> _log;
        private readonly Dictionary<int, VariableDef> _byId = new Dictionary<int, VariableDef>();

        /// <summary>Vrai une fois que MSFS a répondu (OnRecvOpen).</summary>
        public bool IsConnected { get; private set; }

        /// <summary>Vrai si une connexion existe (même pas encore ouverte).</summary>
        public bool HasConnection { get { return _sc != null; } }

        /// <summary>Vrai si MSFS s'est fermé ou si la connexion est cassée : il faut appeler Close().</summary>
        public bool NeedsReset { get; private set; }

        public SimConnectClient(IntPtr windowHandle, List<VariableDef> variables,
                                StateStore store, Action<string> log)
        {
            _windowHandle = windowHandle;
            _variables = variables;
            _store = store;
            _log = log;
        }

        // ------------------------------------------------------------------
        public bool TryConnect()
        {
            if (_sc != null)
                return true;

            try
            {
                _sc = new SimConnect("CockpitServer", _windowHandle, WM_USER_SIMCONNECT, null, 0);

                _sc.OnRecvOpen += OnRecvOpen;
                _sc.OnRecvQuit += OnRecvQuit;
                _sc.OnRecvException += OnRecvException;
                _sc.OnRecvSimobjectData += OnRecvSimobjectData;

                return true;
            }
            catch (Exception)
            {
                // MSFS n'est pas (encore) lancé : on réessaiera
                _sc = null;
                return false;
            }
        }

        // ------------------------------------------------------------------
        /// <summary>À appeler depuis DefWndProc quand le message WM_USER_SIMCONNECT arrive.</summary>
        public void ReceiveMessage()
        {
            if (_sc == null)
                return;

            try
            {
                _sc.ReceiveMessage();
            }
            catch (Exception ex)
            {
                _log("Erreur SimConnect : " + ex.Message);
                NeedsReset = true;
            }
        }

        // ------------------------------------------------------------------
        private void OnRecvOpen(SimConnect sender, SIMCONNECT_RECV_OPEN data)
        {
            _log("Connecté à " + data.szApplicationName + ".");

            _byId.Clear();

            for (int i = 0; i < _variables.Count; i++)
            {
                VariableDef v = _variables[i];
                SimId id = (SimId)(BaseId + i);

                if (v.IsString)
                {
                    _sc.AddToDataDefinition(id, v.Name, null,
                        SIMCONNECT_DATATYPE.STRING32, 0.0f, SimConnect.SIMCONNECT_UNUSED);
                    _sc.RegisterDataDefineStruct<StringValue>(id);
                }
                else
                {
                    _sc.AddToDataDefinition(id, v.Name, v.Unit,
                        SIMCONNECT_DATATYPE.FLOAT64, 0.0f, SimConnect.SIMCONNECT_UNUSED);
                    _sc.RegisterDataDefineStruct<DoubleValue>(id);
                }

                // CHANGED : MSFS n'envoie la valeur que lorsqu'elle change
                _sc.RequestDataOnSimObject(id, id,
                    SimConnect.SIMCONNECT_OBJECT_ID_USER,
                    SIMCONNECT_PERIOD.SIM_FRAME,
                    SIMCONNECT_DATA_REQUEST_FLAG.CHANGED,
                    0, 0, 0);

                _byId[BaseId + i] = v;
            }

            IsConnected = true;
            _log(_variables.Count + " variable(s) souscrite(s).");
        }

        // ------------------------------------------------------------------
        private void OnRecvSimobjectData(SimConnect sender, SIMCONNECT_RECV_SIMOBJECT_DATA data)
        {
            VariableDef v;

            if (!_byId.TryGetValue((int)data.dwRequestID, out v))
                return;

            if (v.IsString)
            {
                StringValue sv = (StringValue)data.dwData[0];
                _store.Set(v, sv.Value ?? "");
            }
            else
            {
                double d = ((DoubleValue)data.dwData[0]).Value;

                if (double.IsNaN(d) || double.IsInfinity(d))
                    d = 0;

                _store.Set(v, d * v.Scale);
            }
        }

        // ------------------------------------------------------------------
        private void OnRecvQuit(SimConnect sender, SIMCONNECT_RECV data)
        {
            _log("MSFS a été fermé.");
            NeedsReset = true;
        }

        private void OnRecvException(SimConnect sender, SIMCONNECT_RECV_EXCEPTION data)
        {
            _log("Erreur SimConnect : " + (SIMCONNECT_EXCEPTION)data.dwException +
                 " (SendID " + data.dwSendID + ", index " + data.dwIndex + ")");
        }

        // ------------------------------------------------------------------
        /// <summary>Ferme la connexion (sans lever d'exception) pour permettre une reconnexion.</summary>
        public void Close()
        {
            IsConnected = false;
            NeedsReset = false;
            _byId.Clear();

            if (_sc != null)
            {
                try { _sc.Dispose(); } catch (Exception) { }
                _sc = null;
            }
        }

        public void Dispose()
        {
            Close();
        }
    }
}
