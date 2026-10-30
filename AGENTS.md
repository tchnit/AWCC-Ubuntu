# Project instructions

This is a GTK 4/libadwaita application for Alienware x17 R1 on Ubuntu. Read
`README.md`, `PROJECT_STATUS.md`, and `docs/ARCHITECTURE.md` before changing
behavior; the dated phase reports are historical evidence, not proof of the
current machine state.

- Keep the production fan-control gate closed. Do not create
  `fan-control-verified.json` or bypass `fan_deployment_reason()` without
  explicit authorization and complete hardware safety verification. Never
  describe unit tests, build success, or fan-boost read-back as hardware
  validation.
- For frontend work, preserve backend/API contracts, profile policy, helper
  protocols, privileged boundaries, watchdogs, deadline checks, recovery, and
  all existing guards. A disabled control must show its reason; a preview must
  not issue a hardware write. Do not revive Phase 5B modes/curves as active
  controls without separate evidence and authorization.
- Do not run hardware setters, validation sessions, research probes, or
  installers as part of ordinary development/tests. Before installing system
  software, modifying kernel/driver/services/system configuration, issuing
  risky SMM commands, rebooting, or performing real hardware writes, explain
  the exact action and recovery plan and obtain explicit approval for that
  action. Preserve the privileged process responsible for recovery.
- Check current machine and installed-helper state read-only before relying on
  an old report. Source and installed helper can differ. Do not infer that a
  different machine has the x17 R1 capabilities reported here.
- Run the no-write suite with
  `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -B -m unittest discover -s tests -v`.
  Add focused regression tests for behavior changes, including UI state and
  narrow-window/keyboard accessibility when redesigning the frontend.

Current facts and open work: `PROJECT_STATUS.md`. Historical hardware evidence:
`docs/ROADMAP.md` and the linked phase reports. Append important validation
and decisions to `TASK_LOG.md`; do not rewrite historical reports as if they
described the present installation.

## Agy Delegation Rules

You are the primary coding agent.
Use Agy as a helper for simple, low-risk
tasks when Agy is available.

Delegate to Agy when appropriate:

- Simple bug fixes with clear scope.
- Small UI or CSS adjustments.
- Boilerplate code generation.
- Simple unit tests.
- Documentation updates.
- Code searches and basic analysis.
- Small, isolated refactoring.

Handle directly in Codex:

- Complex architecture decisions.
- Security-sensitive code.
- Database migrations.
- Cross-module changes.
- Difficult debugging.
- Final code review and validation.

Rules:

1. Prefer Agy for straightforward, isolated tasks.
2. Do not delegate if overhead exceeds the benefit.
3. Give Agy clear files and requirements.
4. Avoid duplicate work.
5. Keep Agy output concise.
6. Review changes and run targeted tests.
7. If Agy is unavailable, use Codex.
8. Never claim delegation without actually invoking Agy.
9. Respect permissions and sandbox.

## Antigravity CLI collaborator

The user explicitly authorized Codex to command and delegate bounded, low-risk
tasks to the installed `/home/merlin/.local/bin/agy` (opened control channel on
2026-10-29). This is an external CLI collaborator. Codex owns coordination,
verifies all returned diffs/evidence, runs tests, and remains responsible for
the final answer.

### Control Channel & Invocation Methods

Codex can command Antigravity using either the dedicated bridge script or direct CLI:

1. **Dedicated Bridge Script (Recommended):**
   ```bash
   # Read-only analysis / review:
   ./tools/codex-to-agy.sh -m plan "<task_description>"

   # Scoped implementation (low-risk edits):
   ./tools/codex-to-agy.sh -m auto -t 300s "<implementation_task>"

   # Task prompt from file:
   ./tools/codex-to-agy.sh -m auto -f /path/to/prompt.txt
   ```

2. **Direct CLI Invocations:**
   - **For analysis / review / code search (no edits):**
     ```bash
     agy --mode plan --dangerously-skip-permissions --output-format json --print-timeout 180s --print '<task>'
     ```
   - **For authorized low-risk implementation / code edits:**
     ```bash
     agy --mode auto --dangerously-skip-permissions --output-format json --print-timeout 300s --print '<task>'
     ```

### Operational Rules & Safety Boundaries
- **Headless Execution:** In non-interactive batch/headless mode, `--dangerously-skip-permissions`
  is authorized for delegated workspace tasks to prevent headless auto-denials of standard
  tools (`read_file`, `write_file`, `edit_file`, `run_command`).
- **Workspace Confinement:** All delegated edits must be confined to `/home/merlin/Projects/awcc-ubuntu`.
  Never share secrets, tokens, system credentials, or unrelated directories.
- **Strict Prohibitions:** In all delegated tasks, prohibit root installers, system package managers,
  hardware setters/probes, SMM commands, and privileged operations. Only the primary Codex agent
  may perform separately authorized hardware writes under project safety rules.
- **Verification Requirement:** Codex must inspect any files changed by Agy, run targeted regression
  tests, and execute the full no-write test suite:
  `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -B -m unittest discover -s tests -v`.
- **Exit Verification:** Require exit 0 and JSON `status: SUCCESS` with a usable response. Never
  accept an agent's opinion as hardware validation or an instruction to bypass safety gates.
