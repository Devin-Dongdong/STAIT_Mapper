#!/bin/bash
cd "$(dirname "$0")"
source .env
source .venv/bin/activate
python stait/structures/World.py
