import csv
import unittest
from pathlib import Path

from src.evaluate_tags import (
    evaluate_dataset,
    load_skill_vocab,
    parse_jd_skills,
)

ROOT = Path(__file__).resolve().parent.parent


class TestEvaluateTags(unittest.TestCase):
    def test_vocab_and_dataset_counts(self) -> None:
        vocab = load_skill_vocab(ROOT / "Data" / "skill-list.csv")
        self.assertEqual(len(vocab), 54)

        stats = evaluate_dataset()
        self.assertEqual(stats["total_jds"], 50)
        self.assertEqual(stats["total_emitted"], 200)
        self.assertEqual(stats["total_required"], 177)
        self.assertEqual(stats["total_right"], 134)
        self.assertEqual(stats["total_wrong"], 66)
        self.assertEqual(stats["total_missing"], 43)
        self.assertEqual(stats["total_right"] + stats["total_wrong"], stats["total_emitted"])
        self.assertEqual(stats["total_right"] + stats["total_missing"], stats["total_required"])

    def test_edge_case_jd_parsing(self) -> None:
        vocab = sorted(load_skill_vocab(ROOT / "Data" / "skill-list.csv"), key=len, reverse=True)
        # JD006 has "User Research" (should not split out "Research")
        with (ROOT / "Data" / "job-descriptions-tagged.csv").open(encoding="utf-8", newline="") as f:
            rows = {r["jd_id"]: r for r in csv.DictReader(f)}

        req6, bon6 = parse_jd_skills(rows["JD006"]["description"], vocab)
        self.assertEqual(req6, ["Wireframing", "User Research", "Figma", "Design Systems"])
        self.assertEqual(bon6, ["Prototyping"])

        # JD013 has "Node.js" (period inside token must not break sentence split)
        req13, bon13 = parse_jd_skills(rows["JD013"]["description"], vocab)
        self.assertEqual(req13, ["Node.js", "PostgreSQL", "Python"])
        self.assertEqual(bon13, ["Docker"])

        # JD038 has "Machine Learning" in title and bonus, not required
        req38, bon38 = parse_jd_skills(rows["JD038"]["description"], vocab)
        self.assertNotIn("Machine Learning", req38)
        self.assertEqual(bon38, ["Machine Learning"])


if __name__ == "__main__":
    unittest.main()
