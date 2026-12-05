# main.py : lance l'application, ouvre la fenêtre et dessine les éléments 30 fois par seconde.
#
# Pour ajouter un élément du PFD (vitesse, altitude, cap...) :
#   1. créer un fichier (ex. vitesse.py) avec une fonction  dessiner(p, vol)
#   2. ajouter  import vitesse  en haut
#   3. ajouter  vitesse  dans la liste ELEMENTS ci-dessous

import sys

from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import QApplication, QWidget

import donnees
import horizon
import vertical_speed

PORT = 5005
LARGEUR = 800       # résolution de l'écran du simulateur
HAUTEUR = 800

# Éléments dessinés, dans l'ordre (le dernier est dessiné par-dessus les autres)
ELEMENTS = [
    horizon,
    vertical_speed
]


class Fenetre(QWidget):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("PFD A320")
        self.resize(LARGEUR, HAUTEUR)

        # Toutes les 33 ms (~30 fois par seconde), on demande de redessiner la fenêtre
        self.minuteur = QTimer(self)
        self.minuteur.timeout.connect(self.update)
        self.minuteur.start(33)

    def paintEvent(self, evenement):
        """Appelée par Qt à chaque redessin."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # On dessine toujours dans un repère 800x800, adapté à la taille réelle de la fenêtre
        p.scale(self.width() / LARGEUR, self.height() / HAUTEUR)

        # Fond noir
        p.fillRect(QRectF(0, 0, LARGEUR, HAUTEUR), QColor("#000000"))

        # Chaque élément se dessine lui-même
        for element in ELEMENTS:
            element.dessiner(p, donnees.vol)

        p.end()

    def keyPressEvent(self, evenement):
        if evenement.key() == Qt.Key.Key_F11:       # F11 : plein écran / fenêtre
            if self.isFullScreen():
                self.showNormal()
            else:
                self.showFullScreen()


app = QApplication(sys.argv)
donnees.demarrer(PORT)

fenetre = Fenetre()
fenetre.show()

sys.exit(app.exec())
