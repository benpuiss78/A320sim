from PySide6.QtCore import Qt, QRectF, QLineF, QPointF
from PySide6.QtGui import QColor, QPen, QPolygonF, QPainterPath
from outils import ecrire, NOIR, BLANC, JAUNE, GRIS, ORANGE, VERT
import math

CENTRE_X = 748
CENTRE_Y = 407

CENTRE_FIXE_X = 782
CENTRE_FIXE_Y = 407


def dessiner(p, vol):
    """Fonction appelée par main.py à chaque image."""
    vertical_speed = vol.get("vertical_speed")
    _desinner_elements_fixes(p)
    _desinner_barre_vitesse(p, vertical_speed)




def _desinner_elements_fixes(p):
    p.save()
    p.setPen(QPen(QColor(GRIS), 2))
    p.setBrush(QColor(GRIS))
    back_polygon = [(727, 159), (752, 159), (772, 232), (772, 580), (752, 654), (727, 654)]
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in back_polygon]))
    p.setPen(QPen(QColor(JAUNE), 2))
    p.setBrush(QColor(JAUNE))
    p.drawRect(QRectF(724, 403, 30, 8))

    p.setPen(QPen(QColor(BLANC), 2))
    p.setBrush(QColor(BLANC))
    p.drawLine(QLineF(744, 473, 752, 473))
    p.drawLine(QLineF(744, 340, 752, 340))
    p.drawLine(QLineF(744, 249, 752, 249))
    p.drawLine(QLineF(744, 200, 752, 200))
    p.drawLine(QLineF(744, 564, 752, 564))
    p.drawLine(QLineF(744, 613, 752, 613))

    p.drawRect(QRectF(744, 222, 8, 6))
    p.drawRect(QRectF(744, 271, 8, 6))
    p.drawRect(QRectF(744, 537, 8, 6))
    p.drawRect(QRectF(744, 586, 8, 6))
    p.drawRect(QRectF(744, 636, 8, 5))
    p.drawRect(QRectF(744, 173, 8, 5))

    ecrire(p, 735, 175, "6", 20, BLANC, gras=False, alignement="centre")
    ecrire(p, 735, 638, "6", 20, BLANC, gras=False, alignement="centre")
    ecrire(p, 735, 588, "2", 20, BLANC, gras=False, alignement="centre")
    ecrire(p, 735, 224, "2", 20, BLANC, gras=False, alignement="centre")
    ecrire(p, 735, 273, "1", 20, BLANC, gras=False, alignement="centre")
    ecrire(p, 735, 539, "1", 20, BLANC, gras=False, alignement="centre")
    p.restore()

from PySide6.QtCore import QLineF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPen


def _desinner_barre_vitesse(p, vertical_speed):
    if vertical_speed is None:
        return

    p.save()
    try:
        delta_y = _calculer_delta_y_vs(vertical_speed)
        delta_y_2 = _calculer_delta_y2_vs(vertical_speed)

        # Couleur partagée par la ligne et le texte du rectangle
        est_alerte_vs = vertical_speed > 5700 or vertical_speed < -5700
        couleur_vs = ORANGE if est_alerte_vs else VERT

        # 1. Rectangle noir conditionnel + texte vertical_speed / 100
        rect_vs = None
        if vertical_speed > 400:
            rect_vs = QRectF(752.0, CENTRE_Y - delta_y_2 - 22.0, 31.0, 22.0)
        elif vertical_speed < -400:
            rect_vs = QRectF(752.0, CENTRE_Y - delta_y_2, 31.0, 22.0)

        if rect_vs is not None:
            pen_rect = QPen(QColor(NOIR), 2)
            pen_rect.setCapStyle(Qt.PenCapStyle.SquareCap)
            p.setPen(pen_rect)
            p.setBrush(QColor(NOIR))
            p.drawRect(rect_vs)

            # Texte centré dans le rectangle (ex. : 12 pour 1200 ft/min)
            valeur_vs = int(round(vertical_speed / 100.0))
            font = QFont()
            font.setPointSize(16)
            p.setFont(font)
            p.setPen(QPen(QColor(couleur_vs)))
            p.drawText(rect_vs, Qt.AlignmentFlag.AlignCenter, str(abs(valeur_vs)))


        # 2. Ligne de vitesse verticale avec bords arrondis
        pen_ligne = QPen(QColor(couleur_vs), 6)
        pen_ligne.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen_ligne)
        p.setBrush(QColor(couleur_vs))
        p.drawLine(
            QLineF(
                CENTRE_X,
                CENTRE_Y - delta_y_2,
                CENTRE_FIXE_X,
                CENTRE_FIXE_Y - delta_y,
            )
        )
    finally:
        p.restore()
def _calculer_delta_y2_vs(vertical_speed: float):
    if vertical_speed is None or vertical_speed == 0:
        return 0
    signe = -1 if vertical_speed < 0 else 1
    vs = abs(vertical_speed)
    if vs <= 1000:
        dy = 130 * vs / 1000
    elif vs <= 2000:
        dy = 130 + (49 * (vs - 1000) / 1000)
    elif vs <= 6000:
        dy = 179 + (12.25 * (vs - 2000) / 1000)
    else:
        dy = 228
    return signe * dy

ECHELLE_VS_100 = 100.0 / 228.0

def _calculer_delta_y_vs(vertical_speed: float):
    """Calcule le décalage vertical par paliers (sans puissance), plafonné à ±100 px."""
    if vertical_speed is None or vertical_speed == 0:
        return 0.0

    signe = -1.0 if vertical_speed < 0 else 1.0
    vs = abs(vertical_speed)

    if vs <= 1000.0:
        dy = (130.0 * vs / 1000.0) * ECHELLE_VS_100
    elif vs <= 2000.0:
        dy = (130.0 + (49.0 * (vs - 1000.0) / 1000.0)) * ECHELLE_VS_100
    elif vs <= 6000.0:
        dy = (179.0 + (12.25 * (vs - 2000.0) / 1000.0)) * ECHELLE_VS_100
    else:
        dy = 100.0

    return signe * dy