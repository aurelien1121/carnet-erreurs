# Déploiement sur Render

## Étapes de déploiement

### 1. Préparer le repo
```bash
git add .
git commit -m "Préparer pour déploiement Render"
git push
```

### 2. Créer un compte Render
- Aller sur https://render.com
- S'inscrire avec GitHub

### 3. Déployer
1. Dashboard Render → "New" → "Web Service"
2. Connecter le repo GitHub
3. Configuration:
   - **Name**: `carnet-erreurs`
   - **Environment**: `Python`
   - **Build Command**: `bash render-build.sh`
   - **Start Command**: `gunicorn app:app`
   - **Plan**: `Free` (ou Starter si tu veux payer)
4. Cliquer "Create Web Service"

### 4. Créer la base de données PostgreSQL
1. Dashboard Render → "New" → "PostgreSQL"
2. Laisser les valeurs par défaut
3. Cliquer "Create Database"
4. La BD sera créée (ça prend 1-2 min)
5. Copier la valeur "Internal Database URL"

### 5. Connecter la BD à l'app
1. Aller sur le service "carnet-erreurs"
2. "Environment" dans le menu
3. Ajouter une variable d'environnement:
   - **Key**: `DATABASE_URL`
   - **Value**: Coller l'URL PostgreSQL copied above
4. Cliquer "Save"
5. L'app va redémarrer automatiquement

### 6. Vérifier
- Aller sur l'URL de l'app (style: https://carnet-erreurs.onrender.com)
- Vérifier que l'interface fonctionne
- Ajouter une erreur pour tester

## Notes

- La BD PostgreSQL sur plan gratuit Render expire après 90 jours d'inactivité
- Pour la garder active: utiliser l'app régulièrement ou cliquer "Restart Database" avant 90j
- Pour une solution permanente: upgrade le plan ou utiliser un autre hébergeur

## Migrate depuis SQLite vers PostgreSQL

Les erreurs existantes dans `carnet.db` ne seront pas automatiquement migrées. Pour les importer:

1. Exporter depuis SQLite:
```bash
sqlite3 carnet.db ".mode json" "SELECT * FROM errors;" > errors.json
sqlite3 carnet.db ".mode json" "SELECT * FROM reviews;" > reviews.json
```

2. Importer dans PostgreSQL (via un script Python ou directement)

Ou tu peux juste repartir de 0 sur le serveur.
