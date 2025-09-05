#!/bin/bash

# Document Retriever API Client Installation Script
# This script installs the API client package

set -e

echo "Document Retriever API Client - Installation"
echo "============================================"

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is required but not installed."
    exit 1
fi

# Check Python version
PYTHON_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
REQUIRED_VERSION="3.8"

if [ "$(printf '%s\n' "$REQUIRED_VERSION" "$PYTHON_VERSION" | sort -V | head -n1)" != "$REQUIRED_VERSION" ]; then
    echo "Error: Python $REQUIRED_VERSION or higher is required. Found: $PYTHON_VERSION"
    exit 1
fi

echo "Python version: $PYTHON_VERSION"

# Check if pip is available
if ! command -v pip3 &> /dev/null; then
    echo "Error: pip3 is required but not installed."
    exit 1
fi

echo "Installing Document Retriever API Client..."

# Install the package
if [ "$1" = "--dev" ]; then
    echo "Installing with development dependencies..."
    pip3 install -e ".[dev]"
else
    echo "Installing package..."
    pip3 install -e .
fi

echo ""
echo "Installation completed successfully!"
echo ""
echo "You can now use the client in your Python code:"
echo ""
echo "  from document_retriever_client import DocumentRetrieverClient"
echo ""
echo "  client = DocumentRetrieverClient("
echo "      base_url='http://localhost:8000',"
echo "      username='your_username',"
echo "      password='your_password'"
echo "  )"
echo ""
echo "For more information, see the README.md file."
