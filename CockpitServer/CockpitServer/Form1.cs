using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.Text;
using System.Windows.Forms;
using CockpitServer.Config;
using CockpitServer.Output;
using CockpitServer.SimLink;

namespace CockpitServer
{
    /// <summary>
    /// ATELIER 2 : lecture MSFS (tableau) + envoi UDP vers les appareils de devices.json.
    /// Les contrôles sont créés dans le code, Form1.Designer.cs reste intact.
    /// </summary>
    public partial class Form1 : Form
    {
        private StateStore _store = new StateStore();
        private SimConnectClient _client;
        private DeviceManager _devices;

        private List<VariableDef> _variables = new List<VariableDef>();
        private readonly List<string> _keys = new List<string>();
        private readonly Dictionary<string, int> _rowByKey = new Dictionary<string, int>();
        private readonly Dictionary<string, long> _lastChanges = new Dictionary<string, long>();
        private readonly Dictionary<string, long> _lastPacketCounts = new Dictionary<string, long>();

        private readonly Timer _refreshTimer = new Timer { Interval = 100 };
        private readonly Timer _statsTimer = new Timer { Interval = 1000 };
        private readonly Timer _reconnectTimer = new Timer { Interval = 3000 };

        private Label _lblStatus;
        private Button _btnReload;
        private DataGridView _grid;
        private TextBox _txtLog;

        // ==========================================
        // CONSTRUCTEUR
        // ==========================================

        public Form1()
        {
            InitializeComponent();

            Text = "Cockpit Server - Atelier 2 (MSFS -> UDP)";
            ClientSize = new Size(980, 600);

            BuildUi();

            _refreshTimer.Tick += RefreshTimer_Tick;
            _statsTimer.Tick += StatsTimer_Tick;
            _reconnectTimer.Tick += ReconnectTimer_Tick;

            Shown += delegate
            {
                Reload();
                _refreshTimer.Start();
                _statsTimer.Start();
            };
        }

        private void BuildUi()
        {
            // L'ordre d'ajout compte pour le Dock : Fill d'abord, puis Bottom, puis Top.
            _grid = new DataGridView
            {
                Dock = DockStyle.Fill,
                ReadOnly = true,
                AllowUserToAddRows = false,
                AllowUserToDeleteRows = false,
                RowHeadersVisible = false,
                SelectionMode = DataGridViewSelectionMode.FullRowSelect,
                AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.Fill,
                BackgroundColor = Color.White,
                Font = new Font("Consolas", 9.5f)
            };

            _grid.Columns.Add("key", "Clé");
            _grid.Columns.Add("name", "Variable MSFS");
            _grid.Columns.Add("unit", "Unité");
            _grid.Columns.Add("val", "Valeur");
            _grid.Columns.Add("chg", "Changements");

            _grid.Columns["key"].FillWeight = 18;
            _grid.Columns["name"].FillWeight = 40;
            _grid.Columns["unit"].FillWeight = 14;
            _grid.Columns["val"].FillWeight = 16;
            _grid.Columns["chg"].FillWeight = 12;
            _grid.Columns["val"].DefaultCellStyle.Alignment = DataGridViewContentAlignment.MiddleRight;
            _grid.Columns["chg"].DefaultCellStyle.Alignment = DataGridViewContentAlignment.MiddleRight;

            _txtLog = new TextBox
            {
                Dock = DockStyle.Bottom,
                Height = 120,
                Multiline = true,
                ReadOnly = true,
                ScrollBars = ScrollBars.Vertical,
                Font = new Font("Consolas", 9f),
                BackColor = Color.White
            };

            var top = new Panel { Dock = DockStyle.Top, Height = 30 };

            _btnReload = new Button { Dock = DockStyle.Right, Width = 190, Text = "Recharger les fichiers .json" };
            _btnReload.Click += delegate { Reload(); };

            _lblStatus = new Label
            {
                Dock = DockStyle.Fill,
                TextAlign = ContentAlignment.MiddleLeft,
                Text = "Démarrage..."
            };

            top.Controls.Add(_lblStatus);
            top.Controls.Add(_btnReload);

            Controls.Add(_grid);
            Controls.Add(_txtLog);
            Controls.Add(top);
        }

        // ==========================================
        // JOURNAL (utilisable depuis n'importe quel thread)
        // ==========================================

        private void Log(string message)
        {
            if (IsDisposed)
                return;

            if (InvokeRequired)
            {
                try { BeginInvoke(new Action<string>(Log), message); }
                catch (ObjectDisposedException) { }
                catch (InvalidOperationException) { }
                return;
            }

            _txtLog.AppendText(DateTime.Now.ToString("HH:mm:ss") + "  " + message + Environment.NewLine);

            if (_txtLog.TextLength > 40000)
                _txtLog.Text = _txtLog.Text.Substring(_txtLog.TextLength - 20000);
        }

        // ==========================================
        // (RE)CHARGEMENT DES FICHIERS DE CONFIGURATION
        // ==========================================

        private void StopAll()
        {
            _reconnectTimer.Stop();

            if (_devices != null)
            {
                _devices.Dispose();
                _devices = null;
            }

            if (_client != null)
            {
                _client.Dispose();
                _client = null;
            }
        }

        private void Reload()
        {
            StopAll();

            _store = new StateStore();
            _variables.Clear();
            _keys.Clear();
            _rowByKey.Clear();
            _lastChanges.Clear();
            _lastPacketCounts.Clear();
            _grid.Rows.Clear();

            // ---- variables.json ----
            var catalog = new Dictionary<string, VariableDef>();

            try
            {
                string path = ConfigLoader.FindFile("variables.json");

                foreach (VariableDef v in ConfigLoader.LoadFile<VariableDef>(path))
                {
                    if (string.IsNullOrWhiteSpace(v.Key) || string.IsNullOrWhiteSpace(v.Name))
                    {
                        Log("Entrée ignorée (key ou name vide).");
                        continue;
                    }

                    if (catalog.ContainsKey(v.Key))
                    {
                        Log("Clé en double ignorée : " + v.Key);
                        continue;
                    }

                    catalog[v.Key] = v;
                    _variables.Add(v);
                    _keys.Add(v.Key);
                    _rowByKey[v.Key] = _grid.Rows.Add(v.Key, v.Name, v.IsString ? "string" : v.Unit, "—", 0L);
                }

                Log(_variables.Count + " variable(s) chargée(s) depuis " + path);
            }
            catch (Exception ex)
            {
                Log("ERREUR variables.json : " + ex.Message);
                _lblStatus.Text = "Erreur de configuration (voir le journal)";
                return;
            }

            // ---- devices.json (si absent ou invalide : on continue en lecture seule) ----
            try
            {
                string path = ConfigLoader.FindFile("devices.json");
                List<DeviceDef> devs = ConfigLoader.LoadFile<DeviceDef>(path);

                _devices = new DeviceManager(devs, catalog, _store, Log);
                _devices.Start();

                Log(devs.Count + " appareil(s) dans " + path);
            }
            catch (Exception ex)
            {
                Log("devices.json non utilisé : " + ex.Message + " (lecture seule, sans envoi UDP)");
            }

            // ---- SimConnect : on souscrit à tout le catalogue pour pouvoir tout observer ----
            _client = new SimConnectClient(Handle, _variables, _store, Log);
            _reconnectTimer.Start();

            Log("En attente de MSFS...");
            _client.TryConnect();
        }

        // ==========================================
        // RECONNEXION
        // ==========================================

        private void ReconnectTimer_Tick(object sender, EventArgs e)
        {
            if (_client == null)
                return;

            if (_client.NeedsReset)
            {
                _client.Close();
                Log("Connexion fermée, nouvelle tentative...");
                return;
            }

            if (!_client.HasConnection)
                _client.TryConnect();
        }

        // ==========================================
        // TABLEAU (10 fois/s) ET STATUT (1 fois/s)
        // ==========================================

        private void RefreshTimer_Tick(object sender, EventArgs e)
        {
            if (_client == null)
                return;

            long current;

            foreach (StateEntry en in _store.Collect(_keys, 0, out current))
            {
                int idx;

                if (!_rowByKey.TryGetValue(en.Key, out idx))
                    continue;

                DataGridViewRow row = _grid.Rows[idx];

                row.Cells["val"].Value = FormatValue(en);
                row.Cells["chg"].Value = en.Changes;

                long last;
                _lastChanges.TryGetValue(en.Key, out last);

                // Jaune pâle = la valeur vient de changer
                row.Cells["val"].Style.BackColor =
                    en.Changes != last ? Color.FromArgb(255, 245, 190) : Color.White;

                _lastChanges[en.Key] = en.Changes;
            }
        }

        private void StatsTimer_Tick(object sender, EventArgs e)
        {
            if (_client == null)
                return;

            var sb = new StringBuilder();
            sb.Append(_client.IsConnected ? "MSFS : connecté" : "MSFS : en attente...");
            sb.Append("   |   " + _variables.Count + " variable(s)");

            if (_devices != null)
            {
                foreach (DeviceSink sink in _devices.Sinks)
                {
                    long total = sink.PacketsSent;
                    long previous;
                    _lastPacketCounts.TryGetValue(sink.Id, out previous);
                    _lastPacketCounts[sink.Id] = total;

                    sb.Append("   |   " + sink.Id + " -> " + sink.Target + " : " + (total - previous) + " pkt/s");
                }
            }

            _lblStatus.Text = sb.ToString();
        }

        private static string FormatValue(StateEntry en)
        {
            string text = en.Value as string;

            if (text != null)
                return text;

            return ((double)en.Value).ToString("0.####", CultureInfo.InvariantCulture);
        }

        // ==========================================
        // MESSAGES WINDOWS (SimConnect)
        // ==========================================

        protected override void DefWndProc(ref Message m)
        {
            if (m.Msg == SimConnectClient.WM_USER_SIMCONNECT && _client != null)
            {
                _client.ReceiveMessage();
            }
            else
            {
                base.DefWndProc(ref m);
            }
        }

        // ==========================================
        // FERMETURE
        // ==========================================

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            _refreshTimer.Stop();
            _statsTimer.Stop();

            StopAll();

            base.OnFormClosing(e);
        }
    }
}
