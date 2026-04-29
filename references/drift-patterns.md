# Common Documentation Drift Patterns

A catalog of real-world drift patterns this skill detects.

## 1. The Silent Rename

Code is refactored but documentation retains old names.

```python
# Before (documented)
def calculate_total(items, tax): ...

# After (actual code)  
def calculate_total(items, tax, discounts=None): ...
```

**Impact:** API consumers write code that fails at runtime.
**Detection:** Signature verification rule compares doc references to actual function signatures.

## 2. The Deprecated Lie

A function is marked `@deprecated` but docs still present it as the primary method.

```markdown
## Authentication
Call `oldAuth(username, password)` to log in.
```

```python
@deprecated("use newAuth() instead")
def oldAuth(username, password): ...

def newAuth(credentials): ...
```

**Impact:** Users adopt deprecated patterns that may break in future versions.
**Detection:** Deprecated feature rule flags `@deprecated` markers in code and checks if docs promote them.

## 3. The Phantom Feature

Documentation describes features that were removed or never implemented.

```markdown
## Real-time Notifications
Supports WebSocket connections for live updates...
```

**Reality:** WebSocket handler removed in PR #234, never updated README.

**Impact:** Users expect non-existent functionality.
**Detection:** Stale reference rule checks if documented features exist in code.

## 4. The Example That Never Was

Code examples in documentation use incorrect API signatures.

```markdown
curl -X POST /api/v2/users -d '{"name":"test"}'
```

**Reality:** `/api/v2/users` requires Authorization header and different payload shape.

**Impact:** Copy-pasted examples fail, causing developer frustration.
**Detection:** Outdated example rule parses code blocks and compares function calls to actual signatures.

## 5. The Version Gap

Documentation references outdated version requirements.

```markdown
Requires Python 3.8+ and Node 14+
```

**Reality:** `pyproject.toml` requires Python 3.10+, `package.json` requires Node 18+.

**Impact:** Developers may use incompatible toolchains.
**Detection:** Version mismatch rule compares version mentions in docs to actual config files.

## 6. The Orphaned Section

Entire documentation sections for features that no longer exist.

```markdown
## Legacy Import System
To import data from the old system...
```

**Reality:** Legacy import system was removed 6 months ago.

**Impact:** Confuses new developers, wastes time on non-existent features.
**Detection:** Orphaned docs rule scans for sections referencing removed code paths.
