#!/bin/bash
cd "$(dirname "$0")"

# Activate Python venv
source venv/bin/activate

# Build frontend bundle if needed
if [ ! -f frontend/bundle.js ]; then
    echo "Building frontend bundle..."
    cd frontend && pnpm exec esbuild entry.js --bundle --format=iife --outfile=bundle.js --external:live2dcubismcore 2>&1
    cd ..
fi

echo "Starting Live2D VTuber Prototype..."
echo "Open http://localhost:5000 in your browser"
python3 backend/app.py
