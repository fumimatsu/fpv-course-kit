import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = "skills/reconstruct-fpv-course/SKILL.md"


class TestAgentEntryPoints(unittest.TestCase):
    def test_claude_loads_shared_rules(self):
        text = (ROOT / "CLAUDE.md").read_text(encoding="utf8")
        self.assertIn("@AGENTS.md", text.splitlines())

    def test_claude_skill_mirrors_shared_skill(self):
        shared, claude = (
            (ROOT / folder / SKILL).read_text(encoding="utf8")
            for folder in (".agents", ".claude")
        )
        self.assertEqual(shared.split("---")[1], claude.split("---")[1])
        link = re.search(r"\]\((.+?SKILL\.md)\)", claude).group(1)
        self.assertEqual(
            (ROOT / ".claude" / SKILL).parent.joinpath(link).resolve(),
            (ROOT / ".agents" / SKILL).resolve(),
        )


if __name__ == "__main__":
    unittest.main()
