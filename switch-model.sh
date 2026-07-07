#!/bin/bash
cd "$(dirname "$0")"

CONFIG="config.json"

# Scan available models
declare -a MODEL_NAMES
echo "Available models:"
i=0
while IFS= read -r line; do
    name="${line#models/}"
    name="${name%/*}"
    MODEL_NAMES[$i]="$name"
    echo "  $((i+1)). $name"
    i=$((i+1))
done < <(find models/ -name "*.model3.json" | sort)

if [ ${#MODEL_NAMES[@]} -eq 0 ]; then
    echo "No models found in models/"
    exit 1
fi

if [ $# -eq 0 ]; then
    echo ""
    read -p "Select model (1-${#MODEL_NAMES[@]}): " selection
    if ! [[ "$selection" =~ ^[0-9]+$ ]] || [ "$selection" -lt 1 ] || [ "$selection" -gt ${#MODEL_NAMES[@]} ]; then
        echo "Invalid selection"
        exit 1
    fi
    MODEL="${MODEL_NAMES[$((selection-1))]}"
else
    MODEL="$1"
    found=0
    for m in "${MODEL_NAMES[@]}"; do
        [ "$m" = "$MODEL" ] && { found=1; break; }
    done
    if [ $found -eq 0 ]; then
        echo "Model '$MODEL' not found. Available: ${MODEL_NAMES[*]}"
        exit 1
    fi
fi

# Find the model3.json path
MODEL_FILE=$(find "models/$MODEL" -name "*.model3.json" | head -1)
if [ -z "$MODEL_FILE" ]; then
    echo "No .model3.json found for '$MODEL'"
    exit 1
fi

REL_PATH="${MODEL_FILE#models/}"
echo "{\"model\": \"$REL_PATH\"}" > "$CONFIG"
echo "Switched to model: $MODEL ($REL_PATH)"

RUNNING=$(lsof -ti:5000 2>/dev/null)
if [ -z "$RUNNING" ]; then
    echo "Server not running. Start with: ./run.sh"
    exit 0
fi

echo "Server is running."
read -p "Restart server? (y/n): " restart
if [ "$restart" = "y" ] || [ "$restart" = "Y" ]; then
    kill "$RUNNING" 2>/dev/null
    sleep 1
    source venv/bin/activate
    python3 backend/app.py &
    sleep 2
    echo "Server restarted at http://localhost:5000"
else
    echo "Refresh the browser to load the new model"
fi
