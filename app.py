import os
import sqlite3
from datetime import date, datetime

from flask import Flask, redirect, render_template_string, request, url_for

BASE = os.path.dirname(os.path.abspath(__file__))
CHEMIN_DB = os.environ.get("DB_PATH", os.path.join(BASE, "evenements.db"))

app = Flask(__name__)

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]
JOURS = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"]


def connexion():
    conn = sqlite3.connect(CHEMIN_DB)
    conn.row_factory = sqlite3.Row
    return conn


def initialiser():
    with connexion() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS evenements ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " jour TEXT NOT NULL,"
            " heure TEXT NOT NULL DEFAULT '',"
            " titre TEXT NOT NULL)"
        )


def evenements_du_mois(annee, mois):
    prefixe = "%04d-%02d-" % (annee, mois)
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT id, jour, heure, titre FROM evenements WHERE jour LIKE ? "
            "ORDER BY jour, heure", (prefixe + "%",)
        ).fetchall()
    par_jour = {}
    for ligne in lignes:
        par_jour.setdefault(int(ligne["jour"][-2:]), []).append(ligne)
    return par_jour


def matchs_fixes():
    """Matchs listés dans matchs.json, affichés sans être enregistrés en base."""
    chemin = os.path.join(BASE, "matchs.json")
    if not os.path.exists(chemin):
        return []
    try:
        with open(chemin, "r", encoding="utf-8") as f:
            brut = json.load(f)
    except (ValueError, OSError):
        return []
    matchs = []
    for m in brut:
        try:
            matchs.append({"id": None, "jour": str(m["jour"]),
                           "heure": str(m.get("heure", "")),
                           "titre": str(m["titre"])})
        except (KeyError, TypeError):
            continue
    return matchs

def grille(annee, mois, par_jour):
    import calendar
import json
    semaines = calendar.Calendar(firstweekday=0).monthdayscalendar(annee, mois)
    auj = date.today()
    html = []
    for semaine in semaines:
        html.append("<tr>")
        for jour in semaine:
            if jour == 0:
                html.append("<td class=\"vide\"></td>")
                continue
            d = date(annee, mois, jour)
            classes = ["jour"]
            if d == auj:
                classes.append("auj")
            if jour in par_jour:
                classes.append("occupe")
            html.append("<td class=\"%s\"><span>%d</span></td>" % (" ".join(classes), jour))
        html.append("</tr>")
    return "".join(html)


PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Calendrier</title>
<style>
  *{box-sizing:border-box}
  body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;
       background:#0f1216;color:#e8edf3;padding:16px}
  .boite{max-width:520px;margin:0 auto}
  h1{font-size:20px;text-align:center;margin:8px 0 16px}
  .nav{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
  .nav a{color:#9fb0c2;text-decoration:none;padding:6px 12px;border:1px solid #2a333f;border-radius:8px}
  table{width:100%;border-collapse:collapse;table-layout:fixed}
  th{font-size:11px;color:#7d8ea0;font-weight:500;padding:6px 0}
  td{height:42px;text-align:center;font-size:15px;border-radius:8px}
  td.vide{}
  td.jour span{display:inline-block;width:30px;height:30px;line-height:30px;border-radius:15px}
  td.auj span{background:#2f81f7;color:#fff;font-weight:600}
  td.occupe span::after{content:"•";display:block;font-size:10px;line-height:6px;color:#2f81f7}
  form{display:grid;gap:8px;margin:18px 0 10px}
  input,button{width:100%;padding:11px;border-radius:10px;border:1px solid #2a333f;
               background:#171c23;color:#e8edf3;font-size:15px}
  button{background:#2f81f7;border:0;font-weight:600;color:#fff}
  ul{list-style:none;padding:0;margin:0}
  li{display:flex;justify-content:space-between;align-items:center;gap:8px;
     padding:10px;border-bottom:1px solid #222a34;font-size:14px}
  li form{margin:0;width:auto}
  li button{background:#243040;color:#ff8f8f;width:34px;height:34px;padding:0;font-size:16px}
  .vide-msg{color:#7d8ea0;font-size:14px;text-align:center;padding:14px}
  .erreur{color:#ff8f8f;font-size:14px}
</style></head><body><div class="boite">
<h1>Calendrier</h1>
<div class="nav">
  <a href="/?m={{ prec }}">‹</a>
  <strong>{{ titre }}</strong>
  <a href="/?m={{ suiv }}">›</a>
</div>
<table><tr>{% for j in jours %}<th>{{ j }}</th>{% endfor %}</tr>
{{ calendrier|safe }}</table>

{% if erreur %}<p class="erreur">{{ erreur }}</p>{% endif %}
<form method="post" action="/ajouter">
  <input type="hidden" name="m" value="{{ courant }}">
  <input type="date" name="jour" value="{{ auj }}" required>
  <input type="time" name="heure">
  <input type="text" name="titre" placeholder="Titre de l'événement" required maxlength="120">
  <button type="submit">Ajouter</button>
</form>

{% if liste %}
<ul>
{% for e in liste %}
  <li><span>{% if e.heure %}{{ e.heure }} · {% endif %}{{ e.jour[8:10] }} {{ mois_court }} — {{ e.titre }}</span>
      {% if e["id"] %}<form method="post" action="/supprimer/{{ e.id }}">
        <input type="hidden" name="m" value="{{ courant }}">
        <button type="submit" title="Supprimer">×</button></form>{% endif %}</li>
{% endfor %}
</ul>
{% else %}<p class="vide-msg">Aucun événement ce mois-ci.</p>{% endif %}
</div></body></html>"""


@app.route("/")
def accueil():
    auj = date.today()
    brut = request.args.get("m", "")
    try:
        annee, mois = [int(x) for x in brut.split("-")]
        if not 1 <= mois <= 12:
            raise ValueError
    except (ValueError, TypeError):
        annee, mois = auj.year, auj.month
    par_jour = evenements_du_mois(annee, mois)
    prefixe = "%04d-%02d-" % (annee, mois)
    for m in matchs_fixes():
        if not m["jour"].startswith(prefixe):
            continue
        par_jour.setdefault(int(m["jour"][-2:]), []).append(m)
    liste = []
    for jour in sorted(par_jour):
        liste.extend(par_jour[jour])
    prec = (annee - 1, 12) if mois == 1 else (annee, mois - 1)
    suiv = (annee + 1, 1) if mois == 12 else (annee, mois + 1)
    return render_template_string(
        PAGE,
        calendrier=grille(annee, mois, par_jour),
        jours=[j.capitalize() for j in JOURS],
        titre="%s %d" % (MOIS[mois - 1].capitalize(), annee),
        mois_court=MOIS[mois - 1][:4],
        liste=liste,
        prec="%04d-%02d" % prec,
        suiv="%04d-%02d" % suiv,
        courant="%04d-%02d" % (annee, mois),
        auj=auj.isoformat(),
        erreur=request.args.get("erreur", ""),
    )


@app.route("/ajouter", methods=["POST"])
def ajouter():
    mois = request.form.get("m", "")
    jour = request.form.get("jour", "")
    heure = request.form.get("heure", "").strip()
    titre = request.form.get("titre", "").strip()
    try:
        date.fromisoformat(jour)
    except ValueError:
        return redirect(url_for("accueil", m=mois, erreur="Date invalide."))
    if not titre:
        return redirect(url_for("accueil", m=mois, erreur="Le titre est vide."))
    if heure:
        try:
            datetime.strptime(heure, "%H:%M")
        except ValueError:
            heure = ""
    with connexion() as conn:
        conn.execute(
            "INSERT INTO evenements (jour, heure, titre) VALUES (?, ?, ?)",
            (jour, heure, titre),
        )
    return redirect(url_for("accueil", m=mois))


@app.route("/supprimer/<int:identifiant>", methods=["POST"])
def supprimer(identifiant):
    with connexion() as conn:
        conn.execute("DELETE FROM evenements WHERE id = ?", (identifiant,))
    return redirect(url_for("accueil", m=request.form.get("m", "")))


initialiser()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
