#!/bin/bash
set -e
cd "$(dirname "$0")"

# Activate Python venv
source venv/bin/activate

# Rebuild frontend if entry.js changed since last build
if [ frontend/entry.js -nt frontend/bundle.js ]; then
    echo "Building frontend bundle..."
    (cd frontend && pnpm exec esbuild entry.js --bundle --format=iife --outfile=bundle.js --external:live2dcubismcore)
fi

echo "Starting Live2D VTuber..."
echo "Open http://localhost:5000 in your browser"
python3 backend/app.py
