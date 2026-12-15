"""Rebuild the French report and notebook from the committed experiment artifacts.

Install the 'documents' extra. Run from the project root. Presentation construction
is separate in build_slides.mjs and uses editable native elements.
"""
import csv
import html
import json
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image, Flowable
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
DATA = json.loads((ROOT / "artifacts/baseline.json").read_text(encoding="utf-8"))
SENSITIVITY = json.loads((ROOT / "artifacts/sensitivity.json").read_text(encoding="utf-8"))
FORECAST = json.loads((ROOT / "artifacts/forecast.json").read_text(encoding="utf-8"))
NAVY = colors.HexColor("#122c37")
GREEN = colors.HexColor("#17664f")
MINT = colors.HexColor("#e8f2ed")
GREY = colors.HexColor("#53646c")
ORANGE = colors.HexColor("#b87152")
PALETTE = [ORANGE, colors.HexColor("#497fba"), GREEN, colors.HexColor("#9b86b4")]
NAMES = ["Salma Azaiez", "Yasmine Naffeti", "Youssef Besbes", "Ines Tasnim Ben Aamar"]
LABELS = {"none": "Sans refroidissement", "reactive": "Réactif", "anticipatory": "Anticipatif", "proportional": "Proportionnel"}

font_dir = Path("C:/Windows/Fonts")
for family, filename in [("Academic", "times.ttf"), ("Academic-Bold", "timesbd.ttf"), ("Academic-Italic", "timesi.ttf")]:
    if (font_dir / filename).exists():
        pdfmetrics.registerFont(TTFont(family, str(font_dir / filename)))
    else:
        pdfmetrics.registerFont(TTFont(family, str(Path(__import__('os').environ['SMART_DC_FONT_DIR']) / filename)))
pdfmetrics.registerFontFamily("Academic", normal="Academic", bold="Academic-Bold", italic="Academic-Italic", boldItalic="Academic-Bold")
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="BodyAcademic", fontName="Academic", fontSize=11.5, leading=16.3, spaceAfter=10, alignment=TA_JUSTIFY, textColor=NAVY))
styles.add(ParagraphStyle(name="SectionAcademic", fontName="Academic-Bold", fontSize=25, leading=29, spaceAfter=18, textColor=NAVY))
styles.add(ParagraphStyle(name="SubAcademic", fontName="Academic-Bold", fontSize=14, leading=18, spaceBefore=10, spaceAfter=7, textColor=GREEN))
styles.add(ParagraphStyle(name="SmallAcademic", fontName="Academic", fontSize=9, leading=12, spaceAfter=6, textColor=GREY))
styles.add(ParagraphStyle(name="TableAcademic", fontName="Academic", fontSize=9.5, leading=12, textColor=NAVY))
styles.add(ParagraphStyle(name="WhiteAcademic", fontName="Academic-Bold", fontSize=10, leading=12, textColor=colors.white))
styles.add(ParagraphStyle(name="TeamAcademic", fontName="Academic-Bold", fontSize=14, leading=18, textColor=NAVY))


def p(text, style="BodyAcademic"):
    return Paragraph(text, styles[style])


def table(headers, rows, widths, body_style="TableAcademic"):
    values = [[p(html.escape(str(v)), "WhiteAcademic") for v in headers]]
    values += [[p(html.escape(str(v)), body_style) for v in row] for row in rows]
    t = Table(values, colWidths=widths, hAlign="LEFT", repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), GREEN), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, MINT]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9), ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9), ("LINEBELOW", (0, 0), (-1, 0), 1, GREEN),
    ]))
    return t


class ThermalChart(Flowable):
    def __init__(self, width=475, height=190):
        Flowable.__init__(self)
        self.width, self.height = width, height

    def draw(self):
        c = self.canv
        left, bottom, width, height = 34, 35, self.width - 50, self.height - 65
        y = lambda value: bottom + (value - 28) / 24 * height
        x = lambda minute: left + minute / 179 * width
        c.setFillColor(colors.HexColor("#fcf0ea"))
        c.rect(left, y(45), width, y(52) - y(45), fill=1, stroke=0)
        c.setFont("Academic", 9)
        for temp in [30, 35, 40, 45, 50]:
            c.setStrokeColor(colors.HexColor("#dfe8e3")); c.line(left, y(temp), left+width, y(temp))
            c.setFillColor(GREY); c.drawRightString(left-6, y(temp)-3, str(temp))
        for minute in [0, 30, 60, 90, 120, 150, 179]:
            c.drawCentredString(x(minute), bottom-15, str(minute))
        c.drawRightString(left+width, 4, "Temps (minutes)")
        c.drawString(0, self.height-12, "°C")
        for index, strategy in enumerate(LABELS):
            run = next(r for r in DATA["results"] if r["scenario"] == "critical" and r["seed"] == 42 and r["strategy"] == strategy)
            points = [r for r in run["trajectory"] if r["server"] == 3]
            path = c.beginPath(); path.moveTo(x(points[0]["minute"]), y(points[0]["temperature_c"]))
            for row in points[1:]:
                path.lineTo(x(row["minute"]), y(row["temperature_c"]))
            c.setStrokeColor(PALETTE[index]); c.setLineWidth(1.8); c.drawPath(path)
            c.setFillColor(PALETTE[index]); c.setFont("Academic", 9)
            c.drawString(left + index * 109, self.height-13, ["Sans contrôle", "Réactif", "Anticipatif", "Proportionnel"][index])


class Architecture(Flowable):
    width, height = 475, 230

    def draw(self):
        c = self.canv
        def node(x, y, w, title, subtitle):
            c.setFillColor(MINT); c.setStrokeColor(colors.HexColor("#c3d8ce")); c.roundRect(x, y, w, 52, 5, fill=1)
            c.setFillColor(GREEN); c.setFont("Academic-Bold", 12); c.drawCentredString(x+w/2, y+32, title)
            c.setFillColor(NAVY); c.setFont("Academic", 9); c.drawCentredString(x+w/2, y+16, subtitle)
        node(0, 172, 140, "ESP32 + DHT22", "Mesure et commande locale")
        node(0, 82, 140, "Broker MQTT TLS", "Identités et droits par topic")
        node(175, 82, 125, "Collecteur Python", "Validation et dédoublonnage")
        node(335, 82, 140, "SQLite", "Mesures, incidents, expériences")
        node(335, 172, 140, "Application web", "Dashboard sur le poste local")
        node(335, 0, 140, "Simulation Python", "4 contrôleurs et graines appariées")
        c.setStrokeColor(GREEN); c.setLineWidth(1.5)
        for x1, y1, x2, y2 in [(70,172,70,134), (140,108,175,108), (300,108,335,108), (405,134,405,172), (405,52,405,82)]:
            c.line(x1,y1,x2,y2)
        c.setFont("Academic-Italic", 10); c.setFillColor(GREY)
        c.drawString(0, 24, "La commande locale reste indépendante du navigateur.")


story = []
def chapter(number, title, sections):
    story.append(PageBreak())
    story.append(p(f"SMART DC / {number:02d}", "SmallAcademic"))
    story.append(p(title, "SectionAcademic"))
    for item in sections:
        story.append(item if not isinstance(item, str) else p(item))


story.extend([Spacer(1,20), Image(str(DOCS/"assets/isg-tunis-logo.png"), width=255, height=104), Spacer(1,34),
              Paragraph("RAPPORT DE PROJET IoT", ParagraphStyle("coverKicker", fontName="Academic-Bold", fontSize=12, leading=16, textColor=GREEN, alignment=TA_CENTER)),
              Spacer(1,18), Paragraph("SMART DC", ParagraphStyle("coverTitle", fontName="Academic-Bold", fontSize=48, leading=52, alignment=TA_CENTER, textColor=NAVY)),
              Spacer(1,14), Paragraph("Supervision thermique et aide à la décision<br/>pour les salles serveurs", ParagraphStyle("coverSub", fontName="Academic", fontSize=22, leading=28, alignment=TA_CENTER, textColor=GREEN)),
              Spacer(1,25), p("Version 2.0 · Du prototype pédagogique au pilote local", "SmallAcademic"),
              Spacer(1,23), table(["Équipe de réalisation"], [[name] for name in NAMES], [475], "TeamAcademic"), Spacer(1,25),
              p("<b>Institut Supérieur de Gestion de Tunis</b><br/>Licence en Business Computing · Projet Internet des Objets<br/>14 décembre 2026"),
              Spacer(1,14), p("Périmètre : application locale, simulation reproductible et intégration matérielle de référence. Les performances présentées sont simulées ; la validation sur site reste à réaliser.", "SmallAcademic")])

chapter(1, "Synthèse et objectifs", [
    "SMART DC répond à un problème simple : suivre l'évolution thermique d'une salle serveurs, repérer les situations anormales et aider l'opérateur à choisir une réaction. Le projet initial a démontré une chaîne IoT et plusieurs scénarios simulés. Cette nouvelle version transforme cette démonstration en un ensemble réutilisable : code structuré, tableau de bord interactif, stockage persistant, incidents et protocole d'évaluation.",
    p("Trois objectifs pour la version 2", "SubAcademic"),
    table(["Objectif", "Résultat livré"], [
        ["Comprendre et comparer", "Laboratoire de simulation : quatre contrôleurs, trois scénarios et expériences appariées sur plusieurs graines."],
        ["Suivre et expliquer", "Mesures historisées, registre des appareils et chronologie des incidents avec acquittement et rétablissement."],
        ["Préparer un essai réel", "Contrat JSON, collecteur MQTT TLS, firmware ESP32 de banc et critères d'acceptation d'un pilote."],
    ], [130,345]), Spacer(1,16),
    "Sur cinq graines, dans le scénario critique de référence, le contrôle réactif réduit l'exposition de 204,0 à 3,4 minutes-serveur au-dessus du seuil critique. Le contrôle proportionnel donne zéro minute critique dans ces essais, avec une consommation de refroidissement supérieure à celle du réactif. Ces résultats caractérisent le modèle ; ils ne mesurent pas une économie réelle.",
    p("Comment lire ce rapport", "SubAcademic"),
    "Les sections 2 à 7 expliquent les sources, l'architecture et le fonctionnement. Les sections 8 à 11 présentent les expériences et leurs résultats. Les sections 12 à 15 précisent la validation, le déploiement local, le passage au pilote et les références. Les détails d'installation sont également fournis dans le README.",
    p("Source : rapport initial et notebooks de l'équipe ; artifacts/baseline.json, configuration f493720567d8.", "SmallAcademic")])

chapter(2, "Ce qui change depuis le prototype", [
    "Le rapport initial est conservé comme référence historique. Il distinguait le prototype physique, fondé sur ESP32, Wi-Fi, ThingSpeak et Lovable, de la simulation Python utilisant NumPy, Matplotlib et des exports CSV. Le notebook Colab partagé ensuite contient plusieurs cellules correspondant à des versions successives des règles et des graphiques.",
    table(["Constat dans les sources", "Amélioration appliquée"], [
        ["Seuils et logique reproduits dans plusieurs cellules", "Une configuration validée : warning 35 °C, critical 45 °C et arrêt 33 °C par défaut."],
        ["Graphiques produits après exécution manuelle", "Interface interactive, filtres, historique des expériences et exports."],
        ["Lecture échantillonnée et durée physique parfois confondues", "Évolution minute par minute et observations échantillonnées calculées séparément."],
        ["Énergie ambiguë entre un appareil commun et trois appareils", "Topologie explicite ; une unité partagée facturée une seule fois."],
        ["Alertes assimilées à des changements d'état", "Incidents persistants avec durée de confirmation, acquittement et rétablissement."],
    ], [224,251]), Spacer(1,14),
    "Les anciens résultats de 177 à 12 minutes critiques et 5,25 kWh appartiennent à la version 1. La version 2 modifie le protocole, le comptage de l'énergie et la résolution temporelle. Mélanger les chiffres des deux versions donnerait une comparaison trompeuse.",
    "Les notebooks d'origine sont archivés sans leurs sorties d'exécution. Le nouveau notebook importe le package au lieu de recopier le moteur. Le développement d'une interface locale ne signifie pas que les services ThingSpeak ou Lovable ont été modifiés.",
    p("Sources : legacy/SMART_DC_Rapport_IoT_v1.pdf ; les trois notebooks archivés dans legacy/ ; docs/sources.md.", "SmallAcademic")])

chapter(3, "Architecture de la solution", [
    "La version 2 sépare les responsabilités. Le dispositif mesure et commande localement le ventilateur du banc. Le broker transporte les messages. Le collecteur Python vérifie leur structure et les écrit dans SQLite. Le serveur local expose les données au navigateur et surveille les appareils attendus. Le simulateur produit ses propres expériences, clairement identifiées.",
    Architecture(), Spacer(1,12),
    p("Deux flux, une traçabilité commune", "SubAcademic"),
    "Le flux physique arrive par MQTT avec chiffrement TLS et identification des appareils. Le flux expérimental est créé par le moteur Python et enregistré avec sa configuration et ses graines. Un générateur de démonstration fournit également des messages live portant explicitement la source <i>demo</i>. Ces données ne sont jamais présentées comme des mesures matérielles.",
    "Le navigateur ne réalise ni l'acquisition MQTT ni la commande matérielle. Il interroge une API locale. Fermer un onglet ne supprime donc pas les données déjà enregistrées. En revanche, arrêter le collecteur interrompt la collecte et arrêter le serveur suspend les vérifications périodiques et les notifications.",
    p("Portée du déploiement", "SubAcademic"),
    "Le serveur écoute uniquement sur 127.0.0.1. Il convient à un poste de démonstration ou à un pilote local. L'accès distant multi-utilisateur exige une autre enveloppe de déploiement : authentification, rôles, TLS HTTP, contrôle des accès et serveur de production."])

chapter(4, "Données, fréquence et stockage", [
    "Un message décrit un échantillon horodaté d'un appareil. L'identifiant du dispositif est enregistré à l'avance, ce qui permet de détecter l'absence de données même avant sa première transmission. L'identifiant de message reste unique d'un redémarrage à l'autre.",
    table(["Champ", "Sens et validation"], [
        ["device_id / message_id", "Appareil connu et identifiant unique de l'échantillon."],
        ["timestamp", "Instant de mesure ISO 8601 avec fuseau ; UTC recommandé."],
        ["temperature_c", "Nombre fini entre -40 et 125 °C. Ce contrôle ne garantit pas l'exactitude du capteur."],
        ["cpu_pct", "Valeur facultative de 0 à 100 ; null pour le DHT22 sans agent hôte."],
        ["source", "device, demo ou agent ; permet de distinguer l'origine des données."],
    ], [130,345]), Spacer(1,12),
    "La clé (device_id, message_id) élimine les doublons de transport. Un nouvel identifiant portant un horodatage antérieur ou égal au dernier échantillon est rejeté : un ancien message ne remplace pas la mesure récente. Le système distingue l'instant observé et l'instant reçu. La fraîcheur repose sur la mesure, afin qu'un message retardé ne masque pas un appareil hors ligne.",
    p("Organisation de SQLite", "SubAcademic"),
    "Les tables devices et readings stockent le registre et les mesures. incidents et incident_events gardent l'état courant et la chronologie. notifications joue le rôle de file durable d'envoi. experiments conserve les expériences complètes. Les transactions protègent les mises à jour liées ; le mode WAL facilite la coexistence des processus locaux.",
    "Une table de faits contient les observations numériques ; les dimensions décrivent le temps, l'appareil ou l'emplacement. Cette idée analytique reste utile, mais la base livrée est une base opérationnelle normalisée, pas un entrepôt décisionnel complet en étoile. Un export peut alimenter ultérieurement un tel entrepôt.",
    p("Le banc échantillonne toutes les 5 secondes ; le scénario de référence observe toutes les 3 minutes. Ces deux fréquences répondent à des usages distincts.", "SmallAcademic")])

chapter(5, "Modèle thermique et contrôleurs", [
    "Le simulateur calcule la température des trois serveurs à chaque minute. La charge CPU produit de la chaleur, l'échange avec l'ambiance dissipe une partie de cette chaleur, un faible couplage relie les serveurs et le refroidissement retire de la chaleur. Un bruit contrôlé par une graine représente une variabilité limitée.",
    p("Équation discrète utilisée", "SubAcademic"),
    "T<sub>i,t+1</sub> = T<sub>i,t</sub> + 0,012 × CPU<sub>i,t</sub> × f<sub>i</sub> − 0,05 × (T<sub>i,t</sub> − A<sub>t</sub>) + c × (T̄<sub>t</sub> − T<sub>i,t</sub>) − k × u<sub>i,t</sub> + ε<sub>i,t</sub>.",
    "Les facteurs f valent 1,00 ; 1,05 ; 1,10. Par défaut, A = 22 °C, c = 0,01 et k = 1 °C par minute à pleine intensité. u est compris entre 0 et 1. Les coefficients sont pédagogiques et non identifiés sur une salle réelle. La température simulée n'est pas rattachée à un point de mesure normalisé.",
    table(["Stratégie", "Décision"], [
        ["Sans refroidissement", "u = 0 ; référence pour quantifier l'exposition."],
        ["Réactive", "Active à 45 °C ; conserve l'état jusqu'à un retour à 33 °C."],
        ["Anticipative", "Même hystérésis ; démarre aussi si la pente récente projette 45 °C à dix minutes, à partir de 35 °C."],
        ["Proportionnelle", "u = min(1, max(0, (T − 33) / (45 − 33)))."],
    ], [130,345]), Spacer(1,12),
    "Avec une unité partagée, la demande se fonde sur le serveur le plus défavorable et agit sur tous les serveurs ; sa puissance est comptée une fois. Avec trois unités indépendantes, les demandes et les puissances sont additionnées. Une panne met l'intensité délivrée à zéro même si la commande demande de refroidir.",
    "La règle anticipative extrapole une pente. Elle n'apprend pas sur des données historiques et ne doit pas être présentée comme un modèle d'intelligence artificielle entraîné."])

chapter(6, "Comment les dashboards sont construits", [
    "Le tableau de bord suit une chaîne explicable : le moteur produit les valeurs, la base les conserve, l'API les transmet, puis le navigateur les représente. Les graphiques ne créent pas les décisions métier et ne modifient pas les mesures.",
    table(["Composant", "Qui fait quoi ?"], [
        ["config.py", "Définit et valide les paramètres et les seuils partagés."],
        ["simulation.py", "Génère la charge, calcule les températures, applique les contrôleurs et produit les indicateurs."],
        ["storage.py", "Valide les mesures réelles, classe selon les seuils, gère incidents et écrit dans SQLite."],
        ["server.py", "Répond aux demandes HTTP et expose l'historique, les mesures et les exports."],
        ["web/app.js", "Récupère le JSON, filtre les vues et trace les courbes sur un Canvas HTML."],
        ["web/style.css", "Organise couleurs, cartes, tables et adaptation aux petits écrans."],
    ], [130,345]), Spacer(1,12),
    p("Les quatre vues de l'application", "SubAcademic"),
    "Le laboratoire compare les contrôleurs, les scénarios et les serveurs ; il affiche une trajectoire représentative de la première graine et des indicateurs agrégés sur toutes les graines. La vue live présente l'historique récent et la dernière mesure. La vue incidents sépare les ouvertures, les acquittements et les rétablissements. Le registre indique les appareils attendus et leur fraîcheur.",
    "Les cartes résument les indicateurs. Les courbes montrent leur évolution. Les tables permettent une comparaison exacte. Les boutons JSON et CSV facilitent la vérification indépendante. L'interface live s'actualise toutes les cinq secondes lorsqu'une de ses vues est ouverte.",
    p("Ce que le membre 2 peut expliquer à l'oral", "SubAcademic"),
    "« J'ai organisé les données pour qu'elles soient compréhensibles : des cartes pour résumer, des courbes pour suivre les variations et des tables pour comparer. Dans le notebook initial, NumPy calcule, pandas organise les tableaux et Matplotlib dessine les figures. Dans la version améliorée, Python calcule et stocke, puis JavaScript dessine l'interface interactive. La classification est une règle dans le code, pas une décision prise par le graphique. »"])

chapter(7, "Incidents et décisions traçables", [
    "Une mesure dépassant un seuil n'est pas automatiquement un nouvel incident à chaque transmission. Le système attend un dépassement soutenu, conserve un incident actif et enregistre uniquement les transitions utiles. Cette logique limite les répétitions et rend l'historique lisible.",
    table(["Événement", "Effet dans la version 2"], [
        ["Dépassement soutenu", "Ouverture après 30 secondes par défaut ; warning ou critical selon le niveau confirmé."],
        ["Changement de sévérité", "Mise à jour de l'incident ; nouvel événement et remise à zéro de l'acquittement."],
        ["Acquittement", "Nom de l'opérateur et date enregistrés ; l'incident reste actif tant que sa cause persiste."],
        ["Retour à ≤ 33 °C", "Rétablissement de l'incident thermique et événement de récupération."],
        ["Absence de mesures", "Incident offline après le délai configuré ; vérification périodique par le serveur."],
    ], [150,325]), Spacer(1,14),
    "L'hystérésis sépare le seuil d'activation du seuil d'arrêt. Sans cette séparation, une petite oscillation près du seuil peut activer puis désactiver le refroidissement trop souvent. La confirmation temporelle traite une autre difficulté : une pointe très brève ne doit pas forcément déclencher une intervention.",
    p("Notifications durables", "SubAcademic"),
    "Une notification est d'abord enregistrée dans la base, puis envoyée si un webhook HTTPS est configuré. En cas d'échec, elle reste en attente et sera réessayée. Une clé d'idempotence permet au destinataire de reconnaître les répétitions. L'envoi est au moins une fois : le destinataire doit gérer les doublons possibles après un incident réseau ou un redémarrage.",
    "Aucun service de notification externe n'est configuré par défaut. Les tests couvrent l'échec, la reprise et l'envoi simulé. Une réception réelle par email ou par un outil d'astreinte reste une étape du pilote."])

chapter(8, "Protocole d'expérimentation", [
    "Pour comparer équitablement les stratégies, chaque graine crée les mêmes charges CPU, les mêmes perturbations et les mêmes défauts exogènes pour les quatre contrôleurs. Seule la politique de refroidissement varie. La référence livrée utilise cinq graines, trois scénarios et quatre stratégies, soit 60 exécutions.",
    table(["Paramètre", "Valeur de référence"], [
        ["Durée / observation", "180 minutes / toutes les 3 minutes"],
        ["Graines", "42, 43, 44, 45, 46"],
        ["Topologie / puissance", "Une unité partagée / 3,5 kW à pleine intensité"],
        ["Ambiance / seuils", "22 °C / warning 35 °C ; critical 45 °C ; arrêt 33 °C"],
        ["Scénarios", "Normal : charge proche de 40 % ; progressif : jusqu'à 85 % ; critique : plateau à 100 %, puis baisse."],
        ["Identité de configuration", DATA["config_hash"]],
    ], [155,320]), Spacer(1,14),
    p("Indicateurs et unités", "SubAcademic"),
    "L'exposition critique additionne, pour chaque minute et chaque serveur, la présence au-dessus de 45 °C. Une minute critique sur trois serveurs compte trois minutes-serveur. La disponibilité thermique vaut 100 × (1 − exposition / (3 × durée)). Les degrés-minutes critiques prennent aussi en compte l'amplitude du dépassement.",
    "L'énergie de refroidissement vaut Σ intensité × puissance × 1/60, en kWh. Cette hypothèse linéaire simplifie le fonctionnement d'un système réel ; elle n'inclut pas l'énergie informatique. Le projet ne calcule donc pas un PUE ni une facture réelle. Les moyennes sont accompagnées de l'écart-type d'échantillon, et le nombre de valeurs disponibles est conservé.",
    "Les données échantillonnées servent aux contrôleurs ; le calcul d'exposition exploite l'état minute par minute. Une mesure peu fréquente peut manquer un dépassement court. Le nombre d'échantillons critiques est donc un indicateur distinct de la durée physique critique."])

critical = [row for row in DATA["summary"] if row["scenario"] == "critical"]
rows = []
for row in critical:
    m = row["metrics"]
    rows.append([LABELS[row["strategy"]], f'{m["max_temperature_c"]["mean"]:.2f} ± {m["max_temperature_c"]["std"]:.2f}',
                 f'{m["critical_server_min"]["mean"]:.1f} ± {m["critical_server_min"]["std"]:.1f}', f'{m["energy_kwh"]["mean"]:.3f} ± {m["energy_kwh"]["std"]:.3f}'])
chapter(9, "Résultats de la référence", [
    "Dans le scénario critique, le réactif réduit fortement les dépassements mais conserve quelques minutes critiques, liées notamment à son déclenchement tardif et à l'observation discrète. L'anticipatif et le proportionnel évitent le seuil dans les cinq exécutions de référence, en utilisant davantage d'énergie que le réactif.",
    table(["Contrôleur", "Pic (°C)", "Critique (min-serveur)", "Énergie (kWh)"], rows, [125,110,120,120]), Spacer(1,12), ThermalChart(),
    p("Figure : serveur 3, scénario critique, graine 42. Les zones et courbes proviennent du même moteur que le tableau de bord. Le tableau ci-dessus agrège les graines 42 à 46.", "SmallAcademic"),
    "Le proportionnel atteint un pic moyen de 39,00 °C pour 3,074 kWh, contre 45,24 °C et 2,415 kWh pour le réactif. Le choix dépend donc de la marge thermique et de l'énergie que l'opérateur accepte de consacrer à cette marge. Une réduction de l'exposition n'implique pas une réduction de consommation.",
    "La disponibilité thermique moyenne passe de 62,222 % sans contrôle à 99,370 % avec le réactif. L'indicateur atteint 100 % pour les deux autres politiques sur cet échantillon. Il ne mesure pas la disponibilité d'un service informatique réel.",
    p("Source : artifacts/baseline.json ; config f493720567d8 ; n = 5 par stratégie. Les valeurs affichées sont arrondies.", "SmallAcademic")])

case_names = {"reference":"Référence", "independent":"3 unités indépendantes", "sampling_1min":"Observation 1 min", "sampling_5min":"Observation 5 min", "ambient_rise_5C":"Ambiance +5 °C", "cooling_failure_60_80":"Panne aux minutes 60–79", "sensor_faults":"Pertes, pointes et retard"}
sens_rows=[]
for case in SENSITIVITY:
    row=next(r for r in case["summary"] if r["strategy"]=="reactive")
    m=row["metrics"]
    sens_rows.append([case_names[case["case"]],f'{m["critical_server_min"]["mean"]:.1f}',f'{m["max_temperature_c"]["mean"]:.2f}',f'{m["energy_kwh"]["mean"]:.3f}'])
chapter(10, "Sensibilité et défaillances", [
    "Le benchmark complémentaire croise sept configurations avec quatre stratégies et cinq graines, soit 140 exécutions du scénario critique. Il modifie séparément la topologie, la période d'observation, la dérive d'ambiance, une panne de refroidissement et la qualité des observations.",
    table(["Cas — contrôleur réactif", "Critique (min-serveur)", "Pic (°C)", "Énergie (kWh)"], sens_rows, [195,100,85,95]), Spacer(1,15),
    "La période d'observation modifie la rapidité de réaction ; une collecte plus fréquente n'améliore pas automatiquement tous les indicateurs, car elle modifie également les instants d'arrêt et le cyclage. Les trois unités indépendantes n'ont pas le même budget énergétique qu'une unité commune : l'expérience change la topologie, pas uniquement l'algorithme.",
    p("Ce que les défauts simulés démontrent", "SubAcademic"),
    "Pendant la panne, la demande de refroidissement peut rester active alors que l'intensité effectivement délivrée est nulle. Le calcul de température utilise cette intensité délivrée. Les pertes et les retards modifient les observations disponibles ; une donnée devenue trop ancienne conduit à une demande conservatrice de refroidissement.",
    "Les pointes injectées sont accompagnées d'un indicateur connu du simulateur. Leur rejet exploite donc cette connaissance artificielle. Ce test vérifie la réaction à des observations marquées invalides, mais ne mesure pas la capacité à découvrir une panne inconnue sur un vrai capteur.",
    p("Source : artifacts/sensitivity.json et sensitivity.csv. Les écarts-types complets restent disponibles dans les fichiers, même lorsque ce tableau présente seulement les moyennes.", "SmallAcademic")])

chapter(11, "Prévision : une base évaluée séparément", [
    "Un module de recherche complémentaire estime la température une minute à l'avance par régression linéaire. Il utilise la température simulée, la charge CPU, le refroidissement délivré, l'ambiance et la moyenne des températures voisines. Ce modèle est distinct de la règle anticipative utilisée pour commander le refroidissement.",
    table(["Jeu", "Graines / rôle"], [["Apprentissage", "42–44 : estimation des coefficients par moindres carrés."], ["Calibration", "45 : quantile à 95 % des résidus absolus."], ["Test", "46 : évaluation finale, jamais utilisée pour ajuster les coefficients ni l'intervalle."]], [130,345]), Spacer(1,15),
    table(["Indicateur sur le test", "Régression", "Persistance T(t+1) = T(t)"], [
        ["Erreur absolue moyenne (°C)", f'{FORECAST["model_scores"]["mae_c"]:.4f}', f'{FORECAST["persistence_scores"]["mae_c"]:.4f}'],
        ["Racine de l'erreur quadratique (°C)", f'{FORECAST["model_scores"]["rmse_c"]:.4f}', f'{FORECAST["persistence_scores"]["rmse_c"]:.4f}'],
    ], [225,100,150]), Spacer(1,15),
    f'Le test comprend {FORECAST["test_samples"]:,} couples état/suivant, toutes stratégies et tous scénarios confondus. Un intervalle empirique de ± {FORECAST["calibration_absolute_residual_q95_c"]:.3f} °C couvre {FORECAST["test_interval_coverage_pct"]:.2f} % des valeurs du test. Ces observations sont corrélées ; elles ne constituent pas autant d\'essais indépendants.',
    p("Limites d'interprétation", "SubAcademic"),
    "Les entrées utilisent l'état véritable du simulateur et une équation proche de sa dynamique. Une bonne précision dans ce contexte est attendue et n'établit pas la précision sur des mesures bruitées, un autre site ou des températures extrêmes. Une seule graine de test ne suffit pas à caractériser toute l'incertitude.",
    "Avant un usage opérationnel, il faut entraîner et évaluer sur des périodes réelles séparées dans le temps, vérifier la qualité des capteurs et comparer à une référence simple. Aucune action matérielle n'est commandée par ce module de prévision.",
    p("Sources : smart_dc/forecast.py ; artifacts/forecast.json ; NumPy, documentation de numpy.linalg.lstsq.", "SmallAcademic")])

chapter(12, "Validation et limites techniques", [
    "La suite automatisée comprend 16 tests, exécutés avec succès sur l'environnement de développement. Elle vérifie des propriétés métier et des chemins d'échec, plutôt que seulement la présence d'une fonction. Une définition GitHub Actions est fournie pour rejouer ces tests sous Python 3.10 et 3.12 après publication.",
    table(["Famille", "Vérifications réalisées"], [
        ["Modèle et contrôle", "Bornes, hystérésis, énergie par unité, répétabilité, appariement des charges et panne totale."],
        ["Données et incidents", "Doublons concurrents, messages périmés, rejet atomique, ouverture soutenue, acquittement et récupération après réouverture de la base."],
        ["API locale", "Page de démarrage, configuration, enregistrement, refus d'un Host inconnu et de mutations sans token."],
        ["Recherche et notifications", "Séparation apprentissage/calibration/test ; webhook désactivé ; échec puis reprise durable avec clé d'idempotence."],
    ], [135,340]), Spacer(1,16),
    "Les contrôles HTTP incluent un Host autorisé, une vérification d'origine pour les mutations du navigateur, un jeton CSRF et une politique de contenu restrictive. L'ingestion HTTP utilise un jeton bearer distinct. Les valeurs HTML provenant des données sont échappées dans l'interface. Les secrets de connexion sont exclus du dépôt.",
    p("Ce qui n'est pas encore validé", "SubAcademic"),
    "Le firmware n'a pas été compilé ni téléversé ici. Les essais sur broker réel, la réception d'un webhook externe, la mesure du ventilateur et l'installation dans une salle serveurs restent à exécuter. L'existence de code de référence ne remplace pas ces essais.",
    "Le serveur HTTP standard de Python est limité au poste local ; sa documentation déconseille son emploi en production. Le projet n'inclut pas de comptes utilisateurs, de rôles, de haute disponibilité ni de politique automatique de conservation. La réponse live est plafonnée à 10 000 lignes et sept jours, sans supprimer les données plus anciennes.",
    p("Sources : tests/ ; .github/workflows/checks.yml ; documentation officielle Python http.server.", "SmallAcademic")])

chapter(13, "Installation et exploitation", [
    "Le package nécessite Python 3.10 ou plus récent et NumPy. L'interface utilise HTML, CSS et JavaScript sans compilation front-end ni compte cloud. Les options MQTT et documents sont des dépendances supplémentaires. Le README contient les commandes exactes et distingue les systèmes Windows et Unix.",
    table(["Étape", "Commande depuis la racine"], [
        ["Installer", "python -m pip install -e ."],
        ["Démarrer", "python -m smart_dc serve"],
        ["Démonstration live", "python -m smart_dc demo"],
        ["Expérience", "python -m smart_dc experiment --seeds 5"],
        ["Tests", "python -m unittest discover -s tests -v"],
        ["Paramètres", "python -m smart_dc --config config.example.json serve"],
    ], [135,340]), Spacer(1,15),
    "L'application se consulte à l'adresse http://127.0.0.1:8765. Les processus doivent partager le même chemin de base et la même configuration. Les mesures sont conservées après fermeture du navigateur et redémarrage. Les changements de seuils ne reclassent pas automatiquement les anciens événements ; il faut conserver le contexte de configuration et préparer un éventuel outil de migration.",
    p("Matériel et maintenance", "SubAcademic"),
    "Le banc utilise un ESP32, un DHT22 et un ventilateur basse tension commandé par un étage de puissance adapté. Un modèle de fichier de secrets et un générateur de seuils sont fournis. Le firmware publie en QoS 0 ; l'abonnement QoS 1 du collecteur n'améliore pas rétroactivement cette garantie de livraison.",
    "Les sauvegardes doivent respecter les transactions SQLite : arrêter les écrivains avant une copie simple, ou utiliser l'API de sauvegarde pour une copie en ligne. Il faut suivre la taille de la base, l'espace disque, les erreurs de collecte et les notifications en attente. Les fichiers runtime restent privés et sont ignorés par git."])

chapter(14, "Du projet à une solution utile", [
    "Le premier terrain d'expérimentation pertinent est une petite salle serveurs, par exemple dans une université ou une PME. L'objectif initial est de comprendre les besoins de l'opérateur et d'améliorer la visibilité thermique. Une phase de monitoring seul permet de collecter des traces utiles sans confier immédiatement la commande des équipements au logiciel.",
    table(["Phase", "Livrable et décision de passage"], [
        ["1. Banc basse tension", "Compilation, calibration, coupures capteur/réseau et redémarrage. Vérifier la réaction locale et le retour d'état du ventilateur."],
        ["2. Monitoring réel", "Positions des capteurs documentées, comparaison à une référence, suivi des données manquantes et des alarmes."],
        ["3. Mode conseil", "Rejouer les règles sans action automatique ; faire qualifier faux positifs, événements manqués et délais par l'opérateur."],
        ["4. Essai supervisé", "Interface d'action documentée, interverrouillages, autorisation du site et procédure de retour en arrière."],
        ["5. Extension", "Authentification, rôles, rétention, tests de charge et choix d'une infrastructure multi-site."],
    ], [140,335]), Spacer(1,14),
    p("Positionnement à explorer", "SubAcademic"),
    "Une offre éventuelle pourrait associer installation des capteurs, supervision et rapport périodique d'incidents. Avant de fixer un prix, il faut interroger des responsables informatiques : quels incidents ont-ils connus, quels outils possèdent-ils déjà, quelles contraintes d'installation et quelle valeur accordent-ils à cette information ? Aucun chiffre de marché ni prévision de revenu n'est établi ici.",
    "La valeur à tester est la traçabilité : comprendre quelle mesure a déclenché quelle règle, quelle personne a acquitté l'événement et quand la situation est revenue à la normale. Les simulations aident à préparer ces décisions ; les preuves d'efficacité et d'économie doivent venir d'un pilote instrumenté.",
    p("Conclusion", "SubAcademic"),
    "SMART DC dispose désormais d'un socle logiciel reproductible et d'une trajectoire concrète vers un pilote. Le prochain progrès décisif sera la collecte de données réelles et la validation avec un opérateur, afin de calibrer le modèle et d'établir la qualité des alertes dans son contexte d'usage."])

chapter(15, "Références et livrables", [
    p("Sources du projet", "SubAcademic"),
    "[1] Équipe SMART DC. <i>SMART_DC_Rapport_IoT.pdf</i>, rapport initial fourni par les auteurs. Copie : legacy/SMART_DC_Rapport_IoT_v1.pdf. Référence pour le contexte, le logo, la chaîne physique et les résultats historiques.",
    "[2] Équipe SMART DC. <i>smart_dc.ipynb</i> et <i>smart_dc_dashboards.ipynb</i>. Notebooks initiaux, archivés avec leurs sorties effacées dans legacy/.",
    "[3] Équipe SMART DC. <i>SMART_DC_Prototype</i>, notebook partagé. Colab : colab.research.google.com/drive/1gzRiO3npeZlbMYAJNQWZxNMVIg6X9zBY. Copie de travail archivée le 14 décembre 2026 dans legacy/SMART_DC_Prototype_colab.ipynb.",
    p("Documentation technique officielle", "SubAcademic"),
    "[4] Python Software Foundation. <i>sqlite3 — DB-API 2.0 interface</i>. docs.python.org/3/library/sqlite3.html.",
    "[5] Python Software Foundation. <i>http.server — HTTP servers</i>. docs.python.org/3/library/http.server.html.",
    "[6] NumPy. <i>Random Generator</i> et <i>numpy.linalg.lstsq</i>. numpy.org/doc/stable/reference/random/generator.html ; numpy.org/doc/stable/reference/generated/numpy.linalg.lstsq.html.",
    "[7] Eclipse Foundation. <i>Paho MQTT Python client</i>. eclipse.dev/paho/files/paho.mqtt.python/html/client.html.",
    "[8] Espressif Systems. <i>Arduino-ESP32 documentation</i>. docs.espressif.com/projects/arduino-esp32/en/latest/.",
    "[9] PubSubClient. <i>API documentation</i>. pubsubclient.knolleary.net/api. Référence d'intégration à vérifier lors de la compilation du banc.",
    p("Preuves reproductibles", "SubAcademic"),
    "Les fichiers artifacts/baseline.json, sensitivity.json, sensitivity.csv et forecast.json contiennent les paramètres et les résultats. Le code de calcul est dans smart_dc/ ; les procédures de reproduction sont dans README.md. Le rapport est reconstruit par tools/build_documents.py ; la présentation est construite séparément avec des éléments éditables.",
    p("Les références concernent le projet et son implémentation. Le logo identifie le contexte académique ; il n'implique pas une validation institutionnelle de la version 2.", "SmallAcademic")])


def page_frame(c, doc):
    w, h = A4
    c.saveState()
    c.setStrokeColor(GREEN); c.setLineWidth(0.7); c.rect(25,25,w-50,h-50)
    if doc.page > 1:
        c.setFont("Academic",9); c.setFillColor(GREY)
        c.drawString(52,h-44,"SMART DC 2.0  |  ISG Tunis")
        c.drawRightString(w-52,39,f"{doc.page:02d}")
        c.drawString(52,39,"Rapport de projet IoT · Résultats simulés")
    else:
        c.setFillColor(GREEN); c.rect(25,25,w-50,8,fill=1,stroke=0)
    c.restoreState()


def build_notebook():
    def md(text): return {"cell_type":"markdown", "metadata":{}, "source":text.splitlines(True)}
    def code(text): return {"cell_type":"code", "metadata":{}, "execution_count":None, "outputs":[], "source":text.splitlines(True)}
    cells=[md("# SMART DC 2.0 — exploration reproductible\n\nOuvrir ce notebook depuis la racine du dépôt ou son dossier notebooks. Installer le package avec `python -m pip install -e .`. Les données sont simulées.\n"),
           code("from pathlib import Path\nimport sys\nroot = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\nsys.path.insert(0, str(root))\nfrom smart_dc.config import Config\nfrom smart_dc.simulation import experiment\nfrom smart_dc.forecast import evaluate\nimport json\n"),
           md("## Une seule configuration\nLes mêmes seuils sont importés par le moteur. Une unité partagée de 3,5 kW est utilisée par défaut.\n"),
           code("cfg = Config()\ncfg.to_dict()\n"),
           md("## Expérience appariée\nChaque stratégie reçoit les mêmes charges et perturbations pour une graine donnée. Les KPI physiques sont calculés minute par minute.\n"),
           code("bundle = experiment(cfg, seeds=5)\nfor row in bundle['summary']:\n    if row['scenario'] == 'critical':\n        print(row['strategy'], {k: v['mean'] for k, v in row['metrics'].items()})\n"),
           md("## Export et prévision hors échantillon\nLe modèle de prévision est un baseline de recherche sur état simulé, distinct du contrôleur anticipatif.\n"),
           code("output = root / 'artifacts' / 'notebook-experiment.json'\noutput.parent.mkdir(exist_ok=True)\noutput.write_text(json.dumps(bundle, indent=2, allow_nan=False), encoding='utf-8')\nevaluate(bundle)\n"),
           md("## Tableau de bord interactif\nDans un terminal à la racine : `python -m smart_dc serve`, puis ouvrir http://127.0.0.1:8765. Pour du live synthétique : `python -m smart_dc demo` dans un deuxième terminal.\n\nLes notebooks v1 avec NumPy, pandas et Matplotlib restent dans `legacy/`. Cette version importe le moteur au lieu de dupliquer sa logique.\n")]
    target=ROOT/"notebooks/SMART_DC_2.ipynb"; target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps({"cells":cells,"metadata":{"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},"language_info":{"name":"python"}},"nbformat":4,"nbformat_minor":5},ensure_ascii=False,indent=1),encoding="utf-8")


if __name__ == "__main__":
    DOCS.mkdir(exist_ok=True)
    document = SimpleDocTemplate(str(DOCS/"SMART_DC_Rapport_v2.pdf"), pagesize=A4,
                                leftMargin=60,rightMargin=60,topMargin=65,bottomMargin=60,
                                title="SMART DC 2.0 — Supervision thermique et aide à la décision",
                                author=" · ".join(NAMES))
    document.build(story,onFirstPage=page_frame,onLaterPages=page_frame)
    c=canvas.Canvas(str(DOCS/"assets/thermal-comparison.pdf"),pagesize=(550,300))
    c.setFillColor(colors.white);c.rect(0,0,550,300,fill=1,stroke=0)
    c.setFont("Academic-Bold",18);c.setFillColor(NAVY);c.drawString(30,275,"SMART DC · Comparaison des contrôleurs")
    graph=ThermalChart(490,230);graph.canv=c;c.saveState();c.translate(25,25);graph.draw();c.restoreState();c.save()
    build_notebook()
    print("Built report, chart and clean notebook from committed data")
