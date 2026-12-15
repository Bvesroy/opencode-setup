#!/usr/bin/env python3
"""gitsy presentation.py - Professional Open-Source Presentation Engine.

Evaluates what visual assets a project needs based on its project type in
learning/knowledge-base.json, and audits existing docs/assets/ and README
images for file existence, size (<500KB for PNG/JPG), alt-text accessibility,
SVG XML validity, and zero fake screenshots/badges.

Usage:
  python3 scripts/run.py presentation.py --project . [--out presentation.json]
"""

from __future__ import annotations

import _bootstrap  # noqa: F401
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from discoverability import (
    classify_project_category,
    extract_source_signals,
    load_knowledge_base,
)
from gitsy_common import (
    die,
    emit,
    human_size,
    parser,
    read_text,
    rel,
    resolve_project_path,
)
from project_scan import scan

MAX_RASTER_BYTES = 500 * 1024  # 500 KB
RASTER_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
FAKE_IMAGE_HOSTS = (
    "via.placeholder.com",
    "placehold.it",
    "placehold.co",
    "dummyimage.com",
    "picsum.photos",
    "lorempixel.com",
)
GENERIC_ALT_TEXTS = {"image", "img", "screenshot", "photo", "picture", "logo", "icon", "banner", ""}


def _validate_svg(path: Path) -> dict:
    """Verify SVG is well-formed XML with <svg> root, dimensions/viewBox, and no <script>."""
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
        elem = ET.fromstring(raw)
    except ET.ParseError as exc:
        return {"valid": False, "error": f"Invalid SVG XML: {exc}"}

    tag = elem.tag.split("}")[-1].lower()
    if tag != "svg":
        return {"valid": False, "error": f"Root element is <{tag}>, expected <svg>"}

    has_dims = bool(elem.attrib.get("viewBox") or (elem.attrib.get("width") and elem.attrib.get("height")))
    has_script = any(node.tag.split("}")[-1].lower() == "script" for node in elem.iter())
    if has_script:
        return {"valid": False, "error": "SVG contains <script> element"}

    return {
        "valid": True,
        "has_dimensions": has_dims,
        "width": elem.attrib.get("width", ""),
        "height": elem.attrib.get("height", ""),
        "viewBox": elem.attrib.get("viewBox", ""),
        "has_aria_label": bool(elem.attrib.get("aria-label")),
    }


def _required_visuals_for_category(category: str, kb_strategy: dict) -> list[dict]:
    visuals = [
        {
            "kind": "svg-logo",
            "recommended_path": "docs/assets/logo.svg",
            "required": False,
            "why": "Clean vector project mark for README header",
        },
        {
            "kind": "social-preview",
            "recommended_path": "docs/assets/social-preview.svg",
            "dimensions": "1280x640",
            "required": True,
            "why": "GitHub social preview / OpenGraph card (1280x640)",
        },
        {
            "kind": "architecture-diagram",
            "recommended_path": "docs/assets/architecture.svg",
            "required": True,
            "why": "Visualizes module boundaries and data flow",
        },
    ]

    if category in ("cli", "dev-tool", "ai-agent"):
        visuals.append({
            "kind": "cli-demo-svg",
            "recommended_path": "docs/assets/cli-demo.svg",
            "required": True,
            "why": "Real terminal command output captured as lightweight SVG",
        })

    if category in ("web-app", "desktop-app", "robotics"):
        visuals.append({
            "kind": "real-screenshot",
            "recommended_path": "docs/assets/screenshots/main.png",
            "required": True,
            "why": "Real captured UI/viewport screenshot (<500KB PNG/JPG)",
        })

    for rec in kb_strategy.get("recommended_visuals", []):
        visuals.append({
            "kind": "knowledge-base-recommendation",
            "recommended_path": "",
            "required": False,
            "why": rec,
        })
    return visuals


def _extract_readme_images(root: Path) -> list[dict]:
    readme = next(
        (root / n for n in ("README.md", "readme.md") if (root / n).is_file()),
        None,
    )
    if not readme:
        return []

    text = read_text(readme, limit=200000)
    images: list[dict] = []

    # Markdown images: ![alt](src)
    for m in re.finditer(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)", text):
        images.append({
            "syntax": "markdown",
            "alt": m.group(1).strip(),
            "src": m.group(2).strip(),
        })

    # HTML <img> tags
    for m in re.finditer(r"<img\b([^>]+)>", text, flags=re.IGNORECASE):
        attrs = m.group(1)
        src_m = re.search(r'src=["\']([^"\']+)["\']', attrs, flags=re.IGNORECASE)
        alt_m = re.search(r'alt=["\']([^"\']*)["\']', attrs, flags=re.IGNORECASE)
        if src_m:
            images.append({
                "syntax": "html",
                "alt": alt_m.group(1).strip() if alt_m else "",
                "src": src_m.group(1).strip(),
            })

    return images


def audit_presentation(root: Path, category_override: str = "") -> dict:
    """Audit visual presentation requirements and existing assets."""
    scan_data = scan(root)
    source_signals = extract_source_signals(root, scan_data)
    detected_cat, _ = classify_project_category(scan_data, source_signals)
    category = category_override or detected_cat

    kb = load_knowledge_base()
    kb_strategy = (kb.get("project_types") or {}).get(category, {})
    required_visuals = _required_visuals_for_category(category, kb_strategy)

    findings: list[dict] = []
    existing_assets: list[dict] = []

    assets_dir = root / "docs" / "assets"
    if assets_dir.is_dir():
        for path in sorted(assets_dir.rglob("*")):
            if not path.is_file() or path.name == ".DS_Store":
                continue
            size = path.stat().st_size
            ext = path.suffix.lower()
            entry: dict = {
                "path": rel(root, path),
                "bytes": size,
                "human_size": human_size(size),
                "ext": ext,
            }
            if ext in (".png", ".jpg", ".jpeg"):
                oversize = size > MAX_RASTER_BYTES
                entry["under_500kb"] = not oversize
                if oversize:
                    findings.append({
                        "severity": "medium",
                        "kind": "oversized_image",
                        "path": entry["path"],
                        "detail": f"Raster image is {human_size(size)} (> 500 KB limit)",
                        "fix": f"Compress or resize {entry['path']} below 500 KB.",
                    })
            elif ext == ".svg":
                svg_info = _validate_svg(path)
                entry["svg"] = svg_info
                if not svg_info.get("valid"):
                    findings.append({
                        "severity": "high",
                        "kind": "invalid_svg",
                        "path": entry["path"],
                        "detail": svg_info.get("error", "Invalid SVG"),
                        "fix": f"Fix XML structure in {entry['path']}.",
                    })
            existing_assets.append(entry)

    # Audit README image references
    readme_images = _extract_readme_images(root)
    audited_readme_images: list[dict] = []
    for img in readme_images:
        src = img["src"]
        alt = img["alt"]
        is_external = src.startswith(("http://", "https://"))
        is_badge = "shields.io" in src or "badge" in src.lower() or "actions/workflows" in src
        record = {
            **img,
            "is_external": is_external,
            "is_badge": is_badge,
            "exists": None,
            "alt_accessible": alt.lower() not in GENERIC_ALT_TEXTS and len(alt) >= 4,
        }

        if not record["alt_accessible"]:
            findings.append({
                "severity": "medium",
                "kind": "missing_alt_text",
                "path": src,
                "detail": f"Image alt text {alt!r} is empty or non-descriptive",
                "fix": "Provide descriptive alt text explaining what the image shows.",
            })

        if is_external:
            lowered_src = src.lower()
            if any(host in lowered_src for host in FAKE_IMAGE_HOSTS):
                findings.append({
                    "severity": "high",
                    "kind": "placeholder_image",
                    "path": src,
                    "detail": "Placeholder image service detected in README",
                    "fix": "Replace placeholder image with a real screenshot or SVG asset.",
                })
            wf_m = re.search(r"actions/workflows/([A-Za-z0-9_.-]+\.ya?ml)", src)
            if wf_m and not (root / ".github" / "workflows" / wf_m.group(1)).exists():
                findings.append({
                    "severity": "high",
                    "kind": "fake_badge",
                    "path": src,
                    "detail": f"Badge references missing workflow '{wf_m.group(1)}'",
                    "fix": "Remove broken workflow badge or add the matching workflow file.",
                })
        else:
            clean_src = src.split("#", 1)[0].split("?", 1)[0]
            target = (root / clean_src).resolve()
            exists = target.is_file()
            record["exists"] = exists
            if not exists:
                findings.append({
                    "severity": "high",
                    "kind": "broken_image_path",
                    "path": src,
                    "detail": f"Referenced local image '{src}' does not exist",
                    "fix": f"Generate or add '{src}' or fix the path in README.md.",
                })
            else:
                size = target.stat().st_size
                record["bytes"] = size
                if target.suffix.lower() in (".png", ".jpg", ".jpeg") and size > MAX_RASTER_BYTES:
                    findings.append({
                        "severity": "medium",
                        "kind": "oversized_image",
                        "path": src,
                        "detail": f"Referenced image is {human_size(size)} (> 500 KB limit)",
                        "fix": f"Compress {src} below 500 KB.",
                    })
                elif target.suffix.lower() == ".svg":
                    svg_info = _validate_svg(target)
                    record["svg"] = svg_info
                    if not svg_info.get("valid"):
                        findings.append({
                            "severity": "high",
                            "kind": "invalid_svg",
                            "path": src,
                            "detail": svg_info.get("error", "Invalid SVG"),
                            "fix": f"Repair invalid SVG XML at {src}.",
                        })

        audited_readme_images.append(record)

    # Check which required visuals are missing
    existing_paths = {a["path"] for a in existing_assets}
    recommendations: list[str] = []
    for req in required_visuals:
        rec_path = req.get("recommended_path")
        if req.get("required") and rec_path and rec_path not in existing_paths:
            if req["kind"] == "real-screenshot":
                has_any_raster = any(a["ext"] in RASTER_EXTS for a in existing_assets)
                if has_any_raster:
                    continue
            recommendations.append(f"Missing recommended {req['kind']} ({rec_path}): {req['why']}")

    high_count = sum(1 for f in findings if f["severity"] in ("blocker", "high"))
    med_count = sum(1 for f in findings if f["severity"] == "medium")
    score = max(0, 100 - high_count * 20 - med_count * 10 - len(recommendations) * 8)
    status = "PASS" if (high_count == 0 and score >= 75) else ("WARN" if score >= 45 else "FAIL")

    return {
        "project_root": str(root),
        "project_category": category,
        "status": status,
        "score": score,
        "required_visuals": required_visuals,
        "existing_assets": existing_assets,
        "readme_images": audited_readme_images,
        "findings": findings,
        "recommendations": recommendations,
    }


def main(argv=None) -> int:
    ap = parser(description="gitsy Professional Open-Source Presentation Engine")
    ap.add_argument("--project", default=None, help="Path or name of the project directory")
    ap.add_argument("--category", default="", help="Optional project category override")
    ap.add_argument("--out", default="", help="Write JSON output to this path as well as stdout")
    args = ap.parse_args(argv)

    root = resolve_project_path(args.project)
    if not root.is_dir():
        die(f"project directory not found: {root}")

    report = audit_presentation(root, category_override=args.category)
    emit(report, args.out or None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
