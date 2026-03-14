#!/bin/bash
echo "Installing dependencies..."
pip install flask flask-cors
echo ""
echo "Starting CCS Backend Server..."
python app.py
