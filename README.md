# Inactive User Account Analyzer

**M-KOPA Technical Assessment — Identity & Access Management Reporting**

---

## Project Overview

This tool analyzes a CSV export of organizational user accounts and produces
an executive-style report identifying accounts that have not signed in within
a configurable inactivity window (default: **90 days**).

The output is designed to support IT security reviews, access audits, and
license optimization initiatives by surfacing at-risk or orphaned accounts
across all departments.

---

## Objective

- Identify inactive accounts that exceed the inactivity threshold
- Group findings by department to highlight organizational risk areas
- Produce a professional, stakeholder-ready report in both HTML and Markdown
- Provide a console summary for quick review in a terminal

---

## Assumptions

| Assumption | Detail |
|------------|--------|
| A blank `Last Sign-In Date` means the account has **never** signed in and is treated as inactive | Per security-first principle |
| Unparseable date strings are logged as warnings and treated as inactive | Graceful degradation |
| `Account Enabled = True` (case-insensitive) means active; anything else means disabled | Matches Azure AD export format |
| The inactivity threshold is measured from **today's date** at runtime | Dynamic; not hardcoded |
| All CSV columns listed in the schema below are required | Script exits with a clear error if any are missing |

---

## Technologies Used

| Technology | Purpose |
|------------|---------|
| Python 3.10+ | Core scripting language |
| `csv` (stdlib) | CSV parsing |
| `datetime` (stdlib) | Date arithmetic and parsing |
| `argparse` (stdlib) | CLI argument handling |
| `collections.defaultdict` (stdlib) | Department grouping |
| `pathlib` (stdlib) | Cross-platform file path handling |
| HTML/CSS | Self-contained executive report |
| Markdown | Version-control-friendly report format |

No third-party packages are required.

---

## Setup Instructions

### Prerequisites

- Python 3.10 or higher

### Verify Python version

```bash
python --version
```

### Clone / download the project

```bash
git clone <repo-url>
cd TAPO
```

### (Optional) Create a virtual environment

```bash
python -m venv venv

# Activate — Windows
venv\Scripts\activate

# Activate — macOS/Linux
source venv/bin/activate
```

No packages need to be installed — the solution uses only the standard library.

---

## How to Run

### Basic usage (uses defaults)

```bash
python analyze.py
```

This reads `data/sample_users.csv`, applies a 90-day threshold, and writes
reports to `output/`.

### Custom CSV file

```bash
python analyze.py --input path/to/your/export.csv
```

### Custom inactivity threshold

```bash
python analyze.py --threshold 60
```

### Custom output directory

```bash
python analyze.py --output-dir reports/
```

### All options combined

```bash
python analyze.py --input data/users.csv --threshold 90 --output-dir output/
```

### Help

```bash
python analyze.py --help
```

---

## CSV Schema Expectations

The input CSV must contain the following columns (order does not matter):

| Column | Type | Notes |
|--------|------|-------|
| `Display Name` | String | Full name of the user |
| `Email` | String | User's email address |
| `Department` | String | Organizational department |
| `Job Title` | String | User's role/position |
| `Account Enabled` | Boolean (`True`/`False`) | Whether the account is active in the directory |
| `Last Sign-In Date` | Date string | Accepted formats: `YYYY-MM-DD`, `MM/DD/YYYY`, `DD/MM/YYYY`, `YYYY/MM/DD` |

**Missing / blank values:** The script handles them gracefully — blank dates
are treated as "never signed in" and blank name/department fields are assigned
defaults (`Unknown`, `Unassigned`).

---

## Example Output

### Console

```
=================================================================
  M-KOPA  |  Inactive Account Analysis Report
  Generated : 2026-05-11 14:30:00
  Threshold : 90 days
=================================================================

              OVERALL SUMMARY
-----------------------------------------------------------------
  Total accounts analysed : 40
  Active accounts         : 16
  Inactive accounts       : 24  (60.0%)
  Never signed in         : 1
  Disabled & inactive     : 8
```

### HTML Report

A styled, self-contained HTML file with:
- KPI card grid (total, inactive, active, rate, never signed in, disabled)
- Executive insight paragraphs
- Department breakdown table with inline bar charts
- Full user list with enabled/disabled badges

Open `output/report_inactive_users.html` in any browser.

### Markdown Report

`output/report_inactive_users.md` — suitable for including in Confluence,
GitHub wikis, or Notion.

---

## Project Structure

```
TAPO/
├── analyze.py                  # Main analysis script
├── requirements.txt            # Dependency list (stdlib only)
├── .gitignore                  # Git exclusion rules
├── README.md                   # This file
│
├── data/
│   └── sample_users.csv        # Sample dataset (safe to commit)
│
└── output/                     # Generated reports (git-ignored)
    ├── report_inactive_users.html
    └── report_inactive_users.md
```

---

## Analytical Approach

1. **Load & Validate** — The CSV is read and checked against the required schema.
   Missing columns raise a descriptive error. Each row is normalised into a
   typed Python dict.

2. **Date Parsing** — Four date formats are attempted in order. Blank or
   unparseable dates are treated as "never signed in" — the safest default for
   a security-oriented tool.

3. **Inactivity Classification** — A cutoff date is computed as
   `today − threshold_days`. Any user whose `last_signin` is before the cutoff
   (or None) is classified as inactive.

4. **Department Aggregation** — Inactive users are grouped by department and
   sorted by count (descending), enabling quick identification of the highest-
   risk organizational units.

5. **Summary Statistics** — Key metrics are computed: total accounts, inactive
   count, inactivity rate, never-signed-in count, and disabled-inactive count.

6. **Report Generation** — The same summary dict feeds three output channels:
   - Console: formatted terminal table
   - HTML: self-contained styled executive report
   - Markdown: plain-text report for wikis and version control

---

## Potential Future Improvements

| Improvement | Value |
|-------------|-------|
| Accept `.xlsx` input via `openpyxl` | Supports direct Azure AD exports |
| Add email alerting (SMTP/SendGrid) for managers | Automated remediation workflows |
| Integrate with Microsoft Graph API | Live data instead of CSV exports |
| Add `--format json` flag | Machine-readable output for downstream tooling |
| Historical trend tracking (SQLite) | Show inactivity growth over time |
| Department-level thresholds | Different SLAs per business unit |
| Unit test suite (`pytest`) | CI/CD integration and regression safety |
| Docker packaging | Zero-setup deployment anywhere |

---

*M-KOPA Technical Assessment — Confidential — Internal Use Only*
