#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════
# SVANI — GitHub Setup & Push Script
# Run this once to push the project to your GitHub account
# ═══════════════════════════════════════════════════════════════════════

set -e

# ── Colours ─────────────────────────────────────────────────────────────
GREEN='\033[0;32m'
CYAN='\033[0;36m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${CYAN}"
echo "  ███████╗██╗   ██╗ █████╗ ███╗   ██╗██╗"
echo "  ██╔════╝██║   ██║██╔══██╗████╗  ██║██║"
echo "  ███████╗██║   ██║███████║██╔██╗ ██║██║"
echo "  ╚════██║╚██╗ ██╔╝██╔══██║██║╚██╗██║██║"
echo "  ███████║ ╚████╔╝ ██║  ██║██║ ╚████║██║"
echo "  ╚══════╝  ╚═══╝  ╚═╝  ╚═╝╚═╝  ╚═══╝╚═╝"
echo -e "${NC}"
echo -e "${GREEN}Swarajya-Vani — Karnataka 1092 AI Helpline${NC}"
echo -e "${YELLOW}AI for Bharat 2026 | PAN IIT × Karnataka Government${NC}"
echo ""

# ── Get GitHub credentials ───────────────────────────────────────────────
read -p "Enter your GitHub username: " GITHUB_USER
read -p "Enter your GitHub repository name [svani]: " REPO_NAME
REPO_NAME=${REPO_NAME:-svani}

read -p "Make repository public? [Y/n]: " IS_PUBLIC
IS_PUBLIC=${IS_PUBLIC:-Y}
VISIBILITY="public"
if [[ $IS_PUBLIC =~ ^[Nn]$ ]]; then
    VISIBILITY="private"
fi

echo ""
echo -e "${CYAN}Setting up Git repository...${NC}"

# ── Init git if not already ──────────────────────────────────────────────
cd "$(dirname "$0")/.."

if [ ! -d ".git" ]; then
    git init
    echo -e "${GREEN}✓ Git initialized${NC}"
fi

# ── Configure git ────────────────────────────────────────────────────────
git config user.name "$GITHUB_USER"
read -p "Enter your Git email: " GIT_EMAIL
git config user.email "$GIT_EMAIL"

# ── Create .gitignore ────────────────────────────────────────────────────
cat > .gitignore << 'EOF'
# Python
__pycache__/
*.py[cod]
*.pyo
.env
*.db
*.sqlite3
venv/
.venv/
dist/
build/
*.egg-info/

# Node
node_modules/
dist/
.DS_Store

# Docker
*.log

# ML models (large files — download on first run)
*.pt
*.bin
*.ckpt
models/

# Secrets
.env
*.pem
*.key
EOF

echo -e "${GREEN}✓ .gitignore created${NC}"

# ── Stage all files ──────────────────────────────────────────────────────
git add -A
git commit -m "🎙️ feat: SVANI v1.0 — Sovereign Voice Assistant for Karnataka 1092 Helpline

AI for Bharat 2026 Hackathon | PAN IIT × Karnataka Government

Features:
- Tri-stream parallel pipeline (ASR + Acoustic AI + Digital Twin GIS)
- Verification Loop: AI restates understanding, citizen confirms/corrects
- Dialect-aware NLU (Dharwad, Mangaluru, North Karnataka, Bangalore Urban)  
- Acoustic Intelligence: prosody + environmental fingerprinting
- Human-in-the-Loop HITL agent dashboard (React)
- Citizen voice portal with browser Speech API
- Bhasha Daan dialect contribution pipeline
- 100% open source: Whisper ASR + Ollama LLM + gTTS
- Docker Compose full-stack deployment

Stack: FastAPI · Whisper · Ollama/Llama3.2 · React · Redis · SQLite"

echo -e "${GREEN}✓ Initial commit done${NC}"

# ── Create GitHub repo using gh CLI if available ─────────────────────────
echo ""
echo -e "${CYAN}Creating GitHub repository...${NC}"

if command -v gh &> /dev/null; then
    gh repo create "$REPO_NAME" --$VISIBILITY \
        --description "🎙️ SVANI — AI-powered voice assistant for Karnataka 1092 Helpline | AI for Bharat 2026" \
        --source=. --remote=origin --push
    echo -e "${GREEN}✓ Repository created and pushed via GitHub CLI!${NC}"
else
    # Manual instructions
    echo -e "${YELLOW}GitHub CLI (gh) not found. Follow these steps:${NC}"
    echo ""
    echo "1. Go to https://github.com/new"
    echo "   Name:        $REPO_NAME"
    echo "   Description: 🎙️ SVANI — AI-powered voice assistant for Karnataka 1092 Helpline | AI for Bharat 2026"
    echo "   Visibility:  $VISIBILITY"
    echo "   ⚠️  Do NOT initialize with README (we already have one)"
    echo ""
    echo "2. Then run:"
    echo -e "${CYAN}   git remote add origin https://github.com/${GITHUB_USER}/${REPO_NAME}.git"
    echo -e "   git branch -M main"
    echo -e "   git push -u origin main${NC}"
    echo ""

    # Auto-add remote
    git remote add origin "https://github.com/${GITHUB_USER}/${REPO_NAME}.git" 2>/dev/null || \
        git remote set-url origin "https://github.com/${GITHUB_USER}/${REPO_NAME}.git"
    git branch -M main

    read -p "Press ENTER after creating the GitHub repo to push..."
    git push -u origin main
    echo -e "${GREEN}✓ Pushed to GitHub!${NC}"
fi

echo ""
echo -e "${GREEN}═══════════════════════════════════════════════${NC}"
echo -e "${GREEN}  🎉 SVANI is live on GitHub!${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════${NC}"
echo ""
echo -e "  📦 Repo:       ${CYAN}https://github.com/${GITHUB_USER}/${REPO_NAME}${NC}"
echo ""
echo -e "${YELLOW}Next steps:${NC}"
echo "  1. Star your repo ⭐"
echo "  2. Enable GitHub Pages for docs if needed"
echo "  3. Add repo link to hackathon submission"
echo ""
echo -e "${CYAN}To run locally:${NC}"
echo "  docker-compose up --build"
echo ""
echo -e "  🌐 Citizen Portal:  http://localhost:3000"
echo -e "  📊 Agent Dashboard: http://localhost:3001"
echo -e "  📡 API Docs:        http://localhost:8000/docs"
