# Remote Approver Plugin Design

## Context

This plugin is a cross-platform (macOS + Windows) implementation of the clauding-afk plugin functionality. The original clauding-afk enables remote approval of Claude Code permission requests via mobile notifications (ntfy.sh), allowing users to approve/reject commands from their phone or Apple Watch instead of staying at the terminal.

**Why this is being built:**
- Original clauding-afk is macOS-focused (uses `python3`, Unix paths)
- User needs to install the plugin on multiple machines (macOS + Windows)
- Publishing to Claude Code marketplace enables easy `claude plugin install` across all machines

**Goal:** Create a functionally identical plugin that works seamlessly on both macOS and Windows, maintaining the same user experience and feature set.

## Architecture

### Project Structure

```
remote-approver/
├── .claude-plugin/
│   └── plugin.json          # Top-level marketplace manifest
├── plugin/
│   ├── .claude-plugin/
│   │   └── plugin.json      # Plugin manifest
│   ├── hooks/
│   │   └── hooks.json       # PermissionRequest hook registration
│   ├── watch_approver.py    # Main logic: terminal UI, ntfy, polling
│   ├── summarizer.py        # Optional AI summaries via LiteLLM
│   └── config.example.json  # Configuration template
├── README.md
└── LICENSE (MIT)
```

This structure matches the original clauding-afk exactly.

### Cross-Platform Strategy

**Approach:** Pure Python with runtime platform detection - all platform-specific logic is contained within the Python scripts themselves. No separate files per OS.

**Key Cross-Platform Changes:**

1. **Config Path Resolution** (in `watch_approver.py`):
   ```python
   import platform
   import os

   def get_config_dir():
       if platform.system() == "Windows":
           base = os.environ.get("APPDATA", os.path.expanduser("~"))
           return os.path.join(base, "claude-afk")
       else:  # macOS, Linux
           return os.path.expanduser("~/.config/claude-afk")
   ```

2. **Hook Command** (in `hooks.json`):
   ```json
   {
     "hooks": {
       "PermissionRequest": [{
         "matcher": ".*",
         "hooks": [{
           "type": "command",
           "command": "python \"${CLAUDE_PLUGIN_ROOT}/watch_approver.py\""
         }]
       }]
     }
   }
   ```
   Using `python` instead of `python3` - works on Windows and modern macOS/Linux.

3. **Terminal UI**: Use standard ANSI escape codes (compatible with Windows 10+ Terminal, macOS, Linux). Avoid Unix-specific `curses` library.

## Core Functionality

### Permission Request Flow

1. Claude requests permission → `PermissionRequest` hook triggers `watch_approver.py`
2. Terminal displays quick approval prompt (< 1 second window for immediate "A" keypress)
3. If no response after `escalation_delay_seconds` (default 10s) → send push notification via ntfy.sh
4. Notification contains 3 action buttons: Approve, Always Allow (adds to whitelist), Reject
5. Script polls ntfy.sh using one-time response topic for user action
6. On timeout (`timeout_seconds`, default 60s) → apply `timeout_action` (default: "deny")
7. Exit with appropriate code: 0 (approve), 1 (deny)

### Configuration

**Location:**
- macOS/Linux: `~/.config/claude-afk/config.json`
- Windows: `%APPDATA%\claude-afk\config.json`

**Schema:**
```json
{
  "ntfy": {
    "topic": "your-private-topic-name",
    "server": "https://ntfy.sh"
  },
  "summarizer": {
    "enabled": true,
    "model": "claude-haiku-3-5"
  },
  "escalation_delay_seconds": 10,
  "timeout_seconds": 60,
  "timeout_action": "deny",
  "auto_approve": ["ls*", "cat*", "pwd", "whoami", "git status*", "git log*"]
}
```

### Auto-Approve Patterns

Commands matching glob patterns in `auto_approve` list are approved silently without notifications. Default patterns cover read-only commands (ls, cat, pwd, git status, git log).

### AI Summaries

Optional feature using LiteLLM to generate human-readable summaries of complex commands. Requires `ANTHROPIC_API_KEY` (automatically provided by Claude Code).

## Components

### watch_approver.py

**Responsibilities:**
- Read and validate config
- Display terminal approval prompt
- Send ntfy.sh notifications with action buttons
- Poll ntfy.sh for responses
- Handle auto-approve pattern matching
- Return exit code (0=approve, 1=deny)

**Critical paths:**
- Config directory resolution (cross-platform)
- Terminal escape codes (ANSI, not curses)
- HTTP requests to ntfy.sh (HTTPS polling)

### summarizer.py

**Responsibilities:**
- Take command string as input
- Generate concise summary using LiteLLM
- Return summary text for inclusion in notification

**Note:** Reuse original implementation - no cross-platform changes needed.

### hooks.json

**Responsibilities:**
- Register `PermissionRequest` hook with matcher `.*` (all commands)
- Execute `python` interpreter with `watch_approver.py`

## Security Model

Matching original design:
- One-time private response topics prevent interception
- HTTPS polling for responses
- No inbound ports required
- No persistent external data storage
- Uses public ntfy.sh relay or self-hosted alternatives

## Verification

### Installation Test
```bash
# Clone and install locally
git clone https://github.com/dtv27/remote-approver.git
claude plugin install ./remote-approver/plugin
```

### Configuration Test
1. Create config file at platform-specific location
2. Add private ntfy topic
3. Install ntfy app on mobile device, subscribe to same topic

### macOS Testing
1. Ask Claude to run a non-auto-approve command (e.g., `touch /tmp/test.txt`)
2. Verify terminal prompt appears immediately
3. Wait 10 seconds without responding
4. Verify phone notification arrives
5. Tap "Approve" on phone
6. Verify Claude proceeds with command execution

### Windows Testing
1. Same flow on Windows machine
2. Verify config resolves to `%APPDATA%\claude-afk\config.json`
3. Verify ANSI terminal colors render correctly in Windows Terminal
4. Verify all functionality works identically to macOS

### Auto-Approve Test
1. Ask Claude to run `ls` command
2. Verify command executes immediately without notification
3. No phone notification should be sent

### Error Cases
1. Missing config file → clear error message
2. Invalid ntfy topic → connection error handling
3. Network timeout → fallback to `timeout_action`

## Critical Files

- `plugin/watch_approver.py` - Main hook handler (most changes here)
- `plugin/hooks/hooks.json` - Hook registration
- `plugin/config.example.json` - Configuration template
- `plugin/.claude-plugin/plugin.json` - Plugin metadata
- `README.md` - Installation and setup instructions

## Success Criteria

1. Plugin installs cleanly on both macOS and Windows via `claude plugin install`
2. Config path resolves correctly on both platforms
3. Terminal UI renders properly on Windows Terminal and macOS Terminal
4. Notifications arrive on mobile device within escalation delay
5. All approval actions (Approve, Always Allow, Reject) work correctly
6. Auto-approve patterns work as expected
7. AI summaries generate successfully (when enabled)
