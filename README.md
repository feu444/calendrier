# Calendrier

**[Ouvrir l'application](https://calendrier-9ybx.onrender.com)**

Adresse : https://calendrier-9ybx.onrender.com

Petite application Flask : calendrier mensuel, ajout d'événements avec heure, suppression.
Les événements sont enregistrés dans une base SQLite (evenements.db).

## Déploiement sur Render

1. Sur Render : **New → Web Service**, choisir ce dépôt GitHub.
2. Render lit `render.yaml` : Python, `pip install -r requirements.txt`, `gunicorn app:app`.
3. Créer le service : l'adresse `https://<nom>.onrender.com` s'ouvre ensuite.

> Sur l'offre gratuite, le disque est éphémère : les événements survivent aux redémarrages normaux mais pas à un redéploiement. Pour les garder, ajouter un disque persistant (payant) monté sur `/var/data` et définir la variable `DB_PATH=/var/data/evenements.db`.
