#!/usr/bin/env python3
"""Documentation Drift Detector — Core Engine

Scans a codebase for mismatches between documentation and actual code.
No external dependencies — uses Python standard library only.
"""

import argparse
import ast
import json
import os
import re
import sys
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
from typing import Optional


class Severity(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    def sort_key(self):
        return {"critical": 0, "high": 1, "medium": 2, "low": 3}[self.value]


class DriftType(Enum):
    STALE_REFERENCE = "stale-reference"
    OUTDATED_EXAMPLE = "outdated-example"
    MISSING_DOCS = "missing-documentation"
    CONTRADICTORY_DOCS = "contradictory-docs"
    ORPHANED_DOCS = "orphaned-documentation"
    VERSION_MISMATCH = "version-mismatch"


@dataclass
class DriftFinding:
    file: str
    line: int
    severity: str
    drift_type: str
    documented: str
    actual: str
    impact: str
    auto_fixable: bool
    suggestion: str = ""


@dataclass
class DriftReport:
    files_scanned: int = 0
    docs_scanned: int = 0
    code_files_scanned: int = 0
    findings: list = field(default_factory=list)
    coverage_percentage: float = 0.0
    estimated_repair_minutes: int = 0


# ---------- Configuration ----------

DEFAULT_IGNORE_PATTERNS = [
    r"**/test/**",
    r"**/__tests__/**",
    r"**/*.test.*",
    r"**/vendor/**",
    r"**/node_modules/**",
    r"**/.git/**",
    r"**/dist/**",
    r"**/build/**",
]

DEFAULT_DOC_PATTERNS = [
    "README.md", "README.rst", "README.txt",
    "CHANGELOG.md", "CONTRIBUTING.md", "CONTRIBUTING.rst",
    "docs/", "documentation/", "wiki/",
    "docs/**/*.md", "docs/**/*.rst",
    "**/docstrings.py",
]

DEFAULT_CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx",
    ".go", ".rs", ".java", ".kt", ".kts",
    ".rb", ".php", ".cs", ".swift",
}


# ---------- Document Parsers ----------

def extract_doc_blocks(content: str, filepath: str) -> list[dict]:
    """Extract meaningful documentation blocks from markdown/text files."""
    blocks = []

    # Extract code examples
    code_blocks = re.finditer(r"```(?:\w+)?\n(.*?)```", content, re.DOTALL)
    for match in code_blocks:
        code = match.group(1).strip()
        line_num = content[:match.start()].count("\n") + 1
        blocks.append({
            "type": "code_example",
            "content": code,
            "line": line_num,
            "file": filepath,
        })

    # Extract function/method references
    func_refs = re.finditer(r"`(?:def |func |fn |class )?(\w+(?:\([^)]*\))?)`", content)
    for match in func_refs:
        ref = match.group(1)
        line_num = content[:match.start()].count("\n") + 1
        blocks.append({
            "type": "function_ref",
            "content": ref,
            "line": line_num,
            "file": filepath,
        })

    # Extract file path references
    path_refs = re.finditer(r"`((?:src|lib|app|pkg|internal|cmd)/[\w\-/.]+)`", content)
    for match in path_refs:
        path_ref = match.group(1)
        line_num = content[:match.start()].count("\n") + 1
        blocks.append({
            "type": "path_ref",
            "content": path_ref,
            "line": line_num,
            "file": filepath,
        })

    # Extract version references
    version_refs = re.finditer(r"(\d+\.\d+(?:\.\d+)?)\s*(?:\+|required|minimum|supported)", content)
    for match in version_refs:
        version = match.group(1)
        line_num = content[:match.start()].count("\n") + 1
        blocks.append({
            "type": "version_ref",
            "content": version,
            "line": line_num,
            "file": filepath,
        })

    # Extract deprecated markers
    deprecated_refs = re.finditer(r"[@#]deprecated[^\n]*", content)
    for match in deprecated_refs:
        deprecated = match.group(0)
        line_num = content[:match.start()].count("\n") + 1
        blocks.append({
            "type": "deprecated_ref",
            "content": deprecated,
            "line": line_num,
            "file": filepath,
        })

    return blocks


def extract_code_entities(content: str, filepath: str, extension: str) -> list[dict]:
    """Extract public API entities from code files."""
    entities = []

    if extension == ".py":
        entities.extend(_extract_python_entities(content, filepath))
    elif extension in (".js", ".ts", ".tsx", ".jsx"):
        entities.extend(_extract_js_entities(content, filepath))
    elif extension == ".go":
        entities.extend(_extract_go_entities(content, filepath))
    else:
        # Generic extraction for other languages
        entities.extend(_extract_generic_entities(content, filepath))

    return entities


def _extract_python_entities(content: str, filepath: str) -> list[dict]:
    """Extract Python functions, classes, and their signatures."""
    entities = []
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return entities

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            # Only public (not _private)
            if not node.name.startswith("_"):
                args = []
                for arg in node.args.args:
                    if arg.arg != "self":
                        args.append(arg.arg)

                # Check for docstring
                has_docstring = (
                    node.body
                    and isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, (ast.Constant, ast.Str))
                )

                entities.append({
                    "type": "function",
                    "name": node.name,
                    "signature": f"{node.name}({', '.join(args)})",
                    "has_docstring": has_docstring,
                    "line": node.lineno,
                    "file": filepath,
                })

        elif isinstance(node, ast.ClassDef):
            if not node.name.startswith("_"):
                has_docstring = (
                    node.body
                    and isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, (ast.Constant, ast.Str))
                )

                entities.append({
                    "type": "class",
                    "name": node.name,
                    "signature": f"class {node.name}",
                    "has_docstring": has_docstring,
                    "line": node.lineno,
                    "file": filepath,
                })

    return entities


def _extract_js_entities(content: str, filepath: str) -> list[dict]:
    """Extract JavaScript/TypeScript exports."""
    entities = []

    # Function exports
    export_funcs = re.finditer(
        r"export\s+(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)",
        content
    )
    for match in export_funcs:
        entities.append({
            "type": "function",
            "name": match.group(1),
            "signature": f"{match.group(1)}({match.group(2).strip()})",
            "has_docstring": _has_jsdoc(content, match.start()),
            "line": content[:match.start()].count("\n") + 1,
            "file": filepath,
        })

    # Class exports
    export_classes = re.finditer(r"export\s+class\s+(\w+)", content)
    for match in export_classes:
        entities.append({
            "type": "class",
            "name": match.group(1),
            "signature": f"class {match.group(1)}",
            "has_docstring": _has_jsdoc(content, match.start()),
            "line": content[:match.start()].count("\n") + 1,
            "file": filepath,
        })

    # Const exports (arrow functions, objects)
    export_consts = re.finditer(
        r"export\s+(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?\(?(\w[^)]*)\)?\s*=>",
        content
    )
    for match in export_consts:
        entities.append({
            "type": "function",
            "name": match.group(1),
            "signature": f"{match.group(1)}({match.group(2).strip()})",
            "has_docstring": _has_jsdoc(content, match.start()),
            "line": content[:match.start()].count("\n") + 1,
            "file": filepath,
        })

    return entities


def _has_jsdoc(content: str, position: int) -> bool:
    """Check if there's a JSDoc comment before the given position."""
    preceding = content[:position].rstrip()
    return preceding.endswith("*/")


def _extract_go_entities(content: str, filepath: str) -> list[dict]:
    """Extract Go exported functions and types."""
    entities = []

    # Exported functions (start with capital letter)
    func_pattern = re.finditer(
        r"func\s+(\([*\w]+\)\s+)?([A-Z]\w*)\s*\(",
        content
    )
    for match in func_pattern:
        name = match.group(2)
        entities.append({
            "type": "function",
            "name": name,
            "signature": f"func {name}",
            "has_docstring": _has_go_doc(content, match.start()),
            "line": content[:match.start()].count("\n") + 1,
            "file": filepath,
        })

    return entities


def _has_go_doc(content: str, position: int) -> bool:
    """Check if there's a GoDoc comment before the given position."""
    lines_before = content[:position].rstrip().split("\n")
    if lines_before:
        last_line = lines_before[-1].strip()
        return last_line.startswith("//")
    return False


def _extract_generic_entities(content: str, filepath: str) -> list[dict]:
    """Fallback extraction for other languages."""
    entities = []

    # Try to find function-like declarations
    func_pattern = re.finditer(
        r"(?:public\s+|private\s+|protected\s+)?(?:static\s+)?(?:final\s+)?"
        r"(?:void|int|string|bool|float|double|long|char|byte|short|auto|var)"
        r"\s+(\w+)\s*\(",
        content
    )
    for match in func_pattern:
        entities.append({
            "type": "function",
            "name": match.group(1),
            "signature": f"{match.group(1)}(...)",
            "has_docstring": False,
            "line": content[:match.start()].count("\n") + 1,
            "file": filepath,
        })

    return entities


# ---------- Detection Rules ----------

class DriftRule:
    """Base class for drift detection rules."""
    name = "base"
    severity = Severity.MEDIUM
    drift_type = DriftType.STALE_REFERENCE

    def check(self, doc_blocks: list[dict], code_entities: list[dict],
              file_map: dict[str, Path], config: dict) -> list[DriftFinding]:
        raise NotImplementedError


class StaleReferenceRule(DriftRule):
    """Detect references to files/functions that no longer exist."""
    name = "stale-reference"
    severity = Severity.MEDIUM
    drift_type = DriftType.STALE_REFERENCE

    def check(self, doc_blocks, code_entities, file_map, config):
        findings = []
        entity_names = {e["name"] for e in code_entities}

        for block in doc_blocks:
            if block["type"] == "path_ref":
                ref_path = block["content"]
                if ref_path not in file_map:
                    findings.append(DriftFinding(
                        file=block["file"],
                        line=block["line"],
                        severity=self.severity.value,
                        drift_type=self.drift_type.value,
                        documented=f"Referenced path: {ref_path}",
                        actual="Path does not exist in codebase",
                        impact="Readers will follow broken links",
                        auto_fixable=True,
                        suggestion=f"Update or remove reference to '{ref_path}'",
                    ))
            elif block["type"] == "function_ref":
                # Simplified: just check if the function name exists in entities
                ref_name = block["content"].split("(")[0]
                if ref_name and ref_name not in entity_names:
                    findings.append(DriftFinding(
                        file=block["file"],
                        line=block["line"],
                        severity=self.severity.value,
                        drift_type=self.drift_type.value,
                        documented=f"Referenced function: {block['content']}",
                        actual="Function not found in codebase exports",
                        impact="Code examples may fail",
                        auto_fixable=True,
                        suggestion=f"Verify function '{block['content']}' exists or update docs",
                    ))

        return findings


class OutdatedExampleRule(DriftRule):
    """Detect code examples that don't match actual API signatures."""
    name = "outdated-example"
    severity = Severity.HIGH
    drift_type = DriftType.OUTDATED_EXAMPLE

    def check(self, doc_blocks, code_entities, file_map, config):
        findings = []
        code_entity_map = {e["name"]: e for e in code_entities}

        for block in doc_blocks:
            if block["type"] == "code_example":
                # Extract function calls from code blocks
                func_calls = re.findall(r"(\w+)\s*\(", block["content"])
                for call in func_calls:
                    if call in code_entity_map:
                        entity = code_entity_map[call]
                        # Check if the example's usage matches the signature
                        call_pattern = re.search(rf"{re.escape(call)}\s*\(([^)]*)\)", block["content"])
                        if call_pattern:
                            args_in_example = [a.strip() for a in call_pattern.group(1).split(",") if a.strip()]
                            sig_args = entity["signature"].count(",") + 1 if "(" in entity["signature"] else 0

                            if len(args_in_example) != sig_args and sig_args > 0:
                                findings.append(DriftFinding(
                                    file=block["file"],
                                    line=block["line"],
                                    severity=self.severity.value,
                                    drift_type=self.drift_type.value,
                                    documented=f"Example call: {call}({', '.join(args_in_example)})",
                                    actual=f"Actual signature: {entity['signature']}",
                                    impact="Example will fail when copied",
                                    auto_fixable=True,
                                    suggestion=f"Update example to match signature: {entity['signature']}",
                                ))

        return findings


class MissingDocsRule(DriftRule):
    """Detect public APIs without documentation."""
    name = "missing-documentation"
    severity = Severity.LOW
    drift_type = DriftType.MISSING_DOCS

    def check(self, doc_blocks, code_entities, file_map, config):
        findings = []
        documented_names = {b["content"].split("(")[0] for b in doc_blocks
                          if b["type"] in ("function_ref", "deprecated_ref")}

        for entity in code_entities:
            if entity["type"] == "function" and not entity.get("has_docstring", False):
                if entity["name"] not in documented_names:
                    findings.append(DriftFinding(
                        file=entity["file"],
                        line=entity["line"],
                        severity=self.severity.value,
                        drift_type=self.drift_type.value,
                        documented="No documentation found",
                        actual=f"Public {entity['type']}: {entity['name']}",
                        impact="Developers won't know how to use this API",
                        auto_fixable=False,
                        suggestion=f"Add docstring/JSDoc for {entity['name']}",
                    ))

        return findings


class VersionMismatchRule(DriftRule):
    """Detect version requirement mismatches between docs and config files."""
    name = "version-mismatch"
    severity = Severity.MEDIUM
    drift_type = DriftType.VERSION_MISMATCH

    def check(self, doc_blocks, code_entities, file_map, config):
        findings = []

        # Look for version mentions in README
        for block in doc_blocks:
            if block["type"] == "version_ref":
                doc_version = block["content"]
                # Check against pyproject.toml, package.json, go.mod, etc.
                config_file = file_map.get("pyproject.toml") or file_map.get("package.json") or file_map.get("go.mod")
                if config_file:
                    try:
                        content = config_file.read_text(encoding="utf-8")
                        # Extract version from config
                        version_match = re.search(r'"?version"?\s*[:=]\s*"([^"]+)"', content)
                        if version_match:
                            actual_version = version_match.group(1)
                            if doc_version != actual_version.split("+")[0].split("-")[0]:
                                findings.append(DriftFinding(
                                    file=block["file"],
                                    line=block["line"],
                                    severity=self.severity.value,
                                    drift_type=self.drift_type.value,
                                    documented=f"Docs mention version: {doc_version}",
                                    actual=f"Config says: {actual_version}",
                                    impact="Confusing version requirements",
                                    auto_fixable=True,
                                    suggestion=f"Update docs to match version {actual_version}",
                                ))
                    except (OSError, UnicodeDecodeError):
                        pass

        return findings


class DeprecatedFeatureRule(DriftRule):
    """Detect deprecated features still documented as primary."""
    name = "deprecated-feature"
    severity = Severity.CRITICAL
    drift_type = DriftType.CONTRADICTORY_DOCS

    def check(self, doc_blocks, code_entities, file_map, config):
        findings = []

        for block in doc_blocks:
            if block["type"] == "deprecated_ref":
                deprecated_text = block["content"]
                # Check if this deprecated feature is still presented as primary usage
                findings.append(DriftFinding(
                    file=block["file"],
                    line=block["line"],
                    severity=self.severity.value,
                    drift_type=self.drift_type.value,
                    documented=f"Deprecated marker: {deprecated_text}",
                    actual="Feature is deprecated or removed",
                    impact="Users may use deprecated APIs",
                    auto_fixable=False,
                    suggestion=f"Review if {deprecated_text} should be removed or marked as legacy",
                ))

        return findings


# ---------- Main Scanner ----------

def scan_repository(scan_dir: Path, config: dict) -> DriftReport:
    """Scan a repository for documentation drift."""
    report = DriftReport()
    file_map: dict[str, Path] = {}
    doc_blocks: list[dict] = []
    code_entities: list[dict] = []

    # Build file map
    ignore_patterns = config.get("ignore_patterns", DEFAULT_IGNORE_PATTERNS)
    for root, dirs, files in os.walk(scan_dir):
        # Skip ignored directories
        dirs[:] = [d for d in dirs if not any(
            re.match(p.replace("**/", "").replace("/", r"[/\\]"), d)
            for p in ignore_patterns
        )]

        for filename in files:
            filepath = Path(root) / filename
            rel_path = str(filepath.relative_to(scan_dir))

            # Check ignore patterns
            if any(re.match(p.replace("**", ".*").replace("/", r"[/\\]"), rel_path)
                   for p in ignore_patterns):
                continue

            file_map[rel_path] = filepath

    # Scan documentation files
    doc_files = [f for f in file_map.values()
                 if f.name.lower().startswith(("readme", "contributing", "changelog"))
                 or f.parent.name in ("docs", "documentation", "wiki")
                 or f.suffix in (".md", ".rst", ".txt")]

    for doc_file in doc_files:
        try:
            content = doc_file.read_text(encoding="utf-8")
            report.docs_scanned += 1
            report.files_scanned += 1
            rel_path = str(doc_file.relative_to(scan_dir))
            doc_blocks.extend(extract_doc_blocks(content, rel_path))
        except (OSError, UnicodeDecodeError):
            continue

    # Scan code files
    code_files = [f for f in file_map.values()
                  if f.suffix in DEFAULT_CODE_EXTENSIONS]

    for code_file in code_files:
        try:
            content = code_file.read_text(encoding="utf-8")
            report.code_files_scanned += 1
            report.files_scanned += 1
            rel_path = str(code_file.relative_to(scan_dir))
            code_entities.extend(extract_code_entities(content, rel_path, code_file.suffix))
        except (OSError, UnicodeDecodeError):
            continue

    # Run detection rules
    rules = [
        StaleReferenceRule(),
        OutdatedExampleRule(),
        MissingDocsRule(),
        VersionMismatchRule(),
        DeprecatedFeatureRule(),
    ]

    for rule in rules:
        rule_findings = rule.check(doc_blocks, code_entities, file_map, config)
        report.findings.extend(rule_findings)

    # Sort findings by severity
    report.findings.sort(key=lambda f: next(
        (s for s in Severity if s.value == f.severity), Severity.LOW
    ).sort_key())

    # Calculate coverage
    total_code_entities = len(code_entities)
    documented_entities = len([e for e in code_entities
                              if e.get("has_docstring", False)])
    report.coverage_percentage = (
        (documented_entities / total_code_entities * 100)
        if total_code_entities > 0 else 0
    )

    # Estimate repair time (rough: 3 min per finding)
    report.estimated_repair_minutes = len(report.findings) * 3

    return report


def format_report(report: DriftReport, fmt: str = "text") -> str:
    """Format the drift report for output."""
    if fmt == "json":
        return json.dumps(asdict(report), indent=2)

    # Text format
    lines = [
        "Documentation Drift Report",
        "═" * 40,
        "",
        f"Files scanned: {report.files_scanned}",
        f"  - Documentation files: {report.docs_scanned}",
        f"  - Code files: {report.code_files_scanned}",
        f"Drifts found: {len(report.findings)}",
    ]

    # Count by severity
    severity_counts = {}
    for finding in report.findings:
        severity_counts[finding.severity] = severity_counts.get(finding.severity, 0) + 1

    if severity_counts:
        counts_str = ", ".join(
            f"{count} {sev.capitalize()}"
            for sev, count in sorted(severity_counts.items())
        )
        lines.append(f"  ({counts_str})")

    lines.append("")

    for finding in report.findings:
        lines.append(f"{finding.severity.upper()}: {finding.file}:{finding.line}")
        lines.append(f"  Documented: {finding.documented}")
        lines.append(f"  Actual:     {finding.actual}")
        lines.append(f"  Impact:     {finding.impact}")
        if finding.suggestion:
            lines.append(f"  Fix:        {finding.suggestion}")
        lines.append("")

    lines.append(f"Documentation coverage: {report.coverage_percentage:.0f}%")
    lines.append(f"Estimated repair time: {report.estimated_repair_minutes} minutes")

    return "\n".join(lines)


def should_fail(report: DriftReport, fail_on: str) -> bool:
    """Determine if the scan should exit with non-zero status."""
    fail_severity = Severity(fail_on) if fail_on in [s.value for s in Severity] else None
    if fail_severity is None:
        return False
    return any(
        Severity(f.severity) <= fail_severity
        for f in report.findings
    )


# ---------- CLI Entry Point ----------

def main():
    parser = argparse.ArgumentParser(
        description="Documentation Drift Detector — find mismatches between code and docs"
    )
    parser.add_argument("--scan-dir", default=".", help="Directory to scan (default: current)")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    parser.add_argument("--fail-on", choices=["critical", "high", "medium", "low"],
                       help="Exit non-zero if findings at this severity or above")
    parser.add_argument("--type", nargs="+",
                       choices=["stale-references", "outdated-examples",
                               "missing-documentation", "contradictory-docs",
                               "orphaned-documentation", "version-mismatch"],
                       help="Focus on specific drift types")
    parser.add_argument("--config", help="Path to config JSON file")
    parser.add_argument("--paths", nargs="+", help="Specific paths to scan")

    args = parser.parse_args()

    # Load config
    config = {}
    if args.config:
        try:
            with open(args.config, "r", encoding="utf-8") as f:
                config = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            print(f"Warning: Could not load config: {e}", file=sys.stderr)

    scan_dir = Path(args.scan_dir).resolve()
    if not scan_dir.exists():
        print(f"Error: Scan directory '{scan_dir}' does not exist", file=sys.stderr)
        sys.exit(1)

    report = scan_repository(scan_dir, config)

    # Output report
    output = format_report(report, fmt=args.format)
    print(output)

    # Exit code
    if args.fail_on and should_fail(report, args.fail_on):
        sys.exit(1)


if __name__ == "__main__":
    main()