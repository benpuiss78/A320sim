using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using Newtonsoft.Json;

namespace CockpitServer.Config
{
    public static class ConfigLoader
    {
        /// <summary>
        /// Cherche Config\fileName à côté de l'exécutable, puis dans les dossiers parents
        /// (jusqu'à 6 niveaux). Pendant le développement, cela permet de retrouver
        /// directement le fichier du projet (…\CockpitServer\Config\) depuis bin\x64\Debug.
        /// </summary>
        public static string FindFile(string fileName)
        {
            string dir = AppDomain.CurrentDomain.BaseDirectory;

            for (int i = 0; i < 6 && dir != null; i++)
            {
                string candidate = Path.Combine(dir, "Config", fileName);

                if (File.Exists(candidate))
                    return candidate;

                DirectoryInfo parent = Directory.GetParent(dir.TrimEnd(Path.DirectorySeparatorChar));
                dir = parent == null ? null : parent.FullName;
            }

            throw new FileNotFoundException("Fichier introuvable : Config\\" + fileName);
        }

        public static List<T> LoadFile<T>(string path)
        {
            string json = File.ReadAllText(path, Encoding.UTF8);
            List<T> list = JsonConvert.DeserializeObject<List<T>>(json);

            return list ?? new List<T>();
        }
    }
}
