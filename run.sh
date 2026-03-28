#!/bin/bash
cd /Users/maravalaurelien/carnet-erreurs
trap 'pkill -f app.py' EXIT
python3 app.py
