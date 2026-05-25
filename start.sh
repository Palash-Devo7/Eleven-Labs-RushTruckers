#!/bin/bash
# ============================================================
#  Rush Truckers Voice AI -- SQL Solution Startup (Mac/Linux)
#  Run from the project root:
#      cd "Voice Ai with huge database"
#      bash start.sh
# ============================================================

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo ""
echo "========================================"
echo "  Rush Truckers Voice AI -- SQL Startup "
echo "========================================"
echo ""

# Step 1: Install dependencies
echo "[1/4] Installing dependencies..."
pip install -r requirements.txt --quiet
echo "      Done."

# Step 2: Start ngrok in a new terminal tab
echo "[2/4] Starting ngrok tunnel..."
osascript -e 'tell application "Terminal" to do script "ngrok http 8000"' 2>/dev/null \
  || (open -a Terminal . && ngrok http 8000 &)
echo "      ngrok window opened."
echo ""
echo "  >> Copy the HTTPS URL from the ngrok window (e.g. https://xxxx.ngrok-free.app)"
echo ""
read -p "  Paste your ngrok HTTPS URL here: " ngrokUrl
ngrokUrl="${ngrokUrl%/}"  # strip trailing slash

if [[ "$ngrokUrl" != https://* ]]; then
  echo "ERROR: URL must start with https://"
  exit 1
fi

# Update BACKEND_URL in .env
ENV_PATH="$SCRIPT_DIR/.env"
if [[ -f "$ENV_PATH" ]]; then
  sed -i.bak "s|^BACKEND_URL=.*|BACKEND_URL=$ngrokUrl|" "$ENV_PATH"
  rm -f "$ENV_PATH.bak"
  echo "      .env updated: $ngrokUrl"
else
  echo "ERROR: .env file not found at $ENV_PATH"
  exit 1
fi

# Step 3: Start FastAPI server in a new terminal tab
echo "[3/4] Starting FastAPI server on port 8000..."
osascript -e "tell application \"Terminal\" to do script \"cd '$SCRIPT_DIR' && python -m uvicorn main:app --reload --port 8000\"" 2>/dev/null \
  || python -m uvicorn main:app --reload --port 8000 &
echo "      Server window opened. Waiting 4 seconds..."
sleep 4

# Step 4: Update live VAPI assistant with new ngrok URL
echo "[4/4] Updating VAPI assistant webhook URL..."
python vapi_setup.py --update

# Done
echo ""
echo "========================================"
echo "  ALL SYSTEMS GO"
echo "========================================"
echo ""
echo "  Backend : http://localhost:8000"
echo "  Health  : $ngrokUrl/health"
echo "  Leads   : $ngrokUrl/leads"
echo "  Phone   : +1 762 372 6466"
echo ""
echo "  Call the number above to test the voice AI."
echo ""
