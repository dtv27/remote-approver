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
from fnmatch import fnmatch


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
    """Send notification to ntfy.sh with action buttons.

    Copied from clauding-afk implementation that works on iOS.
    """
    import urllib.request
    import urllib.parse

    ntfy_cfg = config.get("ntfy", {})
    server = ntfy_cfg.get("server", "https://ntfy.sh").rstrip("/")
    topic = ntfy_cfg.get("topic", "")

    if not topic:
        print("ERROR: ntfy.topic not configured", file=sys.stderr)
        return False

    resp_url = f"{server}/{urllib.parse.quote(response_topic, safe='')}"

    print(f"\n\033[1;35m[DEBUG] Notification topic: {topic}\033[0m", file=sys.stderr)
    print(f"\033[1;35m[DEBUG] Response topic: {response_topic}\033[0m", file=sys.stderr)
    print(f"\033[1;35m[DEBUG] Response URL: {resp_url}\033[0m", file=sys.stderr)

    headers = {
        "Title": "ClaudeCode Plugin",
        "Priority": "high",
        "Tags": "electric_plug,robot,key",
        # Buttons POST a plain-text body to the response topic on ntfy.sh.
        # This works from any network — no LAN IP needed.
        "Actions": (
            f"http, Approve, {resp_url}, method=POST, body=approve, clear=true; "
            f"http, Always Allow, {resp_url}, method=POST, body=always, clear=true; "
            f"http, Reject, {resp_url}, method=POST, body=reject, clear=true"
        ),
        "Content-Type": "text/plain; charset=utf-8",
    }

    print(f"\033[1;35m[DEBUG] Actions header: {headers['Actions']}\033[0m", file=sys.stderr)

    url = f"{server}/{urllib.parse.quote(topic, safe='')}"
    data = summary.encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status not in (200, 201, 204):
                print(f"ERROR: ntfy.sh returned HTTP {resp.status}", file=sys.stderr)
                return False
    except Exception as e:
        print(f"Failed to send ntfy notification: {e}", file=sys.stderr)
        return False

    return True


def poll_for_response(config, response_topic, timeout_seconds):
    """Poll ntfy.sh for user response.

    Copied from clauding-afk implementation that works on iOS.
    """
    import urllib.request
    import urllib.parse

    ntfy_cfg = config.get("ntfy", {})
    server = ntfy_cfg.get("server", "https://ntfy.sh").rstrip("/")

    url = f"{server}/{urllib.parse.quote(response_topic, safe='')}/json"
    deadline = time.time() + timeout_seconds

    print(f"\n\033[1;35m[DEBUG] Polling URL: {url}\033[0m", file=sys.stderr)
    print(f"\033[1;35m[DEBUG] Response topic: {response_topic}\033[0m", file=sys.stderr)

    while time.time() < deadline:
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/x-ndjson"})
            with urllib.request.urlopen(req, timeout=min(30, deadline - time.time())) as resp:
                for raw_line in resp:
                    line = raw_line.decode("utf-8").strip()
                    if not line:
                        continue
                    print(f"\033[1;35m[DEBUG] Received line: {line}\033[0m", file=sys.stderr)
                    try:
                        msg = json.loads(line)
                        print(f"\033[1;35m[DEBUG] Parsed message: {json.dumps(msg)}\033[0m", file=sys.stderr)
                    except json.JSONDecodeError:
                        print(f"\033[1;31m[DEBUG] JSON decode error\033[0m", file=sys.stderr)
                        continue
                    if msg.get("event") == "open":
                        print(f"\033[1;35m[DEBUG] Skipping 'open' event\033[0m", file=sys.stderr)
                        continue
                    decision = msg.get("message", "").strip().lower()
                    print(f"\033[1;35m[DEBUG] Decision extracted: '{decision}'\033[0m", file=sys.stderr)
                    if decision in ("approve", "always", "reject"):
                        print(f"\033[1;32m[DEBUG] Valid decision found: {decision}\033[0m", file=sys.stderr)
                        return decision
        except Exception as e:
            # Network blip — retry loop handles it
            print(f"\033[1;31m[DEBUG] Exception during poll: {e}\033[0m", file=sys.stderr)
            time.sleep(1)

    # Timeout
    print(f"\033[1;33m[DEBUG] Polling timed out\033[0m", file=sys.stderr)
    return "timeout"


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
    stdin_content = sys.stdin.read()

    # Log raw stdin to file for debugging
    import tempfile
    debug_file = os.path.join(tempfile.gettempdir(), "claude_hook_debug.log")
    with open(debug_file, "a") as f:
        f.write(f"\n\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
        f.write(stdin_content)
        f.write("\n")

    hook_data = json.loads(stdin_content)

    print(f"\n\033[1;35m[DEBUG] Received hook_data: {json.dumps(hook_data)}\033[0m", file=sys.stderr)
    print(f"\033[1;35m[DEBUG] Raw stdin logged to: {debug_file}\033[0m", file=sys.stderr)

    tool_name = hook_data.get("tool_name", "Unknown")
    tool_input = hook_data.get("tool_input", {})
    cwd = os.getcwd()

    print(f"\033[1;35m[DEBUG] tool_name: {tool_name}\033[0m", file=sys.stderr)
    print(f"\033[1;35m[DEBUG] tool_input: {json.dumps(tool_input)}\033[0m", file=sys.stderr)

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
        print(f"\033[1;35m[DEBUG] Summary from AI: {summary}\033[0m", file=sys.stderr)
    except Exception as e:
        print(f"\033[1;31m[DEBUG] Summarizer failed: {e}\033[0m", file=sys.stderr)
        summary = f"{tool_name}: {str(tool_input)[:50]}"
        print(f"\033[1;35m[DEBUG] Using fallback summary: {summary}\033[0m", file=sys.stderr)

    # Show terminal prompt
    escalation_delay = config.get("escalation_delay_seconds", 10)
    show_terminal_prompt(summary, escalation_delay)

    # Wait for escalation delay
    time.sleep(escalation_delay)

    # Generate one-time response topic (clauding-afk format)
    import secrets
    ntfy_topic = config.get("ntfy", {}).get("topic", "")
    token = secrets.token_urlsafe(12)
    response_topic = f"{ntfy_topic}_resp_{token}"

    # Send ntfy notification
    if not send_ntfy_notification(config, tool_name, tool_input, summary, response_topic):
        # Fallback to timeout action if notification fails
        timeout_action = config.get("timeout_action", "deny")
        behavior = "allow" if timeout_action == "allow" else "deny"

        response = json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PermissionRequest",
                "decision": {
                    "behavior": behavior,
                    "message": "Notification failed to send" if behavior == "deny" else None
                }
            }
        })
        print(response)
        sys.exit(0)

    print(f"\n\033[1;36mℹ️  Notification sent to your device...\033[0m", file=sys.stderr)

    # Poll for response
    timeout_seconds = config.get("timeout_seconds", 60) - escalation_delay
    action = poll_for_response(config, response_topic, timeout_seconds)

    if action == "approve":
        print(f"\033[1;32m[DEBUG] Approving with allow decision\033[0m", file=sys.stderr)
        sys.stderr.flush()
        response = json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PermissionRequest",
                "decision": {
                    "behavior": "allow"
                }
            }
        })
        print(f"\033[1;32m[DEBUG] Response JSON: {response}\033[0m", file=sys.stderr)
        sys.stderr.flush()
        print(response)
        sys.stdout.flush()
        print(f"\033[1;32m[DEBUG] About to exit with code 0\033[0m", file=sys.stderr)
        sys.stderr.flush()
        sys.exit(0)

    elif action == "always":
        # Build permission for Claude to whitelist
        if tool_name == "Bash":
            updated_permissions = [{
                "type": "addRules",
                "rules": [{"toolName": "Bash", "ruleContent": tool_input.get("command", "*")}],
                "behavior": "allow",
                "destination": "session"
            }]
        else:
            updated_permissions = [{
                "type": "addRules",
                "rules": [{"toolName": tool_name}],
                "behavior": "allow",
                "destination": "session"
            }]

        response = json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PermissionRequest",
                "decision": {
                    "behavior": "allow",
                    "updatedPermissions": updated_permissions
                }
            }
        })
        print(response)
        sys.exit(0)

    elif action == "reject":
        print(f"\033[1;31m[DEBUG] Rejecting with deny decision\033[0m", file=sys.stderr)
        sys.stderr.flush()
        response = json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PermissionRequest",
                "decision": {
                    "behavior": "deny",
                    "message": "Request denied from phone"
                }
            }
        })
        print(f"\033[1;31m[DEBUG] Response JSON: {response}\033[0m", file=sys.stderr)
        sys.stderr.flush()
        print(response)
        sys.stdout.flush()
        print(f"\033[1;31m[DEBUG] About to exit with code 0\033[0m", file=sys.stderr)
        sys.stderr.flush()
        sys.exit(0)

    else:  # timeout
        timeout_action = config.get("timeout_action", "deny")
        behavior = "allow" if timeout_action == "allow" else "deny"

        response = json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PermissionRequest",
                "decision": {
                    "behavior": behavior,
                    "message": "Request timed out" if behavior == "deny" else None
                }
            }
        })
        print(response)
        sys.exit(0)


if __name__ == "__main__":
    main()
