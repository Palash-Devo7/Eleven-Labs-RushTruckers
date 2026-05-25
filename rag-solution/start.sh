#!/bin/bash
# ============================================================
#  Rush Truckers Voice AI -- RAG Solution Startup (Mac/Linux)
#  Run from the rag-solution directory:
#      cd "Voice Ai with huge database/rag-solution"
#      bash start.sh
# ============================================================

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo ""
echo "========================================"
echo "  Rush Truckers Voice AI -- RAG Startup "
echo "========================================"
echo ""

# Step 1: Install dependencies
echo "[1/5] Installing dependencies..."
pip install -r requirements.txt --quiet
echo "      Done."

# Step 2: Build vector index if not already done
if [[ -d "$SCRIPT_DIR/chroma_db" ]]; then
  echo "[2/5] ChromaDB index already exists -- skipping ingest."
else
  echo "[2/5] Building ChromaDB vector index (takes ~2 minutes)..."
  python ingest.py
  echo "      Index built."
fi

# Step 3: Start ngrok in a new terminal tab
echo "[3/5] Starting ngrok tunnel..."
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

# Step 4: Start FastAPI server in a new terminal tab
echo "[4/5] Starting FastAPI server on port 8000..."
osascript -e "tell application \"Terminal\" to do script \"cd '$SCRIPT_DIR' && python -m uvicorn main:app --reload --port 8000\"" 2>/dev/null \
  || python -m uvicorn main:app --reload --port 8000 &
echo "      Server window opened. Waiting 4 seconds..."
sleep 4

# Step 5: Create or update VAPI assistant
echo "[5/5] Configuring VAPI assistant..."
ASSISTANT_FILE="$SCRIPT_DIR/assistant_id.txt"
if [[ -f "$ASSISTANT_FILE" ]]; then
  existingId=$(cat "$ASSISTANT_FILE" | tr -d '[:space:]')
  echo "      Found existing assistant: $existingId"
  echo "      Updating prompt and webhook URL..."
  python vapi_setup.py --update
else
  echo "      No assistant found -- creating new one..."
  python vapi_setup.py
fi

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
