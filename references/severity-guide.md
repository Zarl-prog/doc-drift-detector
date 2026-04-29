# Severity Classification Guide

## Critical

**API docs contradict actual behavior — will cause runtime bugs**

- Documented function signature differs from actual implementation in a breaking way
- API endpoint documented with wrong HTTP method or path that returns 404
- Authentication flow described incorrectly, leading to auth failures
- Security-critical behavior documented incorrectly (e.g., "data is encrypted" when it isn't)

**Response time:** Must be fixed before next release or PR merge.

---

## High

**Examples don't work when copied — broken developer experience**

- Code snippets in README/docs fail when pasted into a project
- CLI commands missing required flags or using deprecated syntax
- Configuration examples with invalid keys or wrong data types
- Import statements referencing modules that were moved or renamed

**Response time:** Should be fixed within 1-2 weeks.

---

## Medium

**References to renamed/moved code — confusing but not breaking**

- Documentation links to files that were moved (would 404 on click)
- Function/class names changed but docs use old names
- Version numbers in docs don't match actual package versions
- Deprecated features still documented without clear migration path

**Response time:** Fix when convenient, typically during next doc update cycle.

---

## Low

**Missing optional documentation — gaps that don't break usage**

- Public functions without docstrings or JSDoc comments
- Features that work correctly but aren't documented anywhere
- Edge cases or advanced usage not covered in docs
- Configuration options without explanations

**Response time:** Add to documentation backlog, address in dedicated doc sprint.

---

## Scoring Formula

Each finding gets a composite score:
```
score = severity_weight × impact_multiplier × exposure_factor
```

Where:
- `severity_weight`: Critical=10, High=7, Medium=4, Low=1
- `impact_multiplier`: How many users affected (1.0-2.0)
- `exposure_factor`: How prominent the doc is (README=1.5, wiki=1.2, inline comment=1.0)
