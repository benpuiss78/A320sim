using System.Collections.Generic;
using System.Globalization;
using System.Text;
using CockpitServer.SimLink;
using Newtonsoft.Json;

namespace CockpitServer.Output.Codecs
{
    /// <summary>
    /// Format : {"seq":123,"full":false,"v":{"pitch":1.25,"ias":251.40}}
    /// Un état complet volumineux est découpé en plusieurs paquets (&lt; ~1200 octets)
    /// pour éviter la fragmentation UDP.
    /// </summary>
    public class JsonCodec : IPacketCodec
    {
        private const int MaxPacketChars = 1200;
        private const int EnvelopeChars = 48;   // {"seq":...,"full":...,"v":{}}

        public List<byte[]> Encode(List<StateEntry> entries, bool full, ref long seq)
        {
            var packets = new List<byte[]>();
            var body = new StringBuilder();
            int count = 0;

            foreach (StateEntry e in entries)
            {
                string item = "\"" + e.Key + "\":" + FormatValue(e);

                if (count > 0 && body.Length + item.Length + EnvelopeChars > MaxPacketChars)
                {
                    packets.Add(Close(body, full, ref seq));
                    body.Clear();
                    count = 0;
                }

                if (count > 0)
                    body.Append(',');

                body.Append(item);
                count++;
            }

            if (count > 0)
                packets.Add(Close(body, full, ref seq));

            return packets;
        }

        private static byte[] Close(StringBuilder body, bool full, ref long seq)
        {
            seq++;

            string json = "{\"seq\":" + seq.ToString(CultureInfo.InvariantCulture) +
                          ",\"full\":" + (full ? "true" : "false") +
                          ",\"v\":{" + body + "}}";

            return Encoding.UTF8.GetBytes(json);
        }

        private static string FormatValue(StateEntry e)
        {
            string text = e.Value as string;

            if (text != null)
                return JsonConvert.ToString(text);

            double d = (double)e.Value;
            return d.ToString("F" + e.Def.Decimals.ToString(CultureInfo.InvariantCulture),
                              CultureInfo.InvariantCulture);
        }
    }
}
