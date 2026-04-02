#!/bin/bash
# Initialize the vault as a Git repository for multi-agent sync
# Usage: ./scripts/setup_vault_repo.sh <vault_path> [remote_url]
#
# This script:
# 1. Initializes a Git repository in the vault directory
# 2. Creates a .gitignore that excludes secrets
# 3. Makes an initial commit
# 4. Optionally adds a remote URL and pushes

set -e

VAULT_PATH=${1:?"Usage: $0 <vault_path> [remote_url]"}
REMOTE_URL=${2:-""}

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}============================================${NC}"
echo -e "${BLUE}  AI Employee Vault Git Setup${NC}"
echo -e "${BLUE}============================================${NC}"
echo ""
echo -e "Vault path: ${YELLOW}$VAULT_PATH${NC}"

# Change to vault directory
cd "$VAULT_PATH"

# Initialize if not already a repo
if [ -d .git ]; then
    echo -e "${YELLOW}Git repo already exists${NC}"
else
    echo -e "${GREEN}Initializing Git repository...${NC}"
    git init
    echo -e "${GREEN}Git repo initialized${NC}"
fi

# Create .gitignore
echo -e "${GREEN}Creating .gitignore...${NC}"
cat > .gitignore << 'EOF'
# Secrets — NEVER sync
.env
.env.*
*.key
*.pem
*.p12
tokens/
credentials/
whatsapp_session/

# System files
.internal/
*.lock
*.tmp
.vault_*

# OS files
.DS_Store
Thumbs.db
desktop.ini

# Large files
*.zip
*.tar.gz
*.pdf
*.docx

# Python
__pycache__/
*.pyc
.venv/
EOF

echo -e "${GREEN}.gitignore created${NC}"

# Add all files
echo -e "${GREEN}Staging files...${NC}"
git add .gitignore
git add -A

# Commit
if git diff --cached --quiet; then
    echo -e "${YELLOW}Nothing to commit${NC}"
else
    echo -e "${GREEN}Creating initial commit...${NC}"
    git commit -m "Initial vault setup"
    echo -e "${GREEN}Initial commit created${NC}"
fi

# Add remote if provided
if [ -n "$REMOTE_URL" ]; then
    echo -e "${GREEN}Adding remote: $REMOTE_URL${NC}"
    
    # Remove existing origin if present
    git remote remove origin 2>/dev/null || true
    
    # Add new origin
    git remote add origin "$REMOTE_URL"
    echo -e "${GREEN}Remote added${NC}"
    
    # Get current branch name
    BRANCH=$(git rev-parse --abbrev-ref HEAD)
    
    # Push initial commit
    echo -e "${GREEN}Pushing to remote...${NC}"
    git push -u origin "$BRANCH" || {
        echo -e "${YELLOW}Push failed. You may need to authenticate or the remote may not exist yet.${NC}"
        echo -e "${YELLOW}Try: git push -u origin $BRANCH${NC}"
    }
fi

echo ""
echo -e "${GREEN}============================================${NC}"
echo -e "${GREEN}  Vault Git Setup Complete!${NC}"
echo -e "${GREEN}============================================${NC}"
echo ""

if [ -n "$REMOTE_URL" ]; then
    echo "To enable sync in your .env file:"
    echo ""
    echo -e "  ${YELLOW}VAULT_GIT_SYNC=true${NC}"
    echo -e "  ${YELLOW}VAULT_GIT_REMOTE=$REMOTE_URL${NC}"
else
    echo "To complete setup for multi-agent sync:"
    echo ""
    echo "  1. Create a remote repository (GitHub, GitLab, etc.)"
    echo "  2. Run: $0 $VAULT_PATH <your-remote-url>"
    echo "  3. Set VAULT_GIT_SYNC=true in your .env"
fi

echo ""
echo "Current branch: $(git rev-parse --abbrev-ref HEAD)"
echo "Files tracked: $(git ls-files | wc -l)"
