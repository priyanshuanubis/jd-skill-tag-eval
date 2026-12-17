# Skill-Tagging Evaluation Report

## 1. Evaluation Check (Rubric)
Because students match to roles via `student_skills ∩ job_tags` using `skill-list.csv` (54 canonical skills), every tag is evaluated against strict schema compliance and requirement grounding across all **50 job descriptions** (full census; no sampling needed at N = 50):

- **Right tag**: Exact string match in `skill-list.csv` **and** explicitly stated as a **required** skill in the JD.
- **Wrong tag**: Any emitted tag that (a) is absent from `skill-list.csv` (invented traits or unnormalized variants), (b) is unsupported by the JD text, or (c) promotes a **nice-to-have** skill into the flat required tag set.
- **Synonyms**: Counted as **Wrong** (and the underlying required skill as **Missed**) when emitted off-list (e.g., `Excel` vs. `Microsoft Excel`), because exact-match student filtering fails to link unnormalized strings.
- **Nice-to-have skills** (`Bonus if...`, `Nice to have:`, `...is a plus, not a must`): Excluded from required ground truth. Omitting them is **not** a miss (optional skills should not hide roles from qualified students); emitting them as flat required tags is **Wrong** (over-tagging blocks students missing optional extras or attracts students lacking core requirements).
- **Missed skill**: Any canonical required skill in the JD absent from **Right** tags.

## 2. Headline Numbers (50 JDs)
| Metric | Result | Counts |
|---|---:|---|
| **Tag accuracy (Precision)** | **67.0%** | **134 / 200** emitted tags right (**66** wrong, **33.0%**) |
| **Skill coverage (Recall)** | **75.7%** | **134 / 177** required skills found (**43** missed, **24.3%**) |
| **Perfect JDs** (0 wrong, 0 missing) | **14.0%** | **7 / 50** JDs (`JD006`, `JD021`, `JD024`, `JD032`, `JD036`, `JD037`, `JD042`) |

*Breakdown*: **66 wrong tags** = `18` off-list synonyms + `16` unlisted soft skills + `12` company-name hallucinations + `20` nice-to-have over-tags. **43 missed required skills** = `25` silent omissions + `18` canonical misses caused by emitting an off-list synonym. *(Lenient sensitivity check: normalizing the 18 synonyms yields 76.0% precision [152/200] and 14.1% missed skills [25/177].)*

## 3. Three Failure Patterns
1. **Out-of-Taxonomy Outputs (`34` wrong tags; causes `18` canonical misses)** — Unconstrained generation outside `skill-list.csv` produces `18` abbreviations/spelling variants (`JD003` `Node` vs. `Node.js`, `JD020` `Excel` vs. `Microsoft Excel`, `JD007` `Financial Modeling` vs. `Financial Modelling`) and `16` unlisted soft skills (`JD001` `Teamwork`, `JD003` `Leadership`, `JD008` `Time Management`).
2. **Company-Name Prior Leakage (`12` wrong tags)** — In-vocabulary skills are hallucinated from the company name rather than JD text: `SAP` at Orbit Logistics (`JD004`, `JD040`, `JD044`), `Kubernetes` at Lumen Cloud Systems (`JD007`, `JD012`, `JD025`), `Blockchain` at Kosha Fintech (`JD018`, `JD030`, `JD035`), and `Machine Learning` at Nimbus AI Labs (`JD005`, `JD041`).
3. **Requirement-Boundary & Extraction Errors (`20` over-tags + `25` silent misses)** — The model tags `40%` (`20/50`) of explicit nice-to-have skills (`JD009` `Zendesk`, `JD043` `Git`, `JD046` `Wireframing`) while silently dropping `25` required skills (`JD010` missing `HR Operations` & `Interviewing`; `JD027` missing `Accounting` & `GST`; `JD043` missing `PostgreSQL` & `REST APIs`).

## 4. First Fix & Verification Plan
- **Change to make first**: Enforce the 54-skill `skill-list.csv` schema via constrained decoding (enum/JSON schema) paired with a deterministic alias-normalization map (`Excel` → `Microsoft Excel`, `Node` → `Node.js`, `Financial Modeling` → `Financial Modelling`, etc.).
- **Why first**: It is a single, deterministic, zero-recall-risk change that fixes **Pattern 1** in one step—eliminating **51.5% of wrong tags** (`34/66`) and **41.9% of missed skills** (`18/43`). On these 50 JDs, precision improves from **67.0% to 82.6%** (`152/184`) and missed skills drop from **24.3% to 14.1%** (`25/177`). *(Follow-ups: strip company names from model input and separate required vs. bonus fields.)*
- **How to verify**: (1) Run automated assertions on the 50-JD benchmark verifying `0` off-list tags, precision ≥ 82%, miss rate ≤ 15%, and zero regressions on previously right tags; (2) shadow-run on `200` production JDs confirming `0%` off-list rate and manually auditing a 50-JD sample to verify alias mappings match source text.

---
*Tooling note: An AI coding assistant helped draft the Python evaluation script and report formatting; all rubric rules, per-JD labels, error classifications, and counts were verified directly against the source CSVs.*
