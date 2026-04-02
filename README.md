# Remote Approver

Approve Claude Code permission requests remotely from your phone or watch via push notifications.

## Features

- **Remote approval**: Get push notifications on your phone/watch when Claude needs permission
- **Cross-platform**: Works on macOS, Windows, and Linux
- **Three actions**: Approve, Always Allow (whitelist), or Reject
- **Auto-approve patterns**: Configure safe commands to approve silently
- **AI summaries**: Optional concise summaries of complex commands
- **No port forwarding**: Uses ntfy.sh cloud relay

## Requirements

- Claude Code CLI (any plan)
- Python 3.8+
- ntfy mobile app ([iOS](https://apps.apple.com/us/app/ntfy/id1625396347) or [Android](https://play.google.com/store/apps/details?id=io.heckel.ntfy))
- Optional: Apple Watch for wrist notifications

## Installation

```bash
# From GitHub
git clone https://github.com/dtv27/remote-approver.git
cd remote-approver

# Add as local marketplace
claude plugin marketplace add .

# Install the plugin
claude plugin install remote-approver@remote-approver-local

# Or via official marketplace (once published)
claude plugin install remote-approver
```

## Setup (2 minutes)

### 1. Install ntfy app

Download ntfy on your phone:
- **iPhone**: App Store
- **Android**: Play Store or F-Droid

### 2. Create private topic

1. Open ntfy app
2. Tap **+** button
3. Enter a random topic name (e.g., `my_claude_x9k2p`)
4. Subscribe to it

### 3. Configure plugin

**macOS/Linux:**
```bash
mkdir -p ~/.config/claude-afk
cp "$(claude plugin path remote-approver@remote-approver-local)/config.example.json" ~/.config/claude-afk/config.json
nano ~/.config/claude-afk/config.json
```

**Windows:**
```powershell
mkdir $env:APPDATA\claude-afk
copy "$(claude plugin path remote-approver@remote-approver-local)\config.example.json" "$env:APPDATA\claude-afk\config.json"
notepad "$env:APPDATA\claude-afk\config.json"
```

Edit the config and set your ntfy topic:
```json
{
  "ntfy": {
    "topic": "my_claude_x9k2p"
  }
}
```

### 4. Test it

Ask Claude to run a command:
```
touch /tmp/test.txt
```

You should receive a notification after 10 seconds. Tap **Approve** to let Claude proceed.

## Configuration

Full config options:

```json
{
  "ntfy": {
    "topic": "your-topic-name",
    "server": "https://ntfy.sh"
  },
  "summarizer": {
    "enabled": true,
    "model": "claude-haiku-3-5",
    "api_key_env": "ANTHROPIC_API_KEY"
  },
  "escalation_delay_seconds": 10,
  "timeout_seconds": 60,
  "timeout_action": "deny",
  "auto_approve": [
    "ls*",
    "cat*",
    "pwd",
    "whoami",
    "git status*",
    "git log*"
  ]
}
```

### Options

- **ntfy.topic**: Your private notification channel (required)
- **ntfy.server**: Self-hosted ntfy server URL (optional)
- **summarizer.enabled**: Generate AI summaries (default: true)
- **escalation_delay_seconds**: Wait time before sending notification (default: 10)
- **timeout_seconds**: Total approval window (default: 60)
- **timeout_action**: "deny" or "allow" on timeout (default: "deny")
- **auto_approve**: Glob patterns for silent approval

## How It Works

1. Claude requests permission → hook triggers
2. Terminal shows prompt (10 second window)
3. If no response → push notification sent to your phone
4. Notification has 3 buttons: Approve / Always Allow / Reject
5. Script polls ntfy.sh for your response
6. Claude continues based on your choice

## Security

- One-time response topics prevent interception
- HTTPS polling for responses
- No inbound ports required
- No persistent external data storage

## Troubleshooting

### No notifications arriving

1. Check ntfy topic matches in both app and config
2. Verify internet connection
3. On iPhone: Settings → Privacy & Security → Local Network → enable ntfy

### Permission denied errors

1. Verify config file location:
   - macOS/Linux: `~/.config/claude-afk/config.json`
   - Windows: `%APPDATA%\claude-afk\config.json`
2. Check Python is in PATH: `python --version`

### Timeout too short

Increase `timeout_seconds` in config:
```json
{
  "timeout_seconds": 120
}
```

## License

MIT - see LICENSE file
