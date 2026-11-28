#!/bin/bash
set -e

# Change to project root directory
cd "$(dirname "$0")/frontend"

echo "✨ Starting KnowCode Next.js Frontend on http://localhost:3000..."
echo "---------------------------------------------------------"
exec npm run dev
