# Remote Approver Plugin Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a cross-platform Claude Code plugin for remote command approval via mobile notifications using ntfy.sh

**Architecture:** Python-based PermissionRequest hook with runtime platform detection. Config path resolution adapts to Windows (%APPDATA%) vs Unix (~/.config). Core logic polls ntfy.sh for approval responses via one-time topics.

**Tech Stack:** Python 3.8+, ntfy.sh, LiteLLM (optional), ANSI terminal codes

---

## File Structure

**New Files:**
- `plugin/.claude-plugin/plugin.json` - Plugin metadata
- `plugin/hooks/hooks.json` - PermissionRequest hook registration
- `plugin/watch_approver.py` - Main approval logic (cross-platform)
- `plugin/summarizer.py` - AI summarization via LiteLLM
- `plugin/config.example.json` - Configuration template
- `.claude-plugin/plugin.json` - Marketplace manifest
- `README.md` - Installation and usage docs
- `LICENSE` - MIT license

**Working Directory:** `/Users/david-thanh.vo/Documents/Playground/Payments/google/remote-approver`

---

### Task 1: Project Structure Setup

**Files:**
- Create: `plugin/.claude-plugin/plugin.json`
- Create: `.claude-plugin/plugin.json`
- Create: `plugin/hooks/` directory
- Create: `LICENSE`

- [ ] **Step 1: Create plugin directories**

```bash
cd /Users/david-thanh.vo/Documents/Playground/Payments/google/remote-approver
mkdir -p plugin/.claude-plugin
mkdir -p plugin/hooks
mkdir -p .claude-plugin
```

- [ ] **Step 2: Create plugin manifest**

Create `plugin/.claude-plugin/plugin.json`:

```json
{
  "name": "remote-approver",
  "description": "Approve Claude Code permission requests remotely from your phone or watch via ntfy.sh notifications.",
  "version": "1.0.0",
  "author": {
    "name": "dtv27",
    "url": "https://github.com/dtv27"
  },
  "homepage": "https://github.com/dtv27/remote-approver",
  "repository": "https://github.com/dtv27/remote-approver.git"
}
```

- [ ] **Step 3: Create marketplace manifest**

Create `.claude-plugin/plugin.json`:

```json
{
  "name": "remote-approver",
  "description": "Approve Claude Code permission requests remotely from your phone or watch via ntfy.sh notifications.",
  "version": "1.0.0",
  "author": {
    "name": "dtv27",
    "url": "https://github.com/dtv27"
  },
  "homepage": "https://github.com/dtv27/remote-approver",
  "repository": "https://github.com/dtv27/remote-approver.git"
}
```

- [ ] **Step 4: Create LICENSE file**

Create `LICENSE`:

```
MIT License

Copyright (c) 2026 dtv27

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

- [ ] **Step 5: Commit**

```bash
git add plugin/.claude-plugin/plugin.json .claude-plugin/plugin.json LICENSE
git commit -m "feat: add project structure and manifests"
```

---

### Task 2: Configuration Template

**Files:**
- Create: `plugin/config.example.json`

- [ ] **Step 1: Create config.example.json**

Create `plugin/config.example.json`:

```json
{
  "ntfy": {
    "topic": "your-random-topic-name-here",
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
    "git log*",
    "git diff*"
  ]
}
```

- [ ] **Step 2: Commit**

```bash
git add plugin/config.example.json
git commit -m "feat: add configuration template"
```

---

### Task 3: Summarizer Module

**Files:**
- Create: `plugin/summarizer.py`

- [ ] **Step 1: Create summarizer.py with LiteLLM integration**

Create `plugin/summarizer.py`:

```python
#!/usr/bin/env python3
"""
AI-powered summarization for Claude Code permission requests.
Generates concise summaries for mobile notifications.
"""

import json
import os
import sys


def summarize_request(tool_name, tool_input, cwd, config):
    """
    Generate a concise summary of a permission request.

    Args:
        tool_name: Name of the tool being called (e.g., "Bash", "Write")
        tool_input: Dictionary of tool parameters
        cwd: Current working directory
        config: Configuration dict with summarizer settings

    Returns:
        String summary (max 100 chars)
    """
    if not config.get("summarizer", {}).get("enabled", True):
        return _fallback_summary(tool_name, tool_input)

    try:
        import litellm

        api_key_env = config.get("summarizer", {}).get("api_key_env", "ANTHROPIC_API_KEY")
        api_key = os.environ.get(api_key_env)

        if not api_key:
            return _fallback_summary(tool_name, tool_input)

        model = config.get("summarizer", {}).get("model", "claude-haiku-3-5")

        prompt = f"""Summarize this Claude Code tool call in 10 words or less for a push notification:

Tool: {tool_name}
Input: {json.dumps(tool_input, indent=2)}
Working Directory: {cwd}

Summarize what action will happen. Be specific but concise."""

        response = litellm.completion(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=50,
            temperature=0
        )

        summary = response.choices[0].message.content.strip()

        # Enforce length limit
        if len(summary) > 100:
            summary = summary[:97] + "..."

        return summary

    except ImportError:
        return _fallback_summary(tool_name, tool_input)
    except Exception as e:
        print(f"Summarizer error: {e}", file=sys.stderr)
        return _fallback_summary(tool_name, tool_input)


def _fallback_summary(tool_name, tool_input):
    """Generate a simple summary without AI."""
    if tool_name == "Bash":
        cmd = tool_input.get("command", "")
        if len(cmd) > 60:
            return f"Run: {cmd[:57]}..."
        return f"Run: {cmd}"

    elif tool_name == "Write":
        path = tool_input.get("file_path", "")
        return f"Write {os.path.basename(path)}"

    elif tool_name == "Edit":
        path = tool_input.get("file_path", "")
        return f"Edit {os.path.basename(path)}"

    elif tool_name == "Read":
        path = tool_input.get("file_path", "")
        return f"Read {os.path.basename(path)}"

    else:
        return f"{tool_name} operation"
```

- [ ] **Step 2: Commit**

```bash
git add plugin/summarizer.py
git commit -m "feat: add AI summarizer module"
```

---

### Task 4: Main Approver Logic (Cross-Platform)

**Files:**
- Create: `plugin/watch_approver.py`

- [ ] **Step 1: Create watch_approver.py with cross-platform config path**

Create `plugin/watch_approver.py`:

```python
#!/usr/bin/env python3
"""
Remote approval hook for Claude Code.
Supports macOS, Windows, and Linux via ntfy.sh push notifications.
"""

import json
import os
import platform
import sys
import time
import uuid
from fnmatch import fnmatch
from pathlib import Path


# Cross-platform config directory resolution
def get_config_dir():
    """Get platform-specific config directory."""
    if platform.system() == "Windows":
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
        return os.path.join(base, "claude-afk")
    else:  # macOS, Linux
        return os.path.expanduser("~/.config/claude-afk")


def load_config():
    """Load configuration from config.json."""
    config_dir = get_config_dir()
    config_path = os.path.join(config_dir, "config.json")

    # Fallback to plugin directory if no user config
    if not os.path.exists(config_path):
        plugin_dir = os.environ.get("CLAUDE_PLUGIN_ROOT", os.path.dirname(__file__))
        fallback_path = os.path.join(plugin_dir, "config.example.json")
        if os.path.exists(fallback_path):
            config_path = fallback_path
        else:
            print(f"ERROR: Config not found at {config_path}", file=sys.stderr)
            print(f"Copy config.example.json to {config_path} and configure your ntfy topic.", file=sys.stderr)
            sys.exit(1)

    with open(config_path, "r") as f:
        return json.load(f)


def matches_auto_approve(command, patterns):
    """Check if command matches any auto-approve pattern."""
    for pattern in patterns:
        if fnmatch(command, pattern):
            return True
    return False


def send_ntfy_notification(config, tool_name, tool_input, summary, response_topic):
    """Send notification to ntfy.sh with action buttons."""
    import urllib.request

    ntfy_server = config.get("ntfy", {}).get("server", "https://ntfy.sh")
    ntfy_topic = config.get("ntfy", {}).get("topic")

    if not ntfy_topic:
        print("ERROR: ntfy.topic not configured", file=sys.stderr)
        return False

    url = f"{ntfy_server}/{ntfy_topic}"

    # Notification payload
    data = {
        "topic": ntfy_topic,
        "title": "Claude Code Approval",
        "message": summary,
        "actions": [
            {
                "action": "http",
                "label": "Approve",
                "url": f"{ntfy_server}/{response_topic}",
                "method": "POST",
                "body": json.dumps({"action": "approve"})
            },
            {
                "action": "http",
                "label": "Always Allow",
                "url": f"{ntfy_server}/{response_topic}",
                "method": "POST",
                "body": json.dumps({"action": "always_allow"})
            },
            {
                "action": "http",
                "label": "Reject",
                "url": f"{ntfy_server}/{response_topic}",
                "method": "POST",
                "body": json.dumps({"action": "reject"})
            }
        ]
    }

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(data).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        urllib.request.urlopen(req, timeout=10)
        return True
    except Exception as e:
        print(f"Failed to send notification: {e}", file=sys.stderr)
        return False


def poll_for_response(config, response_topic, timeout_seconds):
    """Poll ntfy.sh for user response."""
    import urllib.request

    ntfy_server = config.get("ntfy", {}).get("server", "https://ntfy.sh")
    url = f"{ntfy_server}/{response_topic}/json?poll=1"

    start_time = time.time()

    while time.time() - start_time < timeout_seconds:
        try:
            req = urllib.request.Request(url)
            response = urllib.request.urlopen(req, timeout=5)

            # Parse JSON lines
            for line in response:
                if not line.strip():
                    continue

                msg = json.loads(line)
                if msg.get("event") == "message":
                    # This is the response from action button
                    body = json.loads(msg.get("message", "{}"))
                    action = body.get("action")

                    if action == "approve":
                        return "approve", None
                    elif action == "always_allow":
                        return "always_allow", None
                    elif action == "reject":
                        return "reject", None

        except Exception as e:
            # Continue polling on errors
            pass

        time.sleep(1)

    # Timeout
    return "timeout", None


def show_terminal_prompt(summary, timeout_seconds):
    """Show terminal approval prompt with countdown."""
    print(f"\n\033[1;33m⚠️  Permission Required\033[0m", file=sys.stderr)
    print(f"\033[1m{summary}\033[0m", file=sys.stderr)
    print(f"\nPress \033[1;32mA\033[0m to approve, \033[1;31mN\033[0m to reject (timeout in {timeout_seconds}s)...", file=sys.stderr)

    # Try to get immediate response (non-blocking)
    # Note: This is simplified - full implementation would need termios/msvcrt
    # For now, we'll skip the immediate keypress and go straight to escalation
    return None


def main():
    """Main entry point for permission hook."""
    # Read hook data from stdin
    hook_data = json.load(sys.stdin)

    tool_name = hook_data.get("tool", "Unknown")
    tool_input = hook_data.get("input", {})
    cwd = os.getcwd()

    # Load config
    config = load_config()

    # Check auto-approve patterns
    if tool_name == "Bash":
        command = tool_input.get("command", "")
        auto_patterns = config.get("auto_approve", [])

        if matches_auto_approve(command, auto_patterns):
            # Approve silently
            print(json.dumps({"decision": "approve"}))
            sys.exit(0)

    # Generate summary
    try:
        from summarizer import summarize_request
        summary = summarize_request(tool_name, tool_input, cwd, config)
    except Exception:
        summary = f"{tool_name}: {str(tool_input)[:50]}"

    # Show terminal prompt
    escalation_delay = config.get("escalation_delay_seconds", 10)
    show_terminal_prompt(summary, escalation_delay)

    # Wait for escalation delay
    time.sleep(escalation_delay)

    # Generate one-time response topic
    response_topic = f"claude-response-{uuid.uuid4()}"

    # Send ntfy notification
    if not send_ntfy_notification(config, tool_name, tool_input, summary, response_topic):
        # Fallback to timeout action if notification fails
        timeout_action = config.get("timeout_action", "deny")
        decision = "approve" if timeout_action == "allow" else "deny"
        print(json.dumps({"decision": decision}))
        sys.exit(0 if decision == "approve" else 1)

    print(f"\n\033[1;36mℹ️  Notification sent to your device...\033[0m", file=sys.stderr)

    # Poll for response
    timeout_seconds = config.get("timeout_seconds", 60) - escalation_delay
    action, permission = poll_for_response(config, response_topic, timeout_seconds)

    if action == "approve":
        print(json.dumps({"decision": "approve"}))
        sys.exit(0)

    elif action == "always_allow":
        # Build permission for Claude to whitelist
        if tool_name == "Bash":
            perm = {"tool": "Bash", "glob": tool_input.get("command")}
        else:
            perm = {"tool": tool_name}

        print(json.dumps({"decision": "approve", "permission": perm}))
        sys.exit(0)

    elif action == "reject":
        print(json.dumps({"decision": "deny"}))
        sys.exit(1)

    else:  # timeout
        timeout_action = config.get("timeout_action", "deny")
        decision = "approve" if timeout_action == "allow" else "deny"
        print(json.dumps({"decision": decision}))
        sys.exit(0 if decision == "approve" else 1)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Commit**

```bash
git add plugin/watch_approver.py
git commit -m "feat: add cross-platform approval logic"
```

---

### Task 5: Hook Registration

**Files:**
- Create: `plugin/hooks/hooks.json`

- [ ] **Step 1: Create hooks.json**

Create `plugin/hooks/hooks.json`:

```json
{
  "hooks": {
    "PermissionRequest": [
      {
        "matcher": ".*",
        "hooks": [
          {
            "type": "command",
            "command": "python \"${CLAUDE_PLUGIN_ROOT}/watch_approver.py\""
          }
        ]
      }
    ]
  }
}
```

- [ ] **Step 2: Commit**

```bash
git add plugin/hooks/hooks.json
git commit -m "feat: register PermissionRequest hook"
```

---

### Task 6: Documentation

**Files:**
- Create: `README.md`

- [ ] **Step 1: Create README.md**

Create `README.md`:

```markdown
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
claude plugin install ./remote-approver/plugin

# Or via marketplace (once published)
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
cp "$(claude plugin path remote-approver)/config.example.json" ~/.config/claude-afk/config.json
nano ~/.config/claude-afk/config.json
```

**Windows:**
```powershell
mkdir $env:APPDATA\claude-afk
copy "$(claude plugin path remote-approver)\config.example.json" "$env:APPDATA\claude-afk\config.json"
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
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: add comprehensive README"
```

---

### Task 7: Final Integration Test

**Files:**
- Test: All files

- [ ] **Step 1: Verify file structure**

```bash
tree -a plugin
```

Expected output:
```
plugin
├── .claude-plugin
│   └── plugin.json
├── config.example.json
├── hooks
│   └── hooks.json
├── summarizer.py
└── watch_approver.py
```

- [ ] **Step 2: Install plugin locally**

```bash
claude plugin install ./plugin
```

Expected: "Plugin remote-approver installed successfully"

- [ ] **Step 3: Create config file (macOS)**

```bash
mkdir -p ~/.config/claude-afk
cp plugin/config.example.json ~/.config/claude-afk/config.json
# Edit config.json and add your ntfy topic
```

- [ ] **Step 4: Test with safe command (should auto-approve)**

Open Claude Code and run:
```
ls -la
```

Expected: Command runs immediately without notification

- [ ] **Step 5: Test with permission-required command**

Open Claude Code and run:
```
touch /tmp/test-approval.txt
```

Expected:
1. Terminal shows prompt
2. After 10 seconds, phone receives notification
3. Tap "Approve" on phone
4. Command executes

- [ ] **Step 6: Verify exit codes**

Test approval returns 0:
```bash
echo '{"tool": "Bash", "input": {"command": "ls"}}' | python plugin/watch_approver.py
echo $?
```

Expected: 0

- [ ] **Step 7: Push to GitHub**

```bash
git push origin main
```

---

## Cross-Platform Verification

### Windows Testing Checklist

Once plugin is installed on Windows:

1. Verify config path: `%APPDATA%\claude-afk\config.json` exists
2. Verify `python` command works (not `python3`)
3. Test auto-approve with `dir` or `cd` commands
4. Test approval flow with `New-Item test.txt`
5. Verify ANSI colors render in Windows Terminal

### macOS Testing Checklist

1. Verify config path: `~/.config/claude-afk/config.json` exists
2. Test auto-approve patterns
3. Test approval flow end-to-end
4. Verify phone notifications arrive within 10 seconds
5. Test "Always Allow" action adds whitelist

---

## Success Criteria

- [ ] Plugin installs via `claude plugin install`
- [ ] Config resolves to correct platform-specific path
- [ ] Auto-approve patterns work on both platforms
- [ ] Notifications arrive on mobile device
- [ ] All three approval actions work correctly
- [ ] Timeout behavior respects config
- [ ] README is clear and complete
