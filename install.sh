#!/usr/bin/env bash
# Run on a fresh Debian 12 GCE VM, as the normal user (not root):  bash install.sh
set -euo pipefail
TZ_NAME="${TZ_NAME:-America/Chicago}"   # the daily run fires at 8am in this timezone (Texas = Central)
REPO="$(cd "$(dirname "$0")" && pwd)"
DATA="$HOME/job-hunter-data"

# Free-tier e2-micro has 1 GB RAM; Chromium + Claude Code need swap to not get killed.
if [ ! -f /swapfile ] && [ "$(awk '/MemTotal/{print $2}' /proc/meminfo)" -lt 2000000 ]; then
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
fi

sudo timedatectl set-timezone "$TZ_NAME"
sudo apt-get update
sudo apt-get install -y curl git tmux python3 chromium fonts-liberation cron
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt-get install -y nodejs

curl -fsSL https://claude.ai/install.sh | bash
export PATH="$HOME/.local/bin:$PATH"
grep -q '.local/bin' ~/.bashrc || echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
CLAUDE="$(command -v claude)"

mkdir -p "$HOME/.claude/skills" "$DATA/queue"
ln -sfn "$REPO/skills/job-hunter" "$HOME/.claude/skills/job-hunter"
[ -f "$DATA/applied.json" ] || echo '{}' > "$DATA/applied.json"

# Browser the assistant uses to search Dynamite and fill applications (headless, apt chromium).
# Saved profile dir = site sign-ins (Dynamite) survive between runs.
"$CLAUDE" mcp add --transport stdio --scope user playwright -- \
  npx -y @playwright/mcp@latest --headless --executable-path /usr/bin/chromium --user-data-dir "$DATA/browser-profile"

# Daily 8am run: find + filter + tailor resumes, and apply if she turned auto_apply on in setup.
# Remote Control server comes back after a reboot.
( crontab -l 2>/dev/null | grep -v job-hunter || true ; cat <<EOF
PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin
0 8 * * * cd $DATA && $CLAUDE -p "/job-hunter run" --permission-mode dontAsk --allowedTools "Read,Write,Edit,Glob,WebFetch,Bash(python3 *),Bash(chromium *),Bash(mkdir *),Bash(date *),mcp__playwright" >> $DATA/run.log 2>&1 # job-hunter
*/5 * * * * tmux has-session -t rc 2>/dev/null || tmux new -d -s rc "cd $DATA && $CLAUDE remote-control --name 'Job Hunter'" # job-hunter
EOF
) | crontab -

cat <<EOF

Installed. Two things only a person can do (need a real terminal, once):
  1. cd $DATA && claude      -> type /login, open the link on your phone, sign in, paste the code. Then /exit.
  2. cd $DATA && claude remote-control --name 'Job Hunter'
     -> answer y to "Enable Remote Control?" and "Trust this folder?". Then Ctrl+C.
Then:  tmux new -d -s rc "cd $DATA && claude remote-control --name 'Job Hunter'"
EOF
