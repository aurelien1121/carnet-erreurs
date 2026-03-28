#!/bin/bash
pip install -r requirements.txt
python3 -c "from app import app, init_db; init_db()"
