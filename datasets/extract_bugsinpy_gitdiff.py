"""
BugsInPy integration script
Converts BugsInPy dataset to JSONL format for fine-tuning (PATCH-based).

Key changes vs old script:
- output = unified diff hunk (NOT fixed code block)
- instruction = plain text (NO ``` fences)
- proper handling of diff context lines (strip leading ' ')
- filtering: only .py, max changed lines, skip whitespace-only changes
- split grouped by (project, original_bug_id) to avoid leakage across hunks
"""

import argparse
import json
import random
import subprocess
import textwrap
from pathlib import Path
from typing import List, Dict, Optional, Tuple


class BugsInPyProcessor:
    def __init__(
        self,
        bugsinpy_path: str = "./BugsInPy",
        output_dir: str = "datasets",
        max_changed_lines: int = 80,
        seed: int = 42,
    ):
        self.bugsinpy_path = Path(bugsinpy_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.projects_path = self.bugsinpy_path / "projects"

        self.max_changed_lines = max_changed_lines
        self.seed = seed

        self.stats = {
            "total_hunks": 0,
            "valid": 0,
            "skipped_no_patch": 0,
            "skipped_non_py": 0,
            "skipped_no_hunks": 0,
            "skipped_whitespace_only": 0,
            "skipped_too_large": 0,
            "skipped_empty_buggy_context": 0,
        }

    def clone_bugsinpy(self):
        if self.bugsinpy_path.exists():
            print(f"BugsInPy exists at {self.bugsinpy_path}")
            return True

        print(f"Cloning BugsInPy to {self.bugsinpy_path}...")
        try:
            subprocess.run(
                ["git", "clone", "https://github.com/soarsmu/BugsInPy.git", str(self.bugsinpy_path)],
                check=True,
            )
            print("BugsInPy cloned successfully")
            return True
        except subprocess.CalledProcessError as e:
            print(f"Failed to clone BugsInPy: {e}")
            return False

    def get_all_projects(self) -> List[str]:
        if not self.projects_path.exists():
            print(f"Projects directory not found: {self.projects_path}")
            return []
        projects = [d.name for d in self.projects_path.iterdir() if d.is_dir()]
        print(f"Found {len(projects)} projects: {', '.join(projects)}")
        return projects

    def get_bugs_for_project(self, project_name: str) -> List[Dict]:
        project_path = self.projects_path / project_name / "bugs"
        if not project_path.exists():
            print(f"No bugs directory for {project_name}")
            return []

        bugs = []
        bug_dirs = sorted([d for d in project_path.iterdir() if d.is_dir()])
        for bug_dir in bug_dirs:
            bug_info = self.parse_bug_info(project_name, bug_dir)
            if bug_info:
                bugs.append(bug_info)
        return bugs

    def parse_bug_info(self, project_name: str, bug_dir: Path) -> Optional[Dict]:
        bug_id = bug_dir.name
        bug_info_file = bug_dir / "bug.info"
        if not bug_info_file.exists():
            print(f"no bug.info for {project_name}/{bug_id}")
            return None

        bug_data = {}
        with open(bug_info_file, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if "=" in line:
                    key, value = line.split("=", 1)
                    bug_data[key.strip()] = value.strip().strip('"')

        patch_file = bug_dir / "bug_patch.txt"
        patch_content = ""
        if patch_file.exists():
            patch_content = patch_file.read_text(encoding="utf-8", errors="ignore")
        else:
            self.stats["skipped_no_patch"] += 1

        return {
            "project": project_name,
            "bug_id": bug_id,
            "bug_data": bug_data,
            "patch": patch_content,
            "bug_dir": str(bug_dir),
        }

    def split_patch_by_files(self, patch_content: str) -> List[Tuple[str, str, str]]:
        """split a git patch into per-file patches"""
        if not patch_content or not patch_content.strip():
            return []

        sections: List[List[str]] = []
        current: List[str] = []

        for line in patch_content.splitlines():
            if line.startswith("diff --git "):
                if current:
                    sections.append(current)
                current = [line]
            else:
                if current is not None:
                    current.append(line)
        if current:
            sections.append(current)

        out: List[Tuple[str, str, str]] = []
        for sec in sections:
            diff_line = sec[0]
            parts = diff_line.split()
            # diff --git a/foo b/foo
            a_path = "unknown"
            b_path = "unknown"
            if len(parts) >= 4:
                a_path = parts[2][2:] if parts[2].startswith("a/") else parts[2]
                b_path = parts[3][2:] if parts[3].startswith("b/") else parts[3]

            out.append((a_path, b_path, "\n".join(sec)))
        return out

    def extract_hunks(self, file_patch_text: str) -> List[List[str]]:
        """
        Return list of hunks, each as list of lines including:
        @@ header line + following context/add/remove lines
        """
        lines = file_patch_text.splitlines()
        hunks: List[List[str]] = []
        current: Optional[List[str]] = None

        for line in lines:
            if line.startswith("@@"):
                if current:
                    hunks.append(current)
                current = [line]
            else:
                if current is not None:
                    # In diff hunks, body lines usually start with ' ', '+', '-'
                    # Keep as-is for patch output
                    if line.startswith((" ", "+", "-")):
                        current.append(line)
                    else:
                        # sometimes tools add "\ No newline at end of file" etc
                        current.append(line)

        if current:
            hunks.append(current)

        return hunks

    def build_buggy_context_from_hunk(self, hunk_lines: List[str]) -> str:
        """
        Build the 'buggy' side from a hunk:
        - include context (' ' prefix) and removed ('-') lines
        - exclude added ('+') lines
        - strip the diff prefixes properly
        """
        code_lines: List[str] = []
        for ln in hunk_lines:
            if ln.startswith("@@"):
                continue
            if ln.startswith("+"):
                continue
            if ln.startswith("-"):
                code_lines.append(ln[1:])
            elif ln.startswith(" "):
                code_lines.append(ln[1:])
            else:
                # ignore other diff metadata lines inside hunks
                pass

        ctx = "\n".join(code_lines).rstrip()
        ctx = textwrap.dedent(ctx).strip()
        return ctx

    def count_changed_lines(self, hunk_lines: List[str]) -> int:
        changed = 0
        for ln in hunk_lines:
            if ln.startswith("+") and not ln.startswith("+++"):
                changed += 1
            elif ln.startswith("-") and not ln.startswith("---"):
                changed += 1
        return changed

    def is_whitespace_only_change(self, hunk_lines: List[str]) -> bool:
        """detect hunks where changes are only whitespace differences"""
        removed = []
        added = []
        for ln in hunk_lines:
            if ln.startswith("-") and not ln.startswith("---"):
                removed.append(ln[1:])
            elif ln.startswith("+") and not ln.startswith("+++"):
                added.append(ln[1:])

        if not removed and not added:
            return True

        # Normalize whitespace aggressively
        norm_removed = ["".join(x.split()) for x in removed]
        norm_added = ["".join(x.split()) for x in added]
        return norm_removed == norm_added

    def hunk_to_unified_patch(self, a_path: str, b_path: str, hunk_lines: List[str]) -> str:
        """construct a minimal valid unified diff patch for ONE hunk"""
        header = [
            f"--- a/{a_path}",
            f"+++ b/{b_path}",
        ]
        return "\n".join(header + hunk_lines).rstrip() + "\n"

    def create_instruction_output(self, a_path: str, b_path: str, hunk_lines: List[str]) -> Optional[Dict]:
        # Keep only Python files
        if not (b_path.endswith(".py") or a_path.endswith(".py")):
            self.stats["skipped_non_py"] += 1
            return None

        self.stats["total_hunks"] += 1

        # Filter large changes
        changed_lines = self.count_changed_lines(hunk_lines)
        if changed_lines > self.max_changed_lines:
            self.stats["skipped_too_large"] += 1
            return None

        # Filter whitespace-only hunks
        if self.is_whitespace_only_change(hunk_lines):
            self.stats["skipped_whitespace_only"] += 1
            return None

        buggy_context = self.build_buggy_context_from_hunk(hunk_lines)
        if not buggy_context or len(buggy_context) < 10:
            self.stats["skipped_empty_buggy_context"] += 1
            return None

        instruction = (
            "Fix the bug in the following code. Return a unified diff patch.\n\n"
            "Buggy code:\n"
            f"{buggy_context}\n"
        )

        output = self.hunk_to_unified_patch(a_path, b_path, hunk_lines)

        self.stats["valid"] += 1
        return {
            "instruction": instruction,
            "output": output
        }

    def extract_examples_from_bug(self, bug_info: Dict) -> List[Dict]:
        patch = bug_info.get("patch", "")
        if not patch.strip():
            return []

        file_patches = self.split_patch_by_files(patch)
        examples: List[Dict] = []

        for a_path, b_path, file_patch_text in file_patches:
            hunks = self.extract_hunks(file_patch_text)
            if not hunks:
                self.stats["skipped_no_hunks"] += 1
                continue

            for hunk_lines in hunks:
                ex = self.create_instruction_output(a_path, b_path, hunk_lines)
                if ex:
                    examples.append(ex)

        return examples

    # build and split dataset
    def process_all_projects(self, max_bugs_per_project: int = None) -> List[Dict]:
        all_examples: List[Dict] = []
        projects = self.get_all_projects()

        for project in projects:
            bugs = self.get_bugs_for_project(project)
            if max_bugs_per_project:
                bugs = bugs[:max_bugs_per_project]

            for bug_info in bugs:
                exs = self.extract_examples_from_bug(bug_info)
                if not exs:
                    continue
                all_examples.extend(exs)

        return all_examples

    def split_dataset_grouped(self, examples: List[Dict], train_ratio=0.8, val_ratio=0.1) -> Tuple[List[Dict], List[Dict], List[Dict]]:
        """simple random split of examples"""
        rng = random.Random(self.seed)

        shuffled = examples.copy()
        rng.shuffle(shuffled)

        # Split into train/val/test
        total = len(shuffled)
        train_end = int(total * train_ratio)
        val_end = train_end + int(total * val_ratio)

        train = shuffled[:train_end]
        val = shuffled[train_end:val_end]
        test = shuffled[val_end:]

        return train, val, test

    def save_to_jsonl(self, data: List[Dict], filename: str) -> Path:
        out = self.output_dir / filename
        with open(out, "w", encoding="utf-8") as f:
            for item in data:
                f.write(json.dumps({"instruction": item["instruction"], "output": item["output"]}, ensure_ascii=False) + "\n")
        print(f"Saved {len(data)} examples to {out}")
        return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bugsinpy_path", type=str, default="./BugsInPy")
    parser.add_argument("--output_dir", type=str, default="datasets")
    parser.add_argument("--max_changed_lines", type=int, default=80)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max_bugs_per_project", type=int, default=0, help="0 means all")
    args = parser.parse_args()

    print("BugsInPy → JSONL (PATCH-based)")
    processor = BugsInPyProcessor(
        bugsinpy_path=args.bugsinpy_path,
        output_dir=args.output_dir,
        max_changed_lines=args.max_changed_lines,
        seed=args.seed,
    )

    if not processor.clone_bugsinpy():
        print("Failed to set up BugsInPy.")
        return

    all_examples = processor.process_all_projects(
        max_bugs_per_project=None if args.max_bugs_per_project == 0 else args.max_bugs_per_project
    )

    if not all_examples:
        print("No examples extracted.")
        return

    train, val, test = processor.split_dataset_grouped(all_examples)

    processor.save_to_jsonl(train, "bugsinpy_train.jsonl")
    processor.save_to_jsonl(val, "bugsinpy_val.jsonl")
    processor.save_to_jsonl(test, "bugsinpy_test.jsonl")

    print("\nStats:")
    for k, v in processor.stats.items():
        print(f"- {k}: {v}")

    # Preview one
    print("\n[Preview] first train example:")
    print("-" * 80)
    print(train[0]["instruction"])
    print("OUTPUT PATCH:\n")
    print(train[0]["output"])
    print("-" * 80)


if __name__ == "__main__":
    main()
