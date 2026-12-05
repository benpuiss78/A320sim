# outils.py : couleurs et fonction pour écrire du texte. Utilisé par tous les éléments du PFD.

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QFont

# ----- Couleurs (à ajuster plus tard) -----
NOIR = "#000000"
BLANC = "#FFFFFF"
VERT = "#00FC00"
CYAN = "#00FFFF"
JAUNE = "#FFD800"
ROUGE = "#f90407"
CIEL = "#0798ff"
SOL = "#9d480c"
GRIS = "#797878"
ORANGE = "#e58002"
def ecrire(p, x, y, texte, taille=20, couleur=BLANC, gras=False, alignement="gauche"):
    """Écrit un texte.
    (x, y) est le point d'ancrage :
      alignement "gauche" -> le texte commence en x
      alignement "centre" -> le texte est centré sur x
      alignement "droite" -> le texte finit en x
    y est le milieu de la ligne de texte.
    """
    police = QFont("DejaVu Sans")
    police.setPixelSize(taille)
    police.setBold(gras)
    p.setFont(police)
    p.setPen(QColor(couleur))

    largeur = 400
    hauteur = taille * 2

    if alignement == "centre":
        zone = QRectF(x - largeur / 2, y - hauteur / 2, largeur, hauteur)
        options = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter
    elif alignement == "droite":
        zone = QRectF(x - largeur, y - hauteur / 2, largeur, hauteur)
        options = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    else:
        zone = QRectF(x, y - hauteur / 2, largeur, hauteur)
        options = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter

    p.drawText(zone, int(options), str(texte))
