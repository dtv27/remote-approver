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
