#!/bin/bash
cd "$(dirname "$0")"

# Installe Flask si besoin
if ! python3 -c "import flask" 2>/dev/null; then
  echo "Installation de Flask..."
  pip3 install flask --quiet
fi

echo "Lancement du Carnet d'Erreurs..."
echo "Ouvre http://127.0.0.1:5000 dans ton navigateur"
python3 app.py
