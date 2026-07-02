#!/usr/bin/env python3
"""Prepare folders and queue files for a Higgsfield storyboard image batch."""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List


FIELDS = [
    "cut_id",
    "story_beat",
    "subject",
    "action",
    "location",
    "wardrobe_props",
    "camera_framing",
    "lens_motion",
    "mood_lighting",
    "style_reference",
    "aspect_ratio",
    "constraints",
    "prompt_base",
    "negative_prompt",
]


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", value.strip()).strip("-").lower()
    return slug or "higgsfield-batch"


def normalize_cut_id(raw: Any, index: int) -> str:
    value = str(raw or "").strip()
    match = re.search(r"(\d+)", value)
    number = int(match.group(1)) if match else index
    return f"cut_{number:03d}"


def blank_cut(index: int = 1) -> Dict[str, str]:
    row = {field: "" for field in FIELDS}
    row["cut_id"] = normalize_cut_id("", index)
    row["aspect_ratio"] = "16:9"
    return row


def normalize_row(row: Dict[str, Any], index: int) -> Dict[str, str]:
    aliases = {
        "cut": "cut_id",
        "shot": "cut_id",
        "scene": "story_beat",
        "beat": "story_beat",
        "description": "story_beat",
        "visual": "story_beat",
        "props": "wardrobe_props",
        "wardrobe": "wardrobe_props",
        "camera": "camera_framing",
        "framing": "camera_framing",
        "lighting": "mood_lighting",
        "mood": "mood_lighting",
        "style": "style_reference",
        "ratio": "aspect_ratio",
        "avoid": "negative_prompt",
    }
    normalized = blank_cut(index)
    for key, value in row.items():
        clean_key = str(key).strip().lower().replace(" ", "_").replace("-", "_")
        target = aliases.get(clean_key, clean_key)
        if target in normalized and value is not None:
            normalized[target] = str(value).strip()
    normalized["cut_id"] = normalize_cut_id(normalized.get("cut_id"), index)
    if not normalized["prompt_base"]:
        normalized["prompt_base"] = build_prompt_stub(normalized)
    return normalized


def build_prompt_stub(row: Dict[str, str]) -> str:
    parts = [
        row.get("subject", ""),
        row.get("action", ""),
        row.get("location", ""),
        row.get("camera_framing", ""),
        row.get("lens_motion", ""),
        row.get("mood_lighting", ""),
        row.get("style_reference", ""),
        row.get("constraints", ""),
    ]
    return ", ".join(part for part in parts if part)


def load_storyboard(path: Path) -> List[Dict[str, str]]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = data.get("cuts", data.get("storyboard", []))
        if not isinstance(data, list):
            raise ValueError("JSON storyboard must be a list or contain a 'cuts' list.")
        return [normalize_row(item, index + 1) for index, item in enumerate(data)]
    if suffix in {".csv", ".tsv"}:
        delimiter = "\t" if suffix == ".tsv" else ","
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, delimiter=delimiter)
            return [normalize_row(row, index + 1) for index, row in enumerate(reader)]
    raise ValueError("Supported storyboard formats: .csv, .tsv, .json")


def write_csv(path: Path, rows: Iterable[Dict[str, str]], fields: List[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def write_template(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    example = blank_cut(1)
    example.update(
        {
            "story_beat": "Hero enters a neon convenience store at night.",
            "subject": "young courier wearing a red jacket",
            "action": "opens the glass door and looks back over their shoulder",
            "location": "small Seoul convenience store exterior",
            "camera_framing": "wide shot, eye-level, cinematic composition",
            "mood_lighting": "rainy night, neon reflections, soft contrast",
            "style_reference": "premium commercial storyboard frame",
        }
    )
    write_csv(path, [example], FIELDS)


def create_batch(cuts: List[Dict[str, str]], out_dir: Path, project_name: str, variants: int) -> None:
    project_dir = out_dir / slugify(project_name)
    cuts_dir = project_dir / "cuts"
    selected_dir = project_dir / "selected"
    sheets_dir = project_dir / "contact_sheets"
    selected_dir.mkdir(parents=True, exist_ok=True)
    sheets_dir.mkdir(parents=True, exist_ok=True)

    queue_rows: List[Dict[str, str]] = []
    selection_rows: List[Dict[str, str]] = []
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

    for cut in cuts:
        cut_dir = cuts_dir / cut["cut_id"]
        variants_dir = cut_dir / "variants"
        variants_dir.mkdir(parents=True, exist_ok=True)
        (cut_dir / "notes.md").write_text(
            "\n".join(
                [
                    f"# {cut['cut_id']}",
                    "",
                    f"- Story beat: {cut.get('story_beat', '')}",
                    f"- Prompt base: {cut.get('prompt_base', '')}",
                    f"- Negative prompt: {cut.get('negative_prompt', '')}",
                    f"- Aspect ratio: {cut.get('aspect_ratio', '')}",
                    "",
                    "## Generation Notes",
                    "",
                    "- ",
                ]
            ),
            encoding="utf-8",
        )
        for variant_index in range(variants):
            variant = letters[variant_index] if variant_index < len(letters) else str(variant_index + 1)
            queue_rows.append(
                {
                    "cut_id": cut["cut_id"],
                    "variant": variant,
                    "filename": f"{cut['cut_id']}_{variant}.png",
                    "aspect_ratio": cut.get("aspect_ratio", ""),
                    "prompt": cut.get("prompt_base", ""),
                    "negative_prompt": cut.get("negative_prompt", ""),
                    "status": "pending",
                    "higgsfield_url": "",
                    "notes": "",
                }
            )
        selection_rows.append(
            {
                "cut_id": cut["cut_id"],
                "selected_variant": "",
                "selected_filename": f"{cut['cut_id']}_selected.png",
                "score_story": "",
                "score_composition": "",
                "score_continuity": "",
                "score_technical": "",
                "score_production": "",
                "decision_note": "",
                "needs_regen": "",
            }
        )

    manifest = {
        "project_name": project_name,
        "variant_count": variants,
        "cut_count": len(cuts),
        "folders": {
            "cuts": "cuts",
            "selected": "selected",
            "contact_sheets": "contact_sheets",
        },
        "naming": {
            "variant": "cut_001_A.png",
            "selected": "cut_001_selected.png",
        },
    }
    (project_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    write_csv(project_dir / "storyboard_normalized.csv", cuts, FIELDS)
    write_csv(
        project_dir / "generation_queue.csv",
        queue_rows,
        [
            "cut_id",
            "variant",
            "filename",
            "aspect_ratio",
            "prompt",
            "negative_prompt",
            "status",
            "higgsfield_url",
            "notes",
        ],
    )
    write_csv(
        project_dir / "selection_log.csv",
        selection_rows,
        [
            "cut_id",
            "selected_variant",
            "selected_filename",
            "score_story",
            "score_composition",
            "score_continuity",
            "score_technical",
            "score_production",
            "decision_note",
            "needs_regen",
        ],
    )
    print(project_dir)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--storyboard", type=Path, help="Input .csv, .tsv, or .json storyboard.")
    parser.add_argument("--out", type=Path, default=Path("outputs"), help="Output parent directory.")
    parser.add_argument("--project-name", default="higgsfield-batch", help="Project folder name.")
    parser.add_argument("--variants", type=int, default=2, help="Variants per cut.")
    parser.add_argument("--template", type=Path, help="Write a CSV storyboard template and exit.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.template:
        write_template(args.template)
        print(args.template)
        return
    if not args.storyboard:
        raise SystemExit("Provide --storyboard or --template.")
    if args.variants < 1:
        raise SystemExit("--variants must be at least 1.")
    cuts = load_storyboard(args.storyboard)
    if not cuts:
        raise SystemExit("Storyboard contains no cuts.")
    create_batch(cuts, args.out, args.project_name, args.variants)


if __name__ == "__main__":
    main()
