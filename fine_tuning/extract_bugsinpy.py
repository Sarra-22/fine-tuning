"""
BugsInPy integration script
automatically converts BugsInPy dataset to JSONL format for fine-tuning.
"""

import json
import random
import subprocess
from pathlib import Path
from typing import List, Dict, Optional


class BugsInPyProcessor:

    def __init__(self, bugsinpy_path: str = "./BugsInPy", output_dir: str = "datasets"):
        self.bugsinpy_path = Path(bugsinpy_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.projects_path = self.bugsinpy_path / "projects"

    def clone_bugsinpy(self):
        if self.bugsinpy_path.exists():
            print(f"BugsInPy exists at {self.bugsinpy_path}")
            return True

        print(f"cloning BugsInPy to {self.bugsinpy_path}...")
        try:
            subprocess.run(
                ["git", "clone", "https://github.com/soarsmu/BugsInPy.git", str(self.bugsinpy_path)],
                check=True
            )
            print("BugsInPy cloned successfully")
            return True
        except subprocess.CalledProcessError as e:
            print(f"failed to clone BugsInPy: {e}")
            return False

    
    def get_all_projects(self) -> List[str]:

        if not self.projects_path.exists():
            print(f"projects directory not found: {self.projects_path}")
            return []

        projects = [d.name for d in self.projects_path.iterdir() if d.is_dir()]
        print(f"found {len(projects)} projects: {', '.join(projects)}")
        return projects

    
    def get_bugs_for_project(self, project_name: str) -> List[Dict]:

        project_path = self.projects_path / project_name / "bugs"

        if not project_path.exists():
            print(f"no bugs directory for {project_name}")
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

        # read bug.info file
        bug_data = {}
        with open(bug_info_file, 'r') as f:
            for line in f:
                line = line.strip()
                if '=' in line:
                    key, value = line.split('=', 1)
                    bug_data[key.strip()] = value.strip().strip('"')

        # get the patch file
        patch_file = bug_dir / "bug_patch.txt"
        patch_content = ""
        if patch_file.exists():
            with open(patch_file, 'r') as f:
                patch_content = f.read()

        return {
            "project": project_name,
            "bug_id": bug_id,
            "bug_data": bug_data,
            "patch": patch_content,
            "bug_dir": str(bug_dir)
        }

    def extract_buggy_and_fixed_code(self, bug_info: Dict) -> Optional[Dict]:
        patch = bug_info.get("patch", "")

        if not patch:
            return None

        # extracts only actual code changes
        buggy_lines = []
        fixed_lines = []
        in_code_section = False

        for line in patch.split('\n'):
            # skip git diff headers
            if line.startswith('diff --git') or line.startswith('index ') or line.startswith('---') or line.startswith('+++'):
                continue

            # start of a code section
            if line.startswith('@@'):
                in_code_section = True
                continue

            if in_code_section:
                if line.startswith('-'):
                    # buggy version (removed line)
                    buggy_lines.append(line[1:])
                elif line.startswith('+'):
                    # fixed version (added line)
                    fixed_lines.append(line[1:])
                else:
                    buggy_lines.append(line)
                    fixed_lines.append(line)

        # clean up
        buggy_code = '\n'.join(buggy_lines).strip()
        fixed_code = '\n'.join(fixed_lines).strip()

        # extract description from code analysis
        description = self.generate_bug_description(buggy_lines, fixed_lines, bug_info)

        return {
            "buggy": buggy_code,
            "fixed": fixed_code,
            "description": description,
            "project": bug_info["project"],
            "bug_id": bug_info["bug_id"]
        }

    def generate_bug_description(self, buggy_lines: List[str], fixed_lines: List[str], bug_info: Dict) -> str:
        """generate a bug description by analyzing the changes."""
        patch = bug_info.get("patch", "").lower()

        # Common bug patterns
        if "none" in patch and ("assert" in patch or "is not none" in patch):
            return "NoneType error - missing null/None check"
        elif "indexerror" in patch or "index" in patch:
            return "Index out of bounds error"
        elif "keyerror" in patch or ".get(" in patch:
            return "KeyError - missing dictionary key check"
        elif "typeerror" in patch or "isinstance" in patch:
            return "TypeError - incorrect type handling"
        elif "zerodivisionerror" in patch or "/ 0" in patch:
            return "Division by zero error"
        elif "import" in patch:
            return "Missing or incorrect import statement"
        elif "return" in patch:
            return "Incorrect return value or missing return statement"
        elif any(keyword in patch for keyword in ["!=", "==", ">=", "<=", ">", "<"]):
            return "Logic error - incorrect conditional or comparison"
        else:
            return f"Bug in {bug_info['project']} - code logic error"

    def create_instruction_format(self, bug: Dict) -> Dict:
        """create "instruction-output" pair for fine-tuning."""
        buggy_code = bug["buggy"]
        fixed_code = bug["fixed"]
        description = bug["description"]
        project = bug.get("project", "Unknown")
        bug_id = bug.get("bug_id", "Unknown")

        instruction = f"""Review the following Python code from project '{project}' and identify any bugs:

```python
{buggy_code}
```"""

        output = f"""Bug Description: {description}

Fixed Code:
```python
{fixed_code}
```"""

        return {
            "instruction": instruction,
            "output": output,
            "metadata": {
                "project": project,
                "bug_id": bug_id
            }
        }

    
    def process_all_projects(self, max_bugs_per_project: int = None) -> List[Dict]:
        """process all projects and extract bugs."""
        all_examples = []
        projects = self.get_all_projects()

        for project in projects:
            print(f"\nprocessing project: {project}")
            bugs = self.get_bugs_for_project(project)

            if max_bugs_per_project:
                bugs = bugs[:max_bugs_per_project]

            for bug_info in bugs:
                code_data = self.extract_buggy_and_fixed_code(bug_info)
                if code_data and code_data["buggy"] and code_data["fixed"]:
                    example = self.create_instruction_format(code_data)
                    all_examples.append(example)
                    print(f"{project}/{bug_info['bug_id']}")
                else:
                    print(f"skipped {project}/{bug_info['bug_id']} (no valid code)")

        return all_examples

    
    def save_to_jsonl(self, data: List[Dict], filename: str):
        output_path = self.output_dir / filename

        with open(output_path, 'w', encoding='utf-8') as f:
            for item in data:
                # remove metadata (keep only instruction-output)
                training_item = {
                    "instruction": item["instruction"],
                    "output": item["output"]
                }
                f.write(json.dumps(training_item, ensure_ascii=False) + '\n')

        print(f"\n saved {len(data)} examples to {output_path}")
        return output_path

    
    def split_dataset(self, data: List[Dict], train_ratio: float = 0.8, val_ratio: float = 0.1):
        """split dataset into train, validation, and test sets."""
        random.shuffle(data)

        total = len(data)
        train_end = int(total * train_ratio)
        val_end = train_end + int(total * val_ratio)

        train_data = data[:train_end]
        val_data = data[train_end:val_end]
        test_data = data[val_end:]

        return train_data, val_data, test_data


def main():

    print("BugsInPy to JSONL converter")
    processor = BugsInPyProcessor(bugsinpy_path="./BugsInPy", output_dir="datasets")

    # clone BugsInPy
    if not processor.clone_bugsinpy():
        print("failed to set up BugsInPy.")
        return

    # process all projects
    all_examples = processor.process_all_projects(max_bugs_per_project=None)  # None = all bugs

    if not all_examples:
        print("\nno examples extracted. check BugsInPy structure.")
        return

    print(f"\nextracted {len(all_examples)} total examples")

    # split dataset
    train_data, val_data, test_data = processor.split_dataset(all_examples)
    print(f"Train: {len(train_data)} examples")
    print(f"Validation: {len(val_data)} examples")
    print(f"Test: {len(test_data)} examples")

    # dump in JSONL
    processor.save_to_jsonl(train_data, "bugsinpy_train.jsonl")
    processor.save_to_jsonl(val_data, "bugsinpy_val.jsonl")
    processor.save_to_jsonl(test_data, "bugsinpy_test.jsonl")

    # preview
    print("\n[Preview] first example:")
    print("-" * 80)
    print(f"Instruction:\n{train_data[0]['instruction']}\n")
    print(f"Output:\n{train_data[0]['output']}")
    print("-" * 80)

    # Print filtering statistics
    print("\n" + "=" * 80)
    print("CODE VALIDATION STATISTICS")
    print("=" * 80)
    total = processor.stats["total_processed"]
    valid = processor.stats["valid"]
    filtered = total - valid

    print(f"Total bugs processed: {total}")
    print(f"Valid bugs: {valid} ({valid/total*100:.1f}%)")
    print(f"Filtered out: {filtered} ({filtered/total*100:.1f}%)")
    print(f"\nFiltering reasons (incomplete fragments only):")
    print(f"  - Invalid start characters (.format, ), etc.): {processor.stats['invalid_start']}")
    print(f"  - Too short (< 30 chars): {processor.stats['too_short']}")
    print(f"  - Insufficient lines (< 3 lines): {processor.stats['insufficient_lines']}")
    print(f"  - Fixed code has syntax errors: {processor.stats['syntax_error']}")
    print(f"\nNote: Buggy code WITH syntax errors is KEPT (valid training data)")
    print("=" * 80)

    print("\nBugsInPy dataset conversion complete!")
    print(f"{valid} valid bugs extracted (filtered {filtered} incomplete fragments)")

if __name__ == "__main__":
    main()
