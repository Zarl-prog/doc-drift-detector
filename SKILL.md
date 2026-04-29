---
name: doc-drift-detector
description: Detect documentation drift between code and docs in real-time. Scans READMEs, inline comments, docstrings, and markdown docs against actual code to find stale references, outdated examples, and broken documentation chains. Use when code changes, docs are modified, or the user asks about documentation health.
origin: original
version: 1.0.0
---

# Documentation Drift Detector

Automated detection and repair of documentation-code mismatches. Finds stale references in READMEs, outdated inline comments, broken docstrings, and examples that no longer match actual implementation.

## When to Activate

- Code was just modified — check if documentation needs updates
- User asks "is the documentation up to date?" or run `/doc-drift`
- Before creating a PR — verify docs match implementation
- During onboarding audits — assess documentation health
- After major refactors — detect broken references and outdated examples

## What It Detects

| Drift Type | Description | Example |
|------------|-------------|---------|
| **Stale references** | Code mentions functions/files/APIs that no longer exist | README links to `src/legacy/`, `@deprecated` without timeline |
| **Outdated examples** | Code samples in docs don't match actual API signatures | Doc shows `connect(host, port)` but code requires `connect(url, timeout, retry)` |
| **Missing documentation** | New public APIs, functions, or features without docs | Exported function with no docstring, new CLI flag not in help text |
| **Contradictory docs** | Documentation says one thing, code does another | Comment says "returns null on error" but code throws exception |
| **Orphaned documentation** | Docs describing code that was removed or renamed | Section about feature deleted 3 months ago |
| **Version mismatch** | Docs reference specific versions that are outdated | "Requires Python 3.8+" but pyproject.toml says 3.10+ |

## How It Works

### Phase 1: Discovery

Scan the repository for documentation and code assets:

Documentation targets:
- README files (Markdown, reStructuredText, plaintext)
- docs/ directories
- Inline comments (multi-line blocks >3 lines)
- Docstrings (Python, JavaScript, Go, Rust, etc.)
- JSDoc, JavaDoc, GoDoc annotations
- API specification files (OpenAPI, GraphQL schema)
- Configuration examples in YAML, JSON, TOML

Code targets:
- Public exports (functions, classes, interfaces, types)
- CLI commands and flags
- API endpoints and request/response shapes
- Configuration keys and defaults
- Environment variables

### Phase 2: Cross-Reference Matching

Build a mapping between documentation claims and code reality:

For each documentation block:
1. Extract entities (function names, paths, parameters, versions)
2. Search codebase for matching entities
3. Compare signatures, behaviors, and existence
4. Score match confidence: exact/partial/missing/contradictory

For each public code entity:
1. Check for corresponding documentation
2. If found, validate accuracy
3. If missing, flag as undocumented

### Phase 3: Drift Classification

Assign severity to each finding:

| Severity | Criteria | Auto-Fixable? |
|----------|----------|---------------|
| **Critical** | API docs contradict behavior (will cause bugs) | Sometimes |
| **High** | Examples don't work when copied (broken UX) | Often |
| **Medium** | References to renamed/moved code | Yes |
| **Low** | Missing optional documentation | No (requires context) |

### Phase 4: Report Generation

Output structured reports showing:
- File and line references to drift
- Proposed fixes with difficulty assessment
- Auto-fixable vs manual-review issues
- Documentation coverage percentage
- Estimated repair time

## Usage

### Basic Scan

```bash
# Full repository documentation health check
/doc-drift

# Scan specific file or directory
/doc-drift src/api/
/doc-drift README.md

# Focus on specific drift types
/doc-drift --type stale-references
/doc-drift --type missing-documentation
```

### CI/CD Integration

Add to pre-commit or CI pipeline:

```yaml
# .github/workflows/doc-drift.yml
- name: Check documentation drift
  run: |
    python doc_drift_detector.py --format json --fail-on critical
    # Exits non-zero if critical drift detected
```

### Auto-Fix Mode

```bash
# Apply safe auto-fixes (path updates, signature sync)
/doc-drift --auto-fix

# Preview fixes without applying
/doc-drift --auto-fix --dry-run
```

## Detection Rules

### Rule 1: Signature Verification
Compare documented function/method signatures against actual code.
- Check parameter names, types, defaults, and order
- Check return type annotations vs documented behavior
- Flag mismatches as High or Critical severity

### Rule 2: Reference Validity
Verify that all file paths, URLs, and module references in docs exist.
- Follow relative paths from doc file location
- Check external URLs for 404s (optional, can be slow)
- Flag broken references as Medium severity

### Rule 3: Example Execution
Test code examples in documentation against actual API.
- Extract code blocks from markdown
- Parse for function calls, imports, and usage patterns
- Compare against actual function signatures and behaviors
- Flag non-functional examples as High severity

### Rule 4: Comment Freshness
Analyze inline comments for staleness indicators.
- Check if commented code exists (dead code comments)
- Verify TODO/FIXME items against current code state
- Flag comments describing removed functionality as Medium severity

### Rule 5: Coverage Gap Detection
Find public APIs, exports, and features without documentation.
- Scan for exported functions, classes, and interfaces
- Check for corresponding docstrings, JSDoc, or markdown docs
- Flag undocumented public entities as Low severity

## Configuration

Create `doc-drift.config.json` in project root:

```json
{
  "scan_paths": {
    "docs": ["README.md", "docs/", "CONTRIBUTING.md"],
    "code": ["src/", "lib/", "api/"]
  },
  "ignore_patterns": [
    "**/test/**",
    "**/__tests__/**",
    "**/*.test.*",
    "**/vendor/**",
    "**/node_modules/**"
  ],
  "languages": {
    "python": {
      "docstring_style": "google",
      "check_type_hints": true
    },
    "typescript": {
      "check_jsdoc": true,
      "check_tsd": true
    },
    "go": {
      "check_godoc": true
    }
  },
  "severity_thresholds": {
    "critical_fail": true,
    "high_warn": true,
    "medium_info": true,
    "low_skip": false
  },
  "auto_fix": {
    "enabled": true,
    "safe_only": true,
    "backup_docs": true
  }
}
```

## Integration with Existing Skills

| Skill | Integration Point |
|-------|-------------------|
| `continuous-learning-v2` | Learn documentation patterns per project, build instincts for common drift types |
| `context-budget` | Identify bloated or redundant documentation consuming context |
| `skill-comply` | Measure whether documentation standards are actually followed |
| `plankton-code-quality` | Add documentation drift as a quality gate alongside linting |
| `verification-loop` | Include doc-drift check in pre-PR verification |
| `tdd-workflow` | Ensure tests document behavior that matches code |

## Best Practices

1. **Run on every PR** — catch drift before it merges
2. **Auto-fix safe changes** — path updates, signature sync
3. **Manual review for critical** — API behavior changes need human judgment
4. **Track drift over time** — monitor documentation health trends
5. **Document the undocumented** — use coverage gaps as improvement backlog
6. **Keep examples executable** — prefer runnable code samples over static text
7. **Version your docs** — tie documentation to specific code versions

## Common Drift Patterns

### Pattern 1: The Silent Rename
```
Before: function calculateTotal(items, tax)
After:  function calculateTotal(items, tax, discounts=[])
Docs:   Still show 2-parameter version
Fix:    Update all documentation references
```

### Pattern 2: The Deprecated Lie
```
Code:   @deprecated("use newAuth() instead") - added 6 months ago
Docs:   Still recommends oldAuth() as primary method
Fix:    Update docs to show newAuth() as default, oldAuth() as legacy
```

### Pattern 3: The Phantom Feature
```
README: "Supports real-time notifications via WebSockets"
Code:   WebSocket handler removed in PR #234, never updated README
Fix:    Remove or mark feature as deprecated in docs
```

### Pattern 4: The Example That Never Was
```
Docs:   curl -X POST /api/v2/users -d '{"name":"test"}'
Code:   /api/v2/users requires auth header and different payload shape
Fix:    Update example to match actual API contract
```

---

*Documentation should be a living contract with your code, not a museum of past decisions.*