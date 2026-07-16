#!/bin/bash

echo "=== Configurare Mediu Python 3 (OpenAI) ==="
# Creăm un virtual environment pentru Python 3 izolat în folderul proiectului
if [ ! -d "venv3" ]; then
    echo "[+] Creare virtualenv pentru Python 3 (venv3)..."
    python3 -m venv venv3
fi

echo "[+] Activare venv3 și instalare dependențe..."
source venv3/bin/activate
pip install --upgrade pip
pip install -r requirements.py3.txt

echo "[+] Rulare dispatcher.py (Modulul ChatGPT)..."
python dispatcher.py
