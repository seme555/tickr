#!/bin/bash
# Install Evizent Core Installation

set -e

# Run this as root
if [ "$(id -u)" -ne 0 ]; then
  echo "❌ Please run as root or with sudo"
  exit 1
fi

# Sets up an "evizent" user
if ! id -u evizent >/dev/null 2>&1; then
  echo "👤 Creating user 'evizent'..."
  useradd evizent
fi

# Downloads and installs uv -- https://docs.astral.sh/uv/getting-started/installation/
echo "⬇️ Installing 'uv' as evizent user..."
sudo -u evizent curl -LsSf https://astral.sh/uv/install.sh | sudo -u evizent sh

# Generate a new SSH key if it doesn't exist
if [ ! -f /home/evizent/.ssh/id_ed25519 ]; then
  echo "🔐 Generating SSH key for 'evizent'..."
  sudo -u evizent ssh-keygen -t ed25519 -C "evizent@example.com"
fi

# Instructs how to continue
cat <<EOF

✅ Setup complete!


### Now, please set up a **GitHub deploy key** ###

1. Visit: https://github.com/Evizent/evizent-core/settings/keys/new
2. Enter a title for the key, e.g., "Evizent Core".
3. Copy and paste the following **public key**:
   $(cat /home/evizent/.ssh/id_ed25519.pub)
4. Make sure to check **"Allow write access"**
5. Click on **"Add key"**.
6. Then run the "update.sh" script to finish the deployment process.

EOF