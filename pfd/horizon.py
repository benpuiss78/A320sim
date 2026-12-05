# horizon.py : l'horizon artificiel (ciel, sol, échelle de tangage, échelle de roulis, avion).
#
# Données utilisées : vol["pitch"] (degrés, positif = nez en l'air)
#                     vol["roll"]  (degrés, positif = aile droite vers le bas)
#                     vol["heading"] (degrés, cap courant)
# Si le sens est inversé, on corrige dans variables.json (scale: -1), pas ici.

import math

from PySide6.QtCore import Qt, QRectF, QLineF, QPointF
from PySide6.QtGui import QColor, QPen, QPolygonF, QPainterPath

import donnees
from outils import ecrire, NOIR, BLANC, JAUNE, ROUGE, CIEL, SOL, VERT

# ================== RÉGLAGES : on ajuste l'apparence ici ==================
CENTRE_X = 347                          # centre de l'horizon sur l'écran 800x800
CENTRE_Y = 407
PIXELS_PAR_DEGRE = 8.9                  # 1 degré de tangage = 8.9px

# Zone centrale (bords verticaux gauche/droite + haut/bas de la partie droite)
FENETRE = QRectF(CENTRE_X - 180, CENTRE_Y - 100, 360, 200)    # (x, y, largeur, hauteur)
ARC_HAUT = 106                          # hauteur dont l'arc supérieur dépasse vers le haut (px)
ARC_BAS = 106                           # hauteur dont l'arc inférieur dépasse vers le bas (px)

# Échelle de tangage (demi-longueurs des traits en pixels)
DEMI_LONGUEUR_50 = 81                   # très grand trait à 50° (ciel)
DEMI_LONGUEUR_30 = 66                   # très grand trait à ±30° (ciel et sol)
DEMI_LONGUEUR_10 = 46                   # grand trait (tous les 10°)
DEMI_LONGUEUR_5 = 22                    # trait moyen (5°, 15°, etc.)
DEMI_LONGUEUR_2_5 = 12                  # petit trait (2.5°, 7.5°, etc.)

# Compression côté sol (tangage négatif / piqué : 0 -> -10 -> -20 -> -30°)
HAUTEUR_BLOC_10_20_SOL = 56.0           # hauteur totale en px entre 10° et 20° vers le bas
HAUTEUR_BLOC_20_30_SOL = 50.0           # hauteur totale en px entre 20° et 30° vers le bas
LIMITE_SOL_DEG = 30.0                   # au-delà de 30° vers le bas, plus d'affichage d'échelle

# Compression côté ciel (tangage positif / cabré : 20 -> 30 -> 50°)
HAUTEUR_BLOC_20_30_CIEL = 71.0          # hauteur totale en px entre 20° et 30°
HAUTEUR_BLOC_30_50_CIEL = 102.0         # hauteur totale en px entre 30° et 50°
LIMITE_CIEL_DEG = 50.0                  # limite supérieure de l'échelle côté ciel

# Tirets verticaux sur la ligne d'horizon (0°)
PAS_CAP = 10                            # espacement en degrés de cap entre deux tirets
PIXELS_PAR_DEGRE_CAP = 7.4              # pixels horizontaux pour 1° d'écart de cap (ex: 10° -> 74 px)
LONGUEUR_TIRET_0 = 10                   # longueur de chaque petit tiret vertical (px)

LARGEUR_RECT_EXTREMITE = 420.0          # assez large pour couvrir la fenêtre même incliné
HAUTEUR_RECT_EXTREMITE = 70.0           # épaisseur verticale du rectangle supérieur (px)
HAUTEUR_RECT_BAS = 300.0                # épaisseur verticale du rectangle inférieur (px)
OFFSET_Y_RECT_HAUT = -187.0             # position y locale (vers le haut < 0) côté ciel
TOP_Y_RECT_BAS = 152.0                  # position y locale du bord supérieur du rectangle bas (>= 100 ft)
OFFSET_Y_RA_TEXTE = TOP_Y_RECT_BAS + 25.0  # hauteur fixe du texte RA dans le repère incliné par roll
# ==========================================================================


def _construire_forme_fenetre() -> QPainterPath:
    """Crée un rectangle avec deux arcs de cercle (haut et bas) à angles marqués."""
    x_gauche = FENETRE.left()
    x_droite = FENETRE.right()
    y_haut = FENETRE.top()
    y_bas = FENETRE.bottom()

    cx = (x_gauche + x_droite) / 2.0
    dx = (x_droite - x_gauche) / 2.0

    path = QPainterPath()
    path.moveTo(x_gauche, y_haut)

    # --- Arc supérieur ---
    if ARC_HAUT > 0:
        r_haut = (dx * dx + ARC_HAUT * ARC_HAUT) / (2.0 * ARC_HAUT)
        cy_haut = y_haut + r_haut - ARC_HAUT
        rect_haut = QRectF(cx - r_haut, cy_haut - r_haut, 2.0 * r_haut, 2.0 * r_haut)

        dy_rel_haut = r_haut - ARC_HAUT
        angle_gauche_haut = math.degrees(math.atan2(dy_rel_haut, -dx))
        angle_droite_haut = math.degrees(math.atan2(dy_rel_haut, dx))
        sweep_haut = angle_gauche_haut - angle_droite_haut
        path.arcTo(rect_haut, angle_gauche_haut, -sweep_haut)
    else:
        path.lineTo(x_droite, y_haut)

    # --- Bord droit vertical ---
    path.lineTo(x_droite, y_bas)

    # --- Arc inférieur ---
    if ARC_BAS > 0:
        r_bas = (dx * dx + ARC_BAS * ARC_BAS) / (2.0 * ARC_BAS)
        cy_bas = y_bas - (r_bas - ARC_BAS)
        rect_bas = QRectF(cx - r_bas, cy_bas - r_bas, 2.0 * r_bas, 2.0 * r_bas)

        dy_rel_bas = -(r_bas - ARC_BAS)
        angle_droite_bas = math.degrees(math.atan2(dy_rel_bas, dx))
        angle_gauche_bas = math.degrees(math.atan2(dy_rel_bas, -dx))
        sweep_bas = angle_droite_bas - angle_gauche_bas
        path.arcTo(rect_bas, angle_droite_bas, -sweep_bas)
    else:
        path.lineTo(x_gauche, y_bas)

    # --- Bord gauche vertical ---
    path.closeSubpath()
    return path


FORME_FENETRE = _construire_forme_fenetre()


def _y_tangage(degres: float) -> float:
    """Convertit un angle de tangage (degres, >0 cabré/ciel, <0 piqué/sol) en coordonnée y locale."""
    if degres >= 0.0:
        if degres <= 20.0:
            return -degres * PIXELS_PAR_DEGRE

        y = -20.0 * PIXELS_PAR_DEGRE
        if degres <= 30.0:
            return y - ((degres - 20.0) / 10.0) * HAUTEUR_BLOC_20_30_CIEL

        y -= HAUTEUR_BLOC_20_30_CIEL
        if degres <= LIMITE_CIEL_DEG:
            return y - ((degres - 30.0) / 20.0) * HAUTEUR_BLOC_30_50_CIEL

        y -= HAUTEUR_BLOC_30_50_CIEL
        return y

    # Partie sol : degres < 0 -> inclinaison positive vers le bas
    incl = -degres

    if incl <= 10.0:
        return incl * PIXELS_PAR_DEGRE

    y = 10.0 * PIXELS_PAR_DEGRE
    if incl <= 20.0:
        return y + ((incl - 10.0) / 10.0) * HAUTEUR_BLOC_10_20_SOL

    y += HAUTEUR_BLOC_10_20_SOL
    if incl <= 30.0:
        return y + ((incl - 20.0) / 10.0) * HAUTEUR_BLOC_20_30_SOL

    y += HAUTEUR_BLOC_20_30_SOL
    return y


def dessiner(p, vol):
    """Fonction appelée par main.py à chaque image."""
    pitch = vol.get("pitch")
    roll = vol.get("roll")
    heading = vol.get("heading")
    radio_altitude = vol.get("radio_altitude")

    # Pas de données : fenêtre noire et drapeau rouge ATT
    if pitch is None or roll is None or heading is None or not donnees.liaison_ok():
        p.fillPath(FORME_FENETRE, QColor(NOIR))
        ecrire(p, CENTRE_X, CENTRE_Y, "ATT", 36, ROUGE, gras=True, alignement="centre")
        return

    _ciel_et_sol(p, pitch, roll, heading, radio_altitude)
    _dessiner_polygones_fixe(p)
    _symbole_avion(p)


def _ciel_et_sol(p, pitch, roll, heading, radio_altitude):
    p.save()
    try:
        p.setClipPath(FORME_FENETRE)

        # Repère centré et incliné par le roulis uniquement
        p.translate(CENTRE_X, CENTRE_Y)
        p.rotate(roll)

        # 1. Bloc qui défile avec le tangage (pitch)
        p.save()
        try:
            p.translate(0, -_y_tangage(-pitch))

            # Horizon, ciel, sol, cap et graduations de tangage
            p.fillRect(QRectF(-2000, -2000, 4000, 2000), QColor(CIEL))
            p.fillRect(QRectF(-2000, 0, 4000, 2000), QColor(SOL))

            p.setPen(QPen(QColor(BLANC), 3))
            p.drawLine(QLineF(-2000, 0, 2000, 0))

            heading_mod = heading % 360.0
            max_ecart_deg = 2000.0 / PIXELS_PAR_DEGRE_CAP

            for cap_repere in range(0, 360, PAS_CAP):
                ecart = (cap_repere - heading_mod + 180.0) % 360.0 - 180.0
                if abs(ecart) > max_ecart_deg:
                    continue

                x = ecart * PIXELS_PAR_DEGRE_CAP
                p.drawLine(QLineF(x, 0, x, LONGUEUR_TIRET_0))

            for pas_dixieme in range(-300, 505, 25):
                if pas_dixieme == 0:
                    continue

                degres = pas_dixieme / 10.0

                if degres < -LIMITE_SOL_DEG or degres > LIMITE_CIEL_DEG:
                    continue

                est_50 = (abs(pas_dixieme) == 500)
                est_30 = (abs(pas_dixieme) == 300)
                est_multiple_10 = (pas_dixieme % 100 == 0)
                est_multiple_5 = (pas_dixieme % 50 == 0)

                if degres < 0:
                    incl = -degres
                    if 10.0 < incl < 20.0:
                        if abs(incl - 15.0) > 1e-6:
                            continue
                        demi_longueur = DEMI_LONGUEUR_5
                        afficher_chiffre = False
                    elif 20.0 < incl < 30.0:
                        continue
                    else:
                        if est_30:
                            demi_longueur = DEMI_LONGUEUR_30
                            afficher_chiffre = True
                        elif est_multiple_10:
                            demi_longueur = DEMI_LONGUEUR_10
                            afficher_chiffre = True
                        elif est_multiple_5:
                            demi_longueur = DEMI_LONGUEUR_5
                            afficher_chiffre = False
                        else:
                            demi_longueur = DEMI_LONGUEUR_2_5
                            afficher_chiffre = False
                else:
                    if 30.0 < degres <= LIMITE_CIEL_DEG:
                        if abs(degres - 50.0) > 1e-6:
                            continue
                        demi_longueur = DEMI_LONGUEUR_50 if est_50 else DEMI_LONGUEUR_10
                        afficher_chiffre = True
                    elif 20.0 < degres < 30.0:
                        if est_multiple_5:
                            demi_longueur = DEMI_LONGUEUR_5
                        else:
                            demi_longueur = DEMI_LONGUEUR_2_5
                        afficher_chiffre = False
                    else:
                        if est_30:
                            demi_longueur = DEMI_LONGUEUR_30
                            afficher_chiffre = True
                        elif est_multiple_10:
                            demi_longueur = DEMI_LONGUEUR_10
                            afficher_chiffre = True
                        elif est_multiple_5:
                            demi_longueur = DEMI_LONGUEUR_5
                            afficher_chiffre = False
                        else:
                            demi_longueur = DEMI_LONGUEUR_2_5
                            afficher_chiffre = False

                y = _y_tangage(degres)
                p.setPen(QPen(QColor(BLANC), 2))
                p.drawLine(QLineF(-demi_longueur, y, demi_longueur, y))

                if afficher_chiffre:
                    chiffre = int(round(abs(degres)))
                    ecrire(p, -demi_longueur - 23, y, chiffre, 26, BLANC, alignement="droite")
                    ecrire(p, demi_longueur + 23, y, chiffre, 26, BLANC, alignement="gauche")

            y_30 = _y_tangage(30.0)
            y_50 = _y_tangage(50.0)
            y_milieu = (y_30 + y_50) / 2.0

            _dessiner_chevron_rouge(p, y_milieu)

            DECALAGE_AU_DESSUS_50 = 56.0
            _dessiner_chevron_rouge(p, y_50 - DECALAGE_AU_DESSUS_50)

            y_30_sol = _y_tangage(-30.0)
            DECALAGE_SOUS_30_SOL = 49
            _dessiner_chevron_rouge(p, y_30_sol + DECALAGE_SOUS_30_SOL, pointe_vers_le_haut=True)
        finally:
            p.restore()

        # 2. Rectangles fixes en tangage (inclinés par roll, visibles au-dessus du ciel/sol)
        _rectangles_extremites(p, pitch, heading, radio_altitude)
    finally:
        p.restore()


def _symbole_avion(p):
    p.save()
    try:
        p.translate(CENTRE_X, CENTRE_Y)
        p.setPen(QPen(QColor(JAUNE), 3))
        p.setBrush(QColor(NOIR))

        # Aile gauche, aile droite (symétrique), petit carré au centre
        aile_gauche = [(-171, -6), (-171, 6), (-109, 6), (-109, 28), (-97, 28), (-97, -6)]
        aile_droite = [(-x, y) for x, y in aile_gauche]
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in aile_gauche]))
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in aile_droite]))
        p.drawRect(QRectF(-7, -7, 14, 14))
    finally:
        p.restore()


def _dessiner_chevron_rouge(p, y_cible: float, pointe_vers_le_haut: bool = False):
    """Dessine le symbole rouge à 6 points centré verticalement sur y_cible."""

    demi_largeur_ext = 41.0
    demi_largeur_int = 27.0
    hauteur_v = 72.0
    epaisseur = 25

    y_haut_ext = y_cible - hauteur_v / 2.0
    y_bas_ext = y_cible + hauteur_v / 2.0
    y_haut_int = y_haut_ext
    y_bas_int = y_bas_ext - epaisseur

    if pointe_vers_le_haut:
        # Miroir vertical autour de y_cible : dy -> -dy
        y_haut_ext = 2.0 * y_cible - y_haut_ext
        y_bas_ext = 2.0 * y_cible - y_bas_ext
        y_haut_int = 2.0 * y_cible - y_haut_int
        y_bas_int = 2.0 * y_cible - y_bas_int

    points_v = [
        QPointF(-demi_largeur_ext, y_haut_ext),
        QPointF(0.0, y_bas_ext),
        QPointF(demi_largeur_ext, y_haut_ext),
        QPointF(demi_largeur_int, y_haut_int),
        QPointF(0.0, y_bas_int),
        QPointF(-demi_largeur_int, y_haut_int),
    ]

    p.save()
    try:
        p.setPen(QPen(QColor(ROUGE), 3))
        p.drawPolygon(QPolygonF(points_v))
    finally:
        p.restore()


def _dessiner_tirets_cap(p, y_ligne: float, heading: float):
    """Dessine les tirets verticaux de cap le long d'une ligne horizontale y_ligne."""
    heading_mod = heading % 360.0
    max_ecart_deg = 2000.0 / PIXELS_PAR_DEGRE_CAP

    p.save()
    try:
        p.setPen(QPen(QColor(BLANC), 2))
        for cap_repere in range(0, 360, PAS_CAP):
            ecart = (cap_repere - heading_mod + 180.0) % 360.0 - 180.0
            if abs(ecart) > max_ecart_deg:
                continue

            x = ecart * PIXELS_PAR_DEGRE_CAP
            p.drawLine(QLineF(x, y_ligne, x, y_ligne + LONGUEUR_TIRET_0))
    finally:
        p.restore()


def _rectangles_extremites(p, pitch: float, heading: float, radio_altitude: float):
    """Dessine deux rectangles en haut et en bas, inclinés par roll mais sans défilement de pitch."""
    p.save()
    try:
        # 1. Rectangle supérieur fixe (uniquement incliné par roll)
        p.setPen(QPen(QColor(BLANC), 3))
        p.setBrush(QColor(CIEL))

        rect_haut = QRectF(
            -LARGEUR_RECT_EXTREMITE / 2.0,
            OFFSET_Y_RECT_HAUT - HAUTEUR_RECT_EXTREMITE / 2.0,
            LARGEUR_RECT_EXTREMITE,
            HAUTEUR_RECT_EXTREMITE,
        )
        p.drawRect(rect_haut)

        # Triangle et losange sur le rectangle supérieur
        p.setPen(QPen(QColor(JAUNE), 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        points_triangle = [(-15, -179), (15, -179), (0, -201)]
        points_losange = [(-18, -174), (18, -174), (25, -162), (-25, -162)]
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points_triangle]))
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points_losange]))

        # 2. Rectangle inférieur (300 px de haut) : son bord supérieur monte jusqu'à y = 0 à 0 ft,
        # puis descend progressivement jusqu'à sa position fixe à 100 ft.
        y_horizon = -_y_tangage(-pitch)
        y_bas = _y_rect_bas_radio_altitude(radio_altitude, y_horizon)
        rect_bas = QRectF(
            -LARGEUR_RECT_EXTREMITE / 2.0,
            y_bas - HAUTEUR_RECT_BAS / 2.0,
            LARGEUR_RECT_EXTREMITE,
            HAUTEUR_RECT_BAS,
        )

        p.setPen(QPen(QColor(BLANC), 3))
        p.setBrush(QColor(SOL))
        p.drawRect(rect_bas)

        # Report des tirets de cap sur le bord supérieur du rectangle inférieur
        # lorsque la ligne d'horizon (0°) passe derrière ce rectangle en cabré
        y_bord_haut_rect_bas = rect_bas.top()
        if y_horizon >= y_bord_haut_rect_bas:
            _dessiner_tirets_cap(p, y_bord_haut_rect_bas, heading)

        _afficher_radio_altitude(p, rect_bas, radio_altitude)
    finally:
        p.restore()


def _afficher_radio_altitude(p, rect_bas: QRectF, radio_altitude):
    """Affiche l'altitude radio à une hauteur fixe (inclinée par roll), sans suivre la montée du rectangle."""
    if radio_altitude is None or radio_altitude >= 2500.0:
        return

    ra_paliers_10 = int(round(radio_altitude / 10.0) * 10)
    couleur = QColor(255, 165, 0) if radio_altitude < 400.0 else QColor(0, 255, 0)

    x_texte = rect_bas.center().x()
    y_texte = OFFSET_Y_RA_TEXTE

    ecrire(
        p,
        x_texte,
        y_texte,
        str(ra_paliers_10),
        32,
        couleur,
        gras=False,
        alignement="centre",
    )


def _y_rect_bas_radio_altitude(radio_altitude, y_horizon: float = 0.0) -> float:
    """Calcule le centre y du rectangle inférieur à partir de la position y de son bord supérieur."""
    if radio_altitude is None or radio_altitude >= 150.0:
        haut_y = TOP_Y_RECT_BAS
    elif radio_altitude <= 0.0:
        haut_y = 0.0
    else:
        t = radio_altitude / 150.0
        haut_y = t * TOP_Y_RECT_BAS

    # Ne jamais laisser le bord supérieur monter au-dessus de la ligne d'horizon y_horizon
    haut_y = max(haut_y, y_horizon)
    return haut_y + (HAUTEUR_RECT_BAS / 2.0)


def _dessiner_polygones_fixe(p):
    p.save()
    p.setPen(QPen(QColor(JAUNE), 3))
    p.setBrush(QColor(JAUNE))
    p.drawRect(QRectF(532, 404, 41, 8))
    p.setBrush(Qt.BrushStyle.NoBrush)
    points_triangle = [(334, 182), (359, 182), (347, 199)]
    points_rectangle1 = [(232, 215), (240, 210), (249, 225), (241, 230)]
    points_rectangle2 = [(456, 210), (464, 215), (455, 230), (447, 225)]
    points_rectangle3 = [(277, 199), (282, 211), (273, 214), (268, 203)]
    points_rectangle4 = [(419, 199), (414, 211), (423, 214), (428, 203)]
    points_rectangle5 = [(314, 190), (316, 202), (307, 204), (305, 192)]
    points_rectangle6 = [(382, 190), (380, 202), (389, 204), (391, 192)]

    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points_triangle]))
    p.setPen(QPen(QColor(BLANC), 2))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points_rectangle1]))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points_rectangle2]))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points_rectangle3]))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points_rectangle4]))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points_rectangle5]))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points_rectangle6]))
    p.drawLine(QLineF(189, 248, 202, 261))
    p.drawLine(QLineF(493, 261, 507, 247))

    cx, cy = 348.0, 400.16
    rayon = 200.16
    rect_arc = QRectF(cx - rayon, cy - rayon, 2.0 * rayon, 2.0 * rayon)

    path = QPainterPath()
    path.moveTo(241.0, 231.0)
    path.arcTo(rect_arc, 122.31, -64.61)
    p.drawPath(path)

    p.setPen(QPen(QColor(VERT), 2))
    p.drawLine(QLineF(160, 307, 167, 311))
    p.drawLine(QLineF(160, 315, 167, 319))

    p.drawLine(QLineF(528, 311, 535, 307))
    p.drawLine(QLineF(528, 319, 535, 315))


    p.restore()
    