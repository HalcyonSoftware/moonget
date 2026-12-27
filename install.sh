#!/usr/bin/env bash
set -Eeuo pipefail

REPO="HalcyonSoftware/moonget"
INSTALL_DIR="/usr/local/bin"
BACKEND_DIR="/usr/lib/moonget"
ASSET="moonget-linux-x86_64.tar.gz"

echo "=================================="
echo "       moonget 1.0 Beta"
echo "       Installer"
echo "=================================="

# Check dependencies
for cmd in curl tar install uname mktemp; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "Error: Required command '$cmd' was not found."
        exit 1
    fi
done

if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: Python 3 is required."
    exit 1
fi

# Detect architecture
ARCH="$(uname -m)"

if [[ "$ARCH" != "x86_64" ]]; then
    echo "Error: Unsupported architecture: $ARCH"
    echo "Currently supported: x86_64"
    exit 1
fi

# Select installation command
if [[ "$EUID" -eq 0 ]]; then
    SUDO=""
else
    if ! command -v sudo >/dev/null 2>&1; then
        echo "Error: sudo is required to install moonget."
        exit 1
    fi
    SUDO="sudo"
fi

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

DOWNLOAD_URL="https://github.com/${REPO}/releases/latest/download/${ASSET}"

echo
echo "[1/4] Downloading moonget..."
curl -fL --retry 3 "$DOWNLOAD_URL" -o "$TMP_DIR/moonget.tar.gz"

echo
echo "[2/4] Extracting files..."
tar -xzf "$TMP_DIR/moonget.tar.gz" -C "$TMP_DIR"

if [[ ! -f "$TMP_DIR/moonget" || ! -f "$TMP_DIR/moonget_backend.py" ]]; then
    echo "Error: Release archive has an invalid structure."
    exit 1
fi

echo
echo "[3/4] Installing files..."
$SUDO install -Dm755 "$TMP_DIR/moonget" "$INSTALL_DIR/moonget"
$SUDO install -d "$BACKEND_DIR"
$SUDO install -Dm644 "$TMP_DIR/moonget_backend.py" \
    "$BACKEND_DIR/moonget_backend.py"

echo
echo "[4/4] Verifying installation..."

if command -v moonget >/dev/null 2>&1; then
    echo
    echo "Successfully installed moonget!"
    echo
    moonget ver
else
    echo "Installation finished, but moonget is not in PATH."
    echo "Check that $INSTALL_DIR is included in your PATH."
    exit 1
fi

echo
echo "Thanks for using moonget ^w^"
