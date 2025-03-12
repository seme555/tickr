#!/bin/bash
# update.sh — deploy/update script for Evizent Core

set -euo pipefail

REPO_DIR="/home/evizent/evizent-core"
DEPLOY_USER="evizent"
REPO_URL="git@github.com:Evizent/evizent-core.git"
CRON_FILE="$REPO_DIR/deploy/crontab.txt"
ENV_FILE="$REPO_DIR/.env"

echo "🚀 Starting update process..."

# Clone repo if it doesn't exist
if [ ! -d "$REPO_DIR/.git" ]; then
  echo "📥 Cloning repo into $REPO_DIR..."
  git clone "$REPO_URL" "$REPO_DIR"
else
  echo "📁 Repo already exists, checking for local changes..."

  # Check for uncommitted changes
  CHANGES=$(git -C "$REPO_DIR" status --porcelain)
  if [ -n "$CHANGES" ]; then
    echo "❌ Local changes detected in $REPO_DIR:"
    echo "$CHANGES"
    echo "🛑 Please commit, stash, or discard changes before updating."
    exit 1
  fi

  echo "🔄 Pulling latest changes..."
  git -C "$REPO_DIR" pull --ff-only
fi

# Install crontab
if [ ! -f "$CRON_FILE" ]; then
  echo "❌ Missing crontab file at $CRON_FILE"
  exit 1
fi

echo "🕒 Installing crontab for $DEPLOY_USER..."
crontab "$CRON_FILE"

echo "✅ Update complete."

# Check for .env file
if [ ! -f "$ENV_FILE" ]; then
  echo "\n❌ Missing .env file, please create it -- $(ENV_FILE)"
fi
