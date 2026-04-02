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
            temperature=0,
            api_key=api_key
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
        summary = f"Write {os.path.basename(path)}"
        if len(summary) > 100:
            summary = summary[:97] + "..."
        return summary

    elif tool_name == "Edit":
        path = tool_input.get("file_path", "")
        summary = f"Edit {os.path.basename(path)}"
        if len(summary) > 100:
            summary = summary[:97] + "..."
        return summary

    elif tool_name == "Read":
        path = tool_input.get("file_path", "")
        summary = f"Read {os.path.basename(path)}"
        if len(summary) > 100:
            summary = summary[:97] + "..."
        return summary

    else:
        summary = f"{tool_name} operation"
        if len(summary) > 100:
            summary = summary[:97] + "..."
        return summary
