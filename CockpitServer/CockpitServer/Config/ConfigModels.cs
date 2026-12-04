using System;
using System.Collections.Generic;

namespace CockpitServer.Config
{
    /// <summary>
    /// Une variable du catalogue (variables.json).
    /// Key = nom utilisé sur le réseau (lettres, chiffres, underscore uniquement).
    /// </summary>
    public class VariableDef
    {
        public string Key { get; set; }

        /// <summary>SimVar ("AIRSPEED INDICATED") ou variable locale ("L:A32NX_SPEEDS_VLS").</summary>
        public string Name { get; set; }

        public string Unit { get; set; } = "number";

        /// <summary>"float64" (défaut) ou "string" (STRING32).</summary>
        public string Type { get; set; } = "float64";

        /// <summary>Nombre de décimales envoyées (0 pour les modes / booléens).</summary>
        public int Decimals { get; set; } = 2;

        /// <summary>Multiplicateur appliqué à la valeur (ex. -1 pour inverser un signe).</summary>
        public double Scale { get; set; } = 1.0;

        public bool IsString
        {
            get { return string.Equals(Type, "string", StringComparison.OrdinalIgnoreCase); }
        }
    }

    /// <summary>Un appareil destinataire (devices.json).</summary>
    public class DeviceDef
    {
        public string Id { get; set; }

        /// <summary>false = appareil ignoré (permet de garder plusieurs cibles dans le fichier).</summary>
        public bool Enabled { get; set; } = true;

        public string Ip { get; set; }
        public int Port { get; set; } = 5005;

        /// <summary>Fréquence maximale d'envoi (paquets par seconde).</summary>
        public int RateHz { get; set; } = 30;

        /// <summary>Encodage : "json" pour l'instant.</summary>
        public string Codec { get; set; } = "json";

        /// <summary>Intervalle de renvoi de l'état complet (compense les pertes UDP).</summary>
        public int FullStateIntervalMs { get; set; } = 500;

        /// <summary>Clés (de variables.json) que cet appareil souhaite recevoir.</summary>
        public List<string> Keys { get; set; } = new List<string>();
    }
}
