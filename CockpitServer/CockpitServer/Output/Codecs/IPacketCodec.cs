using System.Collections.Generic;
using CockpitServer.SimLink;

namespace CockpitServer.Output.Codecs
{
    /// <summary>
    /// Transforme des entrées d'état en un ou plusieurs paquets réseau.
    /// Un BinaryCodec (pour les ESP32) pourra être ajouté plus tard sans toucher au reste.
    /// </summary>
    public interface IPacketCodec
    {
        /// <param name="entries">Valeurs à envoyer.</param>
        /// <param name="full">Vrai si c'est un état complet (pas seulement des changements).</param>
        /// <param name="seq">Numéro de séquence de l'appareil, incrémenté à chaque paquet produit.</param>
        List<byte[]> Encode(List<StateEntry> entries, bool full, ref long seq);
    }

    public static class CodecFactory
    {
        public static IPacketCodec Create(string name)
        {
            switch ((name ?? "json").ToLowerInvariant())
            {
                case "json":
                    return new JsonCodec();
                default:
                    throw new System.ArgumentException("Codec inconnu : " + name);
            }
        }
    }
}
