# donnees.py : reçoit les paquets UDP du PC et range les valeurs dans le dictionnaire `vol`.
#
# Dans les autres fichiers, on lit les données comme ça :
#     import donnees
#     donnees.vol["pitch"]        (ou vol.get("pitch") qui donne None si pas encore reçu)
# Les clés sont celles de variables.json côté C# : pitch, roll, heading, ias, altitude...

import json
import time

from PySide6.QtNetwork import QUdpSocket, QHostAddress

vol = {}                  # toutes les dernières valeurs reçues
_dernier_paquet = 0.0     # heure du dernier paquet reçu
_socket = None


def demarrer(port=5005):
    """À appeler une fois au lancement : ouvre le port UDP."""
    global _socket
    _socket = QUdpSocket()
    _socket.bind(QHostAddress.SpecialAddress.AnyIPv4, port)
    _socket.readyRead.connect(_lire_paquets)
    print("Réception UDP sur le port", port)


def liaison_ok():
    """Vrai si on a reçu un paquet il y a moins de 2 secondes."""
    return (time.time() - _dernier_paquet) < 2.0


def _lire_paquets():
    """Appelée automatiquement par Qt à chaque paquet reçu."""
    global _dernier_paquet

    while _socket.hasPendingDatagrams():
        paquet = _socket.receiveDatagram()

        try:
            # Format du paquet : {"seq": 12, "full": false, "v": {"pitch": 1.5, "ias": 250.0}}
            message = json.loads(bytes(paquet.data()).decode("utf-8"))
            vol.update(message["v"])        # met à jour seulement les valeurs présentes
            _dernier_paquet = time.time()
        except (ValueError, KeyError, TypeError):
            pass                            # paquet illisible : on l'ignore
