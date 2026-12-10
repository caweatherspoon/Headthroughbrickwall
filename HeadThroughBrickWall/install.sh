#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"

echo "=========================================="
echo "  HEAD THROUGH A BRICK WALL (9thdaysoftware)"
echo "=========================================="

if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed. Please install Python 3.10+ first."
    exit 1
fi

if [ ! -d ".venv" ]; then
    echo "-> Creating virtual environment (.venv)..."
    python3 -m venv .venv
fi

echo "-> Activating virtual environment and installing dependencies..."
source .venv/bin/activate
python3 -m pip install --upgrade pip -q
pip install pygame-ce numpy -q

cat << 'EOF' > play.command
#!/usr/bin/env bash
cd "$(dirname "$0")"
source .venv/bin/activate
python3 main.py
EOF
chmod +x play.command

echo "-> Setup complete! Launching cartridge..."
python3 main.py
