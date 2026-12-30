#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="${SCRIPT_DIR}/mk2-kombat-coach"

if [[ ! -d "${PROJECT_DIR}" ]]; then
  echo "Error: Could not find ${PROJECT_DIR}."
  exit 1
fi

echo "========================================================"
echo "  MK2 Kombat Coach -> Public GitHub Publisher"
echo "========================================================"
echo ""
read -rp "1. Paste your public GitHub repo URL (e.g. https://github.com/you/mk2-kombat-coach): " REPO_URL
REPO_URL="$(echo "${REPO_URL}" | xargs)"
if [[ -z "${REPO_URL}" ]]; then
  echo "Error: GitHub URL cannot be empty."
  exit 1
fi

# Strip trailing slash and normalize HTTPS URL with .git for git push
CLEAN_WEB_URL="${REPO_URL%.git}"
CLEAN_WEB_URL="${CLEAN_WEB_URL%/}"
if [[ "${REPO_URL}" == https://* && "${REPO_URL}" != *.git ]]; then
  REMOTE_URL="${CLEAN_WEB_URL}.git"
else
  REMOTE_URL="${REPO_URL}"
fi

DEFAULT_NAME="$(git config --global user.name 2>/dev/null || true)"
DEFAULT_EMAIL="$(git config --global user.email 2>/dev/null || true)"

read -rp "2. Your GitHub display name [${DEFAULT_NAME:-Your Name}]: " GIT_NAME
GIT_NAME="${GIT_NAME:-${DEFAULT_NAME}}"

echo "   Tip: For a public repo, use your personal email or GitHub noreply email"
echo "   (e.g. 12345+username@users.noreply.github.com), NOT a corporate email."
read -rp "3. Your GitHub email [${DEFAULT_EMAIL:-you@users.noreply.github.com}]: " GIT_EMAIL
GIT_EMAIL="${GIT_EMAIL:-${DEFAULT_EMAIL}}"

if [[ -z "${GIT_NAME}" || -z "${GIT_EMAIL}" ]]; then
  echo "Error: Name and email are required to create the commit."
  exit 1
fi

cd "${PROJECT_DIR}"

# Fresh clean git repo at the exact project root
rm -rf .git
git init -b main
git config user.name "${GIT_NAME}"
git config user.email "${GIT_EMAIL}"
git add -A
git commit -m "Add MK2 Kombat Coach ADK multi-agent project"
git remote add origin "${REMOTE_URL}"

echo ""
echo "Pushing to ${REMOTE_URL} (branch: main)..."
if git push -u origin main; then
  PUSH_OK=true
else
  echo ""
  echo "Push was rejected (this usually happens if GitHub auto-created a README or LICENSE)."
  read -rp "Overwrite the initial empty/template branch on GitHub with this project? [y/N]: " CONFIRM_FORCE
  if [[ "${CONFIRM_FORCE}" =~ ^[Yy]$ ]]; then
    git push -u origin main --force
    PUSH_OK=true
  else
    PUSH_OK=false
  fi
fi

if [[ "${PUSH_OK}" == "true" ]]; then
  echo ""
  echo "========================================================"
  echo "  SUCCESS! Your root project is live on GitHub."
  echo "========================================================"
  echo ""
  echo "Next step — submit your project for evaluation:"
  echo "  1. Open: https://fde-project-evaluator-510868799189.us-central1.run.app/login"
  echo "  2. Paste this Project Git URL:"
  echo "     ${CLEAN_WEB_URL}"
  echo "  3. Click 'Evaluate Project'!"
  echo ""
else
  echo "Push cancelled. Your local git repo is ready in: ${PROJECT_DIR}"
  exit 1
fi
