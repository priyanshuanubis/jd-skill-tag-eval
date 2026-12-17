"""Evaluate job description skill tags against skill-list.csv and JD text.

Rubric implemented:
1. Correct tag (Right):
   - Uses the exact canonical string in Data/skill-list.csv, AND
   - Is explicitly stated as a required skill in the job description.
2. Wrong tag (Wrong):
   - Out-of-taxonomy soft skills / unlisted traits not in skill-list.csv, OR
   - Non-canonical synonyms / spelling variants not matching skill-list.csv verbatim, OR
   - Hallucinated skills absent from the JD text (e.g., company-name priors), OR
   - Explicit nice-to-have / bonus skills promoted into the flat required tag set.
3. Missed skill (Missing):
   - Any canonical required skill in the JD not present in Right tags
     (including canonical skills missed because an off-list synonym was emitted).
   - Omitting a nice-to-have / bonus skill is NOT counted as missed.
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "Data"
OUTPUT_DIR = ROOT / "outputs"

REQ_PREFIXES = (
    "We need someone who knows",
    "You will use",
    "You must be comfortable with",
    "Required:",
)
BON_MARKERS = (
    "Bonus if you have used",
    "Nice to have:",
    "is a plus, not a must",
)

# Observed non-canonical variants mapped to canonical skill-list.csv entries
SYNONYM_TO_CANONICAL: dict[str, str] = {
    "Excel": "Microsoft Excel",
    "Financial Modeling": "Financial Modelling",
    "JS": "JavaScript",
    "ML": "Machine Learning",
    "Node": "Node.js",
    "Postgres": "PostgreSQL",
    "API": "REST APIs",
    "Social Media": "Social Media Marketing",
}

UNLISTED_SOFT_SKILLS: set[str] = {
    "Communication",
    "Leadership",
    "Problem Solving",
    "Teamwork",
    "Time Management",
}


def load_skill_vocab(path: Path) -> list[str]:
    """Load canonical skill names from skill-list.csv."""
    with path.open(encoding="utf-8", newline="") as f:
        return [row["skill"].strip() for row in csv.DictReader(f) if row["skill"].strip()]


def extract_skills_from_clause(clause: str, vocab_sorted: list[str]) -> list[str]:
    """Extract canonical skills from a single requirement or bonus sentence."""
    found: list[str] = []
    remaining = clause
    for skill in vocab_sorted:
        pattern = r"(?<![A-Za-z0-9.])" + re.escape(skill) + r"(?![A-Za-z0-9.])"
        if re.search(pattern, remaining):
            found.append(skill)
            remaining = re.sub(pattern, " ", remaining)
    # Preserve order of appearance in clause
    found.sort(key=lambda s: clause.index(s))
    return found


def parse_jd_skills(description: str, vocab_sorted: list[str]) -> tuple[list[str], list[str]]:
    """Return (required_skills, nice_to_have_skills) for a job description."""
    sentences = re.split(r"\.\s+", description.rstrip("."))
    required: list[str] = []
    nice_to_have: list[str] = []
    for raw_sent in sentences:
        sent = raw_sent.strip()
        if any(sent.startswith(prefix) for prefix in REQ_PREFIXES):
            required = extract_skills_from_clause(sent, vocab_sorted)
        elif any(marker in sent for marker in BON_MARKERS):
            nice_to_have = extract_skills_from_clause(sent, vocab_sorted)
    return required, nice_to_have


def classify_wrong_tag(
    tag: str,
    vocab_set: set[str],
    req_set: set[str],
    bon_set: set[str],
) -> tuple[str, str]:
    """Return (error_subtype, failure_pattern) for a wrong tag."""
    if tag in bon_set:
        return "nice_to_have_overtag", "Pattern 3: Requirement-Boundary & Extraction Errors"
    if tag in SYNONYM_TO_CANONICAL and SYNONYM_TO_CANONICAL[tag] in (req_set | bon_set):
        return "off_list_synonym", "Pattern 1: Out-of-Taxonomy Outputs"
    if tag in UNLISTED_SOFT_SKILLS or tag not in vocab_set:
        return "unlisted_soft_skill", "Pattern 1: Out-of-Taxonomy Outputs"
    return "company_prior_hallucination", "Pattern 2: Company-Name Prior Leakage"


def evaluate_dataset(
    jd_path: Path = DATA_DIR / "job-descriptions-tagged.csv",
    vocab_path: Path = DATA_DIR / "skill-list.csv",
    out_dir: Path = OUTPUT_DIR,
) -> dict[str, object]:
    """Run full evaluation across all JDs, write CSV outputs, and return summary stats."""
    vocab = load_skill_vocab(vocab_path)
    vocab_set = set(vocab)
    vocab_sorted = sorted(vocab, key=len, reverse=True)

    with jd_path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    labeled_rows: list[dict[str, object]] = []
    tag_subtypes: Counter[str] = Counter()
    miss_subtypes: Counter[str] = Counter()
    pattern_counts: Counter[str] = Counter()

    total_emitted = 0
    total_required = 0
    total_nice_to_have = 0
    total_right = 0
    total_wrong = 0
    total_missing = 0

    for row in rows:
        req, bon = parse_jd_skills(row["description"], vocab_sorted)
        req_set = set(req)
        bon_set = set(bon)
        model_tags = [t.strip() for t in row["model_tags"].split(";") if t.strip()]

        # Ensure no duplicate tags within a single JD distort counts
        assert len(model_tags) == len(set(model_tags)), f"Duplicate tag in {row['jd_id']}"

        right_tags: list[str] = []
        wrong_tags: list[str] = []
        wrong_reasons: list[str] = []

        for tag in model_tags:
            if tag in vocab_set and tag in req_set:
                right_tags.append(tag)
            else:
                wrong_tags.append(tag)
                subtype, pattern = classify_wrong_tag(tag, vocab_set, req_set, bon_set)
                wrong_reasons.append(f"{tag}:{subtype}")
                tag_subtypes[subtype] += 1
                pattern_counts[pattern] += 1

        right_set = set(right_tags)
        synonym_canonicals = {
            SYNONYM_TO_CANONICAL[t]
            for t in wrong_tags
            if t in SYNONYM_TO_CANONICAL and SYNONYM_TO_CANONICAL[t] in req_set
        }

        missing_skills: list[str] = []
        missing_reasons: list[str] = []
        for skill in req:
            if skill not in right_set:
                missing_skills.append(skill)
                if skill in synonym_canonicals:
                    missing_reasons.append(f"{skill}:canonical_miss_from_synonym")
                    miss_subtypes["canonical_miss_from_synonym"] += 1
                else:
                    missing_reasons.append(f"{skill}:silent_omission")
                    miss_subtypes["silent_omission"] += 1

        emitted_n = len(model_tags)
        req_n = len(req)
        right_n = len(right_tags)
        wrong_n = len(wrong_tags)
        missing_n = len(missing_skills)

        assert right_n + wrong_n == emitted_n, f"Precision reconciliation failed on {row['jd_id']}"
        assert right_n + missing_n == req_n, f"Recall reconciliation failed on {row['jd_id']}"

        total_emitted += emitted_n
        total_required += req_n
        total_nice_to_have += len(bon)
        total_right += right_n
        total_wrong += wrong_n
        total_missing += missing_n

        labeled_rows.append(
            {
                "jd_id": row["jd_id"],
                "title": row["title"],
                "company": row["company"],
                "required_skills": "; ".join(req),
                "nice_to_have_skills": "; ".join(bon),
                "model_tags": "; ".join(model_tags),
                "right_tags": "; ".join(right_tags),
                "wrong_tags": "; ".join(wrong_tags),
                "wrong_tag_reasons": "; ".join(wrong_reasons),
                "missing_skills": "; ".join(missing_skills),
                "missing_skill_reasons": "; ".join(missing_reasons),
                "right_count": right_n,
                "wrong_count": wrong_n,
                "missing_count": missing_n,
                "required_count": req_n,
                "emitted_count": emitted_n,
                "tag_precision": f"{(right_n / emitted_n) if emitted_n else 0.0:.4f}",
                "required_recall": f"{(right_n / req_n) if req_n else 0.0:.4f}",
            }
        )

    # Simulate Fix #1: Alias normalization + strict skill-list.csv filter
    sim_emitted = 0
    sim_right = 0
    sim_wrong = 0
    sim_missing = 0
    for row in rows:
        req, _ = parse_jd_skills(row["description"], vocab_sorted)
        req_set = set(req)
        raw_tags = [t.strip() for t in row["model_tags"].split(";") if t.strip()]
        fixed_tags: list[str] = []
        seen: set[str] = set()
        for t in raw_tags:
            mapped = SYNONYM_TO_CANONICAL.get(t, t)
            if mapped in vocab_set and mapped not in seen:
                fixed_tags.append(mapped)
                seen.add(mapped)
        right_n = sum(1 for t in fixed_tags if t in req_set)
        wrong_n = len(fixed_tags) - right_n
        miss_n = len(req) - right_n
        sim_emitted += len(fixed_tags)
        sim_right += right_n
        sim_wrong += wrong_n
        sim_missing += miss_n

    out_dir.mkdir(parents=True, exist_ok=True)

    labeled_path = out_dir / "labeled-job-descriptions.csv"
    with labeled_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(labeled_rows[0].keys()))
        writer.writeheader()
        writer.writerows(labeled_rows)

    precision = total_right / total_emitted
    wrong_rate = total_wrong / total_emitted
    recall = total_right / total_required
    miss_rate = total_missing / total_required
    jds_exact_match = sum(
        1 for r in labeled_rows if r["wrong_count"] == 0 and r["missing_count"] == 0
    )

    summary_rows = [
        {"metric": "total_job_descriptions", "count": len(rows), "denominator": len(rows), "rate": "1.0000"},
        {"metric": "perfect_jds_zero_wrong_zero_missing", "count": jds_exact_match, "denominator": len(rows), "rate": f"{jds_exact_match / len(rows):.4f}"},
        {"metric": "total_model_tags_emitted", "count": total_emitted, "denominator": total_emitted, "rate": "1.0000"},
        {"metric": "right_tags_precision", "count": total_right, "denominator": total_emitted, "rate": f"{precision:.4f}"},
        {"metric": "wrong_tags_rate", "count": total_wrong, "denominator": total_emitted, "rate": f"{wrong_rate:.4f}"},
        {"metric": "total_required_skills", "count": total_required, "denominator": total_required, "rate": "1.0000"},
        {"metric": "required_skills_found_recall", "count": total_right, "denominator": total_required, "rate": f"{recall:.4f}"},
        {"metric": "required_skills_missed_rate", "count": total_missing, "denominator": total_required, "rate": f"{miss_rate:.4f}"},
        {"metric": "nice_to_have_skills_in_jds", "count": total_nice_to_have, "denominator": len(rows), "rate": f"{total_nice_to_have / len(rows):.4f}"},
        {"metric": "simulated_fix1_right_tags_precision", "count": sim_right, "denominator": sim_emitted, "rate": f"{sim_right / sim_emitted:.4f}"},
        {"metric": "simulated_fix1_wrong_tags_rate", "count": sim_wrong, "denominator": sim_emitted, "rate": f"{sim_wrong / sim_emitted:.4f}"},
        {"metric": "simulated_fix1_missed_skills_rate", "count": sim_missing, "denominator": total_required, "rate": f"{sim_missing / total_required:.4f}"},
    ]

    summary_path = out_dir / "summary-metrics.csv"
    with summary_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["metric", "count", "denominator", "rate"])
        writer.writeheader()
        writer.writerows(summary_rows)

    breakdown_rows = [
        {"category": "wrong_tag", "subtype": k, "count": v}
        for k, v in sorted(tag_subtypes.items())
    ] + [
        {"category": "missed_required_skill", "subtype": k, "count": v}
        for k, v in sorted(miss_subtypes.items())
    ]
    breakdown_path = out_dir / "error-breakdown.csv"
    with breakdown_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["category", "subtype", "count"])
        writer.writeheader()
        writer.writerows(breakdown_rows)

    return {
        "total_jds": len(rows),
        "perfect_jds": jds_exact_match,
        "total_emitted": total_emitted,
        "total_right": total_right,
        "total_wrong": total_wrong,
        "precision": precision,
        "wrong_rate": wrong_rate,
        "total_required": total_required,
        "total_missing": total_missing,
        "recall": recall,
        "miss_rate": miss_rate,
        "tag_subtypes": dict(tag_subtypes),
        "miss_subtypes": dict(miss_subtypes),
        "pattern_counts": dict(pattern_counts),
        "sim_emitted": sim_emitted,
        "sim_right": sim_right,
        "sim_wrong": sim_wrong,
        "sim_missing": sim_missing,
    }


if __name__ == "__main__":
    stats = evaluate_dataset()
    print("=== Evaluation Summary ===")
    print(f"JDs evaluated: {stats['total_jds']} (exact-match JDs: {stats['perfect_jds']}/{stats['total_jds']})")
    print(
        f"Tag accuracy (precision): {stats['total_right']}/{stats['total_emitted']} "
        f"({stats['precision']:.1%}) | Wrong tags: {stats['total_wrong']}/{stats['total_emitted']} ({stats['wrong_rate']:.1%})"
    )
    print(
        f"Skill coverage (recall):  {stats['total_right']}/{stats['total_required']} "
        f"({stats['recall']:.1%}) | Missed skills: {stats['total_missing']}/{stats['total_required']} ({stats['miss_rate']:.1%})"
    )
    print("Wrong-tag subtypes:", stats["tag_subtypes"])
    print("Missed-skill subtypes:", stats["miss_subtypes"])
    print(
        f"Fix #1 simulation -> Precision: {stats['sim_right']}/{stats['sim_emitted']} "
        f"({stats['sim_right'] / stats['sim_emitted']:.1%}), "
        f"Missed: {stats['sim_missing']}/{stats['total_required']} ({stats['sim_missing'] / stats['total_required']:.1%})"
    )
