#!/usr/bin/env bash
# ==============================================================================
# tools/codex-to-agy.sh
# Control channel for Codex to delegate scoped tasks to Antigravity CLI (agy).
# Authorized by operator (2026-10-29).
# ==============================================================================
set -euo pipefail

AGY_BIN="/home/merlin/.local/bin/agy"
WORKSPACE_DIR="/home/merlin/Projects/awcc-ubuntu"

if [ ! -x "$AGY_BIN" ]; then
    echo "ERROR: agy binary not found or not executable at $AGY_BIN" >&2
    exit 1
fi

MODE="plan"
TIMEOUT="180s"
FORMAT="json"
TASK=""

print_usage() {
    cat <<EOF
Usage: $0 [OPTIONS] "<task_description>"
       $0 [OPTIONS] -f <prompt_file>

Options:
  -m, --mode <mode>        Execution mode: 'plan' (analysis/no edits) or 'auto' (scoped implementation; mapped to accept-edits for this account) [default: plan]
  -t, --timeout <seconds>  Execution timeout (e.g., '120s', '300s') [default: 180s]
  -o, --format <format>    Output format: 'json' or 'text' [default: json]
  -f, --file <path>        Read task description from a file
  -h, --help               Show this help message

Examples:
  # Code analysis (read-only):
  $0 -m plan "Review src/awcc_linux/led_page.py for any remaining hardcoded widths"

  # Scoped implementation:
  $0 -m auto -t 300s "Update docs/LED_UI_DESIGN.md with the 10 equal-length Stadium segments"
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        -m|--mode)
            MODE="$2"
            shift 2
            ;;
        -t|--timeout)
            TIMEOUT="$2"
            shift 2
            ;;
        -o|--format)
            FORMAT="$2"
            shift 2
            ;;
        -f|--file)
            if [ ! -f "$2" ]; then
                echo "ERROR: File not found: $2" >&2
                exit 1
            fi
            TASK=$(cat "$2")
            shift 2
            ;;
        -h|--help)
            print_usage
            exit 0
            ;;
        *)
            TASK="$1"
            shift
            ;;
    esac
done

if [ -z "${TASK:-}" ]; then
    echo "ERROR: Task description is required." >&2
    print_usage >&2
    exit 1
fi

cd "$WORKSPACE_DIR"

# This account rejects auto and silently falls back to its default mode, which
# leaves delegated implementation turns running until the print timeout.
if [ "$MODE" = "auto" ]; then
    MODE="accept-edits"
fi

# Execute agy with authorized headless execution parameters
exec "$AGY_BIN" \
    --mode "$MODE" \
    --dangerously-skip-permissions \
    --output-format "$FORMAT" \
    --print-timeout "$TIMEOUT" \
    --print "$TASK"
