# envoyeur_test.py : simule le PC (sans MSFS). À lancer dans un 2e terminal.
# Envoie des valeurs qui bougent, au même format que le serveur C#.

import json
import math
import socket
import time

IP = "127.0.0.1"      # mettre l'IP de l'Orange Pi pour envoyer vers le Pi
PORT = 5005

prise = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
debut = time.time()
numero = 0

print("Envoi vers", IP, PORT, "(Ctrl+C pour arrêter)")

while True:
    t = time.time() - debut
    numero += 1

    valeurs = {
        "pitch": 8 * math.sin(t * 0.5),
        "roll": 25 * math.sin(t * 0.3),
        "heading": (90 + t * 4) % 360,
        "ias": 250 + 30 * math.sin(t * 0.2),
        "altitude": 12000 + 800 * math.sin(t * 0.1),
        "vertical_speed": 1500 * math.cos(t * 0.1),
    }

    paquet = {"seq": numero, "full": False, "v": valeurs}
    prise.sendto(json.dumps(paquet).encode("utf-8"), (IP, PORT))
    time.sleep(1 / 30)
