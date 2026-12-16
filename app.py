import json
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
JOURSLONG = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def maintenant_mtl():
    """Heure locale de Montreal, sans dependance externe."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/Montreal")).replace(tzinfo=None)
    except Exception:
        from datetime import timedelta
        return datetime.utcnow() - timedelta(hours=5)


def debut_match(m):
    heure = m.get("heure") or "23:59"
    try:
        return datetime.strptime("%s %s" % (m["jour"], heure), "%Y-%m-%d %H:%M")
    except ValueError:
        return None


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
        # Nettoyage : on retire de la base les matchs des Canadiens deja commences.
        conn.execute(
            "DELETE FROM evenements WHERE titre LIKE '%\U0001F3D2%' "
            "AND (jour || ' ' || CASE WHEN heure = '' THEN '23:59' ELSE heure END) <= ?",
            (maintenant_mtl().strftime("%Y-%m-%d %H:%M"),),
        )


def evenements_du_mois(annee, mois):
    prefixe = "%04d-%02d-" % (annee, mois)
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT id, jour, heure, titre FROM evenements WHERE jour LIKE ? "
            "ORDER BY jour, heure", (prefixe + "%",)
        ).fetchall()
    maintenant = maintenant_mtl()
    par_jour = {}
    for ligne in lignes:
        # Les matchs des Canadiens deja commences ne s'affichent plus.
        if "\U0001F3D2" in ligne["titre"]:
            debut = debut_match({"jour": ligne["jour"], "heure": ligne["heure"]})
            if debut is not None and debut <= maintenant:
                continue
        par_jour.setdefault(int(ligne["jour"][-2:]), []).append(ligne)
    return par_jour


def matchs_fixes():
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
    maintenant = maintenant_mtl()
    gardes = []
    for m in matchs:
        d = debut_match(m)
        if d is None or d > maintenant:
            gardes.append(m)
    return gardes


LOGO = (
    '<i class="logo"><svg viewBox="0 0 20 20" width="13" height="13">'
    '<circle cx="10" cy="10" r="9.1" fill="#ffffff" stroke="#003087" stroke-width="0.9"/>'
    '<path d="M14.1 6.3a4.9 4.9 0 1 0 0 7.4" fill="none" stroke="#af1e2d" stroke-width="2.1" stroke-linecap="round"/>'
    '<rect x="8.3" y="8.4" width="0.95" height="3.2" fill="#af1e2d"/>'
    '<rect x="10.75" y="8.4" width="0.95" height="3.2" fill="#af1e2d"/>'
    '<rect x="8.3" y="9.5" width="3.4" height="1" fill="#af1e2d"/>'
    '</svg></i>'
)

def grille(annee, mois, par_jour, jours_match):
    import calendar
    semaines = calendar.Calendar(firstweekday=0).monthdayscalendar(annee, mois)
    auj = date.today()
    html = []
    for semaine in semaines:
        html.append("<tr>")
        for jour in semaine:
            if jour == 0:
                html.append('<td class="vide"></td>')
                continue
            d = date(annee, mois, jour)
            classes = ["jour"]
            if d == auj:
                classes.append("auj")
            if jour in par_jour:
                classes.append("occupe")
            extra = LOGO if jour in jours_match else ""
            html.append('<td class="%s" data-j="%s" onclick="choisir(\'%s\', this)">'
                        '<span>%d</span>%s</td>' % (" ".join(classes), d.isoformat(),
                                                    d.isoformat(), jour, extra))
        html.append("</tr>")
    return "".join(html)


PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Calendrier</title>
<style>
  *{box-sizing:border-box}
  body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;
       background:#6e7681;color:#ffffff;padding:16px}
  .boite{max-width:520px;margin:0 auto}
  h1{font-size:20px;text-align:center;margin:8px 0 16px}
  .nav{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
  .nav a{color:#ffffff;background:#0b0d10;text-decoration:none;padding:6px 12px;border:1px solid #2a333f;border-radius:8px}
  table{width:100%;border-collapse:separate;border-spacing:4px;table-layout:fixed}
  th{font-size:11px;color:#ffffff;font-weight:600;padding:6px 0}
  td{height:44px;text-align:center;font-size:15px;position:relative}
  .logo{position:absolute;top:3px;right:3px;line-height:0;z-index:1}
  td.jour{cursor:pointer;background:#0b0d10;color:#ffffff;border-radius:8px;border:1px solid #222a34}
  td.jour span{display:inline-block;width:32px;height:32px;line-height:32px;border-radius:16px;color:#ffffff}
  td.auj span{background:#2f81f7;color:#fff;font-weight:600}
  td.occupe span::after{content:"•";display:block;font-size:10px;line-height:4px;color:#58a6ff}
  td.sel span{outline:2px solid #58a6ff}
  form{display:grid;gap:8px;margin:18px 0 10px}
  input,button{width:100%;padding:11px;border-radius:10px;border:1px solid #2a333f;
               background:#0b0d10;color:#ffffff;font-size:15px}
  button{background:#2f81f7;border:0;font-weight:600;color:#fff}
  #detail{margin-top:14px;background:#0b0d10;border:1px solid #222a34;border-radius:12px;padding:12px;color:#ffffff}
  #detail h2{font-size:15px;margin:0 0 8px;color:#e6edf3;font-weight:600}
  ul{list-style:none;padding:0;margin:0}
  li{display:flex;justify-content:space-between;align-items:center;gap:8px;
     padding:10px 0;border-bottom:1px solid #222a34;font-size:14px}
  li:last-child{border-bottom:0}
  li form{margin:0;width:auto}
  li button{background:#243040;color:#ff8f8f;width:32px;height:32px;padding:0;font-size:16px}
  .ev{flex:1}
  .ev1{font-size:14px;color:#ffffff}
  .ev2{font-size:12px;color:#d0d7de;margin-top:3px}
  .cd{font-size:12px;color:#58a6ff;font-weight:600;margin-top:4px}
  .vide{color:#d0d7de;font-size:14px;margin:4px 0}
  .compte{background:#0b0d10;border:1px solid #222a34;border-radius:12px;padding:10px 12px;margin:0 0 12px;font-size:13px;color:#e6edf3;text-align:center;line-height:1.4}
  .compte b{color:#fff;font-size:15px;display:block;margin-top:3px}
  .compte .reste{color:#58a6ff;font-weight:600}
  .erreur{color:#ff8f8f;font-size:14px}
  .aujn{text-align:center;margin:0 0 10px}
  .aujn a{display:inline-block;padding:6px 14px;border-radius:999px;background:#0b0d10;border:1px solid #2a333f;color:#ffffff;text-decoration:none;font-size:13px}
  .aujn a:active{background:#2f81f7;border-color:#2f81f7}
</style></head><body data-auj="{{ auj }}"><div class="boite">
<h1>Calendrier</h1>
<div id="compte" class="compte" style="display:none"></div>
<div class="nav">
  <a href="/?m={{ prec }}">‹</a>
  <strong>{{ titre }}</strong>
  <a href="/?m={{ suiv }}">›</a>
</div>
<div class="aujn"><a href="/?m={{ mois_auj }}">Aujourd'hui</a></div>
<table><tr>{% for j in jours %}<th>{{ j }}</th>{% endfor %}</tr>
{{ calendrier|safe }}</table>
<div id="detail"></div>

{% if erreur %}<p class="erreur">{{ erreur }}</p>{% endif %}
<form method="post" action="/ajouter">
  <input type="hidden" name="m" value="{{ courant }}">
  <input type="date" name="jour" value="{{ auj }}" required>
  <input type="time" name="heure">
  <input type="text" name="titre" placeholder="Titre de l'événement" required maxlength="120">
  <button type="submit">Ajouter</button>
</form>
</div>
<script>
var DONNEES = {{ donnees|safe }};
var COURANT = "{{ courant }}";
var AUJ = "{{ auj }}";
function choisir(jour, el) {
  var cases = document.querySelectorAll("td.jour");
  for (var i = 0; i < cases.length; i++) { cases[i].classList.remove("sel"); }
  if (el) { el.classList.add("sel"); }
  var liste = DONNEES[jour] || [];
  var d = new Date(jour + "T12:00:00");
  var noms = ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"];
  var mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
              "août", "septembre", "octobre", "novembre", "décembre"];
  var entete = noms[d.getDay()] + " " + d.getDate() + " " + mois[d.getMonth()];
  var html = "<h2>" + entete + "</h2>";
  if (!liste.length) {
    html += '<p class="vide">Aucun événement ce jour-là.</p>';
  } else {
    html += "<ul>";
    for (var j = 0; j < liste.length; j++) {
      var e = liste[j];
      var heure = e.h ? e.h.replace(":", " h ") + " · " : "";
      var bouton = "";
      if (e.id) {
        bouton = '<form method="post" action="/supprimer/' + e.id + '">' +
                 '<input type="hidden" name="m" value="' + COURANT + '">' +
                 '<button type="submit" title="Supprimer">×</button></form>';
      }
      var parties = e.t.split(" — ");
      var principal = parties[0];
      var chaine = parties[1] ? '<div class="ev2">📺 ' + parties[1] + "</div>" : "";
      var compte = e.d ? '<div class="cd" data-d="' + e.d + '"></div>' : "";
      html += '<li><div class="ev"><div class="ev1">' + heure + principal + "</div>" + chaine + compte + "</div>" + bouton + "</li>";
    }
    html += "</ul>";
  }
  document.getElementById("detail").innerHTML = html;
  majComptes();
}
function majComptes(){
  var els = document.querySelectorAll(".cd");
  for (var i = 0; i < els.length; i++) {
    var d = els[i].getAttribute("data-d");
    if (!d) { continue; }
    var r = mtlMs(d) - Date.now();
    if (r <= 0) { els[i].textContent = "⏳ match commencé"; continue; }
    var s = Math.floor(r / 1000);
    var j = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), mi = Math.floor((s % 3600) / 60), se = s % 60;
    var m = [];
    if (j > 0) { m.push(j + " j"); }
    m.push(h + " h"); m.push(mi + " min"); m.push(se + " s");
    els[i].textContent = "⏳ dans " + m.join(" ");
  }
}
setInterval(majComptes, 1000);
window.addEventListener("load", function () {
  var auj = document.body.getAttribute("data-auj");
  var cle = DONNEES[auj] ? auj : null;
  if (!cle) {
    var cles = Object.keys(DONNEES).sort();
    if (cles.length) { cle = cles[0]; }
  }
  if (cle) {
    var cible = document.querySelector('td.jour[data-j="' + cle + '"]');
    choisir(cle, cible);
  } else { choisir(auj, null); }
});

var PROCHAIN = {{ prochain|safe }};
function mtlMs(s){
  var d=s.split("T")[0], hh=s.split("T")[1];
  var Y=+d.split("-")[0], M=+d.split("-")[1], D=+d.split("-")[2];
  var H=+hh.split(":")[0], MI=+hh.split(":")[1];
  var cible=Date.UTC(Y,M-1,D,H,MI);
  for(var k=0;k<3;k++){
    var f=new Intl.DateTimeFormat("en-US",{timeZone:"America/Montreal",hour12:false,year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit"}).formatToParts(new Date(cible));
    var o={}; for(var i=0;i<f.length;i++){o[f[i].type]=f[i].value;}
    var vu=Date.UTC(+o.year,+o.month-1,+o.day,(+o.hour)%24,+o.minute);
    cible += Date.UTC(Y,M-1,D,H,MI)-vu;
  }
  return cible;
}
function dessineCompte(){
  var boite=document.getElementById("compte");
  if(!PROCHAIN){return;}
  var reste=mtlMs(PROCHAIN.d)-Date.now();
  if(reste<0){reste=0;}
  var s=Math.floor(reste/1000);
  var j=Math.floor(s/86400), h=Math.floor((s%86400)/3600), mi=Math.floor((s%3600)/60), se=s%60;
  var morceaux=[];
  if(j>0){morceaux.push(j+" j");}
  morceaux.push(h+" h"); morceaux.push(mi+" min"); morceaux.push(se+" s");
  boite.style.display="block";
  boite.innerHTML="Prochain match · "+PROCHAIN.quand+"<b>"+PROCHAIN.titre+"</b><span class='reste'>dans "+morceaux.join(" ")+"</span>";
}
dessineCompte();
setInterval(dessineCompte, 1000);
(function(){
  var cases = document.querySelectorAll("td.jour");
  for (var i = 0; i < cases.length; i++) {
    if (cases[i].getAttribute("data-j") === AUJ) { choisir(AUJ, cases[i]); return; }
  }
})();
</script>
</body></html>"""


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
    jours_match = set()
    for m in matchs_fixes():
        if not m["jour"].startswith(prefixe):
            continue
        jours_match.add(int(m["jour"][-2:]))
        par_jour.setdefault(int(m["jour"][-2:]), []).append(m)
    donnees = {}
    for evts in par_jour.values():
        for e in evts:
            donnees.setdefault(e["jour"], []).append(
                {"h": e["heure"], "t": e["titre"], "id": e["id"],
                 "d": (e["jour"] + "T" + e["heure"]) if e["heure"] else ""})
    for cle in donnees:
        donnees[cle].sort(key=lambda x: (x["h"] or "99:99", x["t"]))
    tous = matchs_fixes()
    futurs = [m for m in tous if m["jour"] >= auj.isoformat()]
    futurs.sort(key=lambda m: (m["jour"], m["heure"] or "99:99"))
    prochain = None
    if futurs:
        m0 = futurs[0]
        titre = m0["titre"].split(" — ")[0].replace("🏒 ", "")
        d0 = date.fromisoformat(m0["jour"])
        hh0 = (m0["heure"] or "00:00").replace(":", " h ")
        quand = "%s %d %s à %s" % (JOURSLONG[d0.weekday()], d0.day, MOIS[d0.month - 1], hh0)
        prochain = {"quand": quand, "d": m0["jour"] + "T" + (m0["heure"] or "00:00"),
                    "jour": m0["jour"], "heure": m0["heure"], "titre": titre}

    prec = (annee - 1, 12) if mois == 1 else (annee, mois - 1)
    suiv = (annee + 1, 1) if mois == 12 else (annee, mois + 1)
    return render_template_string(
        PAGE,
        calendrier=grille(annee, mois, par_jour, jours_match),
        jours=[j.capitalize() for j in JOURS],
        titre="%s %d" % (MOIS[mois - 1].capitalize(), annee),
        donnees=json.dumps(donnees, ensure_ascii=False),
        prec="%04d-%02d" % prec,
        suiv="%04d-%02d" % suiv,
        courant="%04d-%02d" % (annee, mois),
        auj=auj.isoformat(),
        erreur=request.args.get("erreur", ""),
        prochain=json.dumps(prochain, ensure_ascii=False),
        mois_auj="%04d-%02d" % (auj.year, auj.month),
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
