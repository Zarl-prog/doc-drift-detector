# 📖 Documentation Drift Detector

> Automatically detect when your documentation has drifted out of sync with your codebase.

A Claude skill that enables **Claude to scan, detect, and optionally fix mismatches between your code and its documentation** — including stale references in READMEs, outdated code examples, broken docstrings, orphaned sections, and undocumented public APIs. It treats documentation as a living contract, not a museum of past decisions.

---

## 📋 Table of Contents

- [Overview](#overview)
- [When This Skill Triggers](#when-this-skill-triggers)
- [Folder Structure](#folder-structure)
- [Installation](#installation)
- [Usage](#usage)
- [What It Detects](#what-it-detects)
- [Examples](#examples)
- [Dependencies](#dependencies)
- [Contributing](#contributing)
- [License](#license)

---

## Overview

Documentation rot is invisible until it causes real problems — a new developer copies an example from the README and it fails, an API consumer trusts outdated parameter docs, or an entire onboarding section describes features that were removed months ago.

This skill gives Claude a systematic, four-phase process for detecting documentation-code mismatches:

1. **Discovery** — Scan the repo for documentation and code assets
2. **Cross-Reference Matching** — Build a mapping between documentation claims and code reality
3. **Drift Classification** — Assign severity scores (Critical / High / Medium / Low)
4. **Report Generation** — Output structured drift reports with proposed fixes

It catches six categories of drift: stale references, outdated examples, missing documentation, contradictory docs, orphaned documentation, and version mismatches.

---

## When This Skill Triggers

- User asks "is the documentation up to date?" or runs `/doc-drift`
- Code was just modified — check if documentation needs updates
- Before creating a PR — verify docs match implementation
- During onboarding audits — assess documentation health
- After major refactors — detect broken references and outdated examples
- User asks to scan specific files or directories for documentation accuracy

---

## Folder Structure

```
doc-drift-detector/
├── SKILL.md              # Main skill instructions (required)
├── README.md             # This file
├── scripts/              # Helper scripts Claude can run
│   ├── doc_drift_detector.py   # Core drift detection engine
│   └── report_generator.py     # JSON/HTML report formatter
├── references/           # Supporting documentation
│   ├── drift-patterns.md     # Common drift pattern catalog
│   └── severity-guide.md     # Classification severity definitions
├── assets/               # Templates and configs
│   └── doc-drift.config.json   # Example configuration file
└── LICENSE               # MIT License
```

---

## Installation

### Option 1 — Install via `.skill` file *(recommended)*

1. Download the `.skill` file from [Releases](../../releases)
2. Open Claude and go to **Settings → Skills**
3. Click **Install Skill** and upload the file

### Option 2 — Manual install

1. Clone this repo:
```bash
git clone https://github.com/your-username/doc-drift-detector.git
```

2. Copy the skill folder into your Claude skills directory:
```bash
cp -r doc-drift-detector/ ~/.claude/skills/
```

### Option 3 — Clone directly into your project

```bash
git clone https://github.com/your-username/doc-drift-detector.git
cd doc-drift-detector
# The skill is ready to use
```

---

## Usage

### Natural Language Prompts

Once installed, just ask Claude naturally:

> - *"Check if our README is still accurate"*
> - *"Is the documentation up to date with the code?"*
> - *"Scan our docs folder for stale references"*
> - *"Find any outdated code examples in our documentation"*
> - *"/doc-drift"*

### CLI Mode

For scripted or CI/CD usage, run the detection engine directly:

```bash
# Full repository scan
python scripts/doc_drift_detector.py --scan-dir .

# Scan specific paths
python scripts/doc_drift_detector.py --scan-dir . --paths README.md docs/

# Focus on specific drift types
python scripts/doc_drift_detector.py --scan-dir . --type stale-references
python scripts/doc_drift_detector.py --scan-dir . --type missing-documentation

# Output as JSON for CI pipelines
python scripts/doc_drift_detector.py --scan-dir . --format json --fail-on critical

# Dry-run auto-fix (preview without applying)
python scripts/doc_drift_detector.py --scan-dir . --auto-fix --dry-run

# Apply safe auto-fixes
python scripts/doc_drift_detector.py --scan-dir . --auto-fix --safe-only
```

### CI/CD Integration

Add to your GitHub Actions workflow:

```yaml
# .github/workflows/doc-drift.yml
name: Documentation Drift Check
on: [push, pull_request]

jobs:
  doc-drift:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Check documentation drift
        run: |
          python scripts/doc_drift_detector.py --format json --fail-on critical
```

---

## What It Detects

| Drift Type | Description | Example | Severity |
|------------|-------------|---------|----------|
| **Stale references** | Code mentions functions/files/APIs that no longer exist | README links to `src/legacy/`, `@deprecated` without timeline | Medium |
| **Outdated examples** | Code samples in docs don't match actual API signatures | Doc shows `connect(host, port)` but code requires `connect(url, timeout, retry)` | High |
| **Missing documentation** | New public APIs, functions, or features without docs | Exported function with no docstring, new CLI flag not in help text | Low |
| **Contradictory docs** | Documentation says one thing, code does another | Comment says "returns null on error" but code throws exception | Critical |
| **Orphaned documentation** | Docs describing code that was removed or renamed | Section about feature deleted 3 months ago | Medium |
| **Version mismatch** | Docs reference specific versions that are outdated | "Requires Python 3.8+" but pyproject.toml says 3.10+ | Medium |

---

## Examples

### Example 1 — Basic README audit

**Prompt:**
> "Check if our README.md is still accurate to the current codebase."

**Output:**
```
Documentation Drift Report
═══════════════════════════════════════

Files scanned: README.md, docs/, src/
Drifts found: 4 (1 Critical, 2 High, 1 Medium)

CRITICAL: README.md:45
  Documented: "Call authenticate(username, password) to log in"
  Actual:     authenticate(credentials: AuthCredentials) -> Token
  Impact:     API consumer will write broken code
  
HIGH: README.md:72
  Documented: curl -X POST /api/users -d '{"name":"test"}'
  Actual:     Endpoint requires Authorization header and different payload
  Impact:     Example will fail when copied

MEDIUM: docs/setup.md:12
  Referenced path: src/config/legacy.py
  Status:         File deleted in commit a3f2b1c
  
LOW: src/api/handlers.py
  Public function createWebhook() has no docstring

Documentation coverage: 78%
Estimated repair time: 15 minutes
```

---

### Example 2 — Pre-PR verification

**Prompt:**
> "Run a documentation drift check before I create this PR."

**Output:** Structured drift report with file-level findings, severity classification, auto-fix suggestions, and a pass/fail recommendation for the PR gate.

---

### Example 3 — Onboarding audit

**Prompt:**
> "Assess the documentation health of this repository for new developers."

**Output:** Comprehensive audit covering documentation coverage percentage, stale sections, missing API docs, outdated onboarding instructions, and a prioritized improvement backlog.

---

## Dependencies

| Dependency | Version | Notes |
|------------|---------|-------|
| Python | 3.8+ | Required for detection scripts |
| Claude | Sonnet 4+ | Recommended model for skill execution |
| Git | 2.0+ | Optional, for commit reference resolution |

No external Python packages required — the detection engine uses only the standard library.

---

## Contributing

Contributions are welcome!

1. Fork the repo
2. Create a feature branch: `git checkout -b my-improvement`
3. Edit `SKILL.md` with your changes or add new detection rules to `scripts/doc_drift_detector.py`
4. Test with a few Claude prompts against a real codebase
5. Open a Pull Request with a description of what you changed and why

### Adding New Drift Detection Rules

New rules can be added to `scripts/doc_drift_detector.py` following the existing pattern:

```python
class MyNewRule(DriftRule):
    """Description of what this rule detects."""
    
    def check(self, doc_block, code_entity):
        # Return DriftFinding or None
        pass
```

---

## License

MIT License — see [LICENSE](./LICENSE) for details.

---

*Documentation should be a living contract with your code, not a museum of past decisions.*
