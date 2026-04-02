#!/usr/bin/env python3
"""Debug wrapper to capture all stdin before passing to watch_approver."""
import sys
import os
import time

# Capture stdin immediately
stdin_data = sys.stdin.read()

# Write to debug file
debug_file = "/tmp/claude_hook_raw_input.txt"
with open(debug_file, "a") as f:
    f.write(f"\n\n{'='*60}\n")
    f.write(f"Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    f.write(f"{'='*60}\n")
    f.write(stdin_data)
    f.write("\n")

# Now pass to actual script
import subprocess
script_dir = os.path.dirname(os.path.abspath(__file__))
watch_script = os.path.join(script_dir, "watch_approver.py")

proc = subprocess.Popen(
    ["python3", watch_script],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True
)

stdout, stderr = proc.communicate(input=stdin_data)

# Log stderr and stdout
with open(debug_file, "a") as f:
    if stderr:
        f.write(f"\n--- STDERR ---\n{stderr}\n")
    f.write(f"\n--- STDOUT ---\n{stdout}\n")
    f.write(f"\n--- EXIT CODE ---\n{proc.returncode}\n")

# Pass through stdout
print(stdout, end="")
sys.exit(proc.returncode)
