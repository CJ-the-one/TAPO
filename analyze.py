"""
Inactive User Account Analyzer
M-KOPA Technical Assessment

Reads a CSV export of user accounts and generates an executive-style report
identifying accounts that have not signed in within a configurable threshold.
"""

import csv
import os
import sys
import argparse
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from pathlib import Path


# ─── Constants ────────────────────────────────────────────────────────────────

REQUIRED_COLUMNS = {
    "Display Name", "Email", "Department",
    "Job Title", "Account Enabled", "Last Sign-In Date",
}

DATE_FORMATS = ["%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d"]

OUTPUT_DIR = Path("output")


# ─── Data Loading & Validation ────────────────────────────────────────────────

def load_and_validate_csv(filepath: str) -> list[dict]:
    """
    Read the CSV file and validate that all required columns exist.
    Returns a list of row dicts; raises ValueError on schema mismatch.
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {filepath}")
    if path.stat().st_size == 0:
        raise ValueError("CSV file is empty.")

    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)

        # Normalise header names (strip whitespace)
        if reader.fieldnames is None:
            raise ValueError("CSV file has no headers.")
        reader.fieldnames = [col.strip() for col in reader.fieldnames]

        missing = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing:
            raise ValueError(
                f"CSV is missing required column(s): {', '.join(sorted(missing))}"
            )

        return [row for row in reader]


def parse_date(raw: str) -> datetime | None:
    """
    Attempt to parse a date string using multiple common formats.
    Returns None if the value is blank or unparseable.
    """
    value = (raw or "").strip()
    if not value:
        return None

    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue

    return None  # Could not parse — treated as never signed in


def normalise_row(row: dict) -> dict:
    """
    Clean and coerce a raw CSV row into typed fields.
    Handles missing values defensively.
    """
    return {
        "name":        (row.get("Display Name") or "").strip() or "Unknown",
        "email":       (row.get("Email") or "").strip().lower(),
        "department":  (row.get("Department") or "").strip() or "Unassigned",
        "job_title":   (row.get("Job Title") or "").strip() or "N/A",
        "enabled":     (row.get("Account Enabled") or "").strip().lower() == "true",
        "last_signin": parse_date(row.get("Last Sign-In Date", "")),
        "raw_date":    (row.get("Last Sign-In Date") or "").strip(),
    }


# ─── Inactivity Analysis ──────────────────────────────────────────────────────

def identify_inactive_accounts(
    users: list[dict],
    threshold_days: int = 90,
) -> tuple[list[dict], list[dict]]:
    """
    Split users into active and inactive based on last sign-in date.

    Accounts with no sign-in date are treated as never signed in → inactive.
    Returns (active_users, inactive_users).
    """
    cutoff = datetime.now() - timedelta(days=threshold_days)
    active, inactive = [], []

    for user in users:
        last = user["last_signin"]
        # No date → never signed in → inactive
        if last is None or last < cutoff:
            inactive.append(user)
        else:
            active.append(user)

    return active, inactive


def group_by_department(users: list[dict]) -> dict[str, list[dict]]:
    """Return a dict mapping department name → list of inactive user dicts."""
    groups: dict[str, list] = defaultdict(list)
    for user in users:
        groups[user["department"]].append(user)
    return dict(sorted(groups.items(), key=lambda x: len(x[1]), reverse=True))


def compute_summary(
    all_users: list[dict],
    inactive_users: list[dict],
    dept_groups: dict[str, list[dict]],
    threshold_days: int,
) -> dict:
    """Build a statistics dictionary consumed by both report generators."""
    total = len(all_users)
    total_inactive = len(inactive_users)
    pct = (total_inactive / total * 100) if total else 0.0

    never_signed_in = [u for u in inactive_users if u["last_signin"] is None]
    disabled_inactive = [u for u in inactive_users if not u["enabled"]]

    dept_stats = {
        dept: {
            "count": len(members),
            "pct_of_dept": (
                len(members)
                / len([u for u in all_users if u["department"] == dept])
                * 100
            ),
            "users": members,
        }
        for dept, members in dept_groups.items()
    }

    return {
        "generated_at":      datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "threshold_days":    threshold_days,
        "total_accounts":    total,
        "total_inactive":    total_inactive,
        "total_active":      total - total_inactive,
        "inactive_pct":      round(pct, 1),
        "never_signed_in":   len(never_signed_in),
        "disabled_inactive": len(disabled_inactive),
        "dept_stats":        dept_stats,
        "top_departments":   list(dept_stats.keys())[:5],
    }


# ─── Console Output ───────────────────────────────────────────────────────────

def print_console_summary(summary: dict, inactive_users: list[dict]) -> None:
    """Print a formatted summary to stdout."""
    SEP = "=" * 65
    sep = "-" * 65

    print(f"\n{SEP}")
    print("  M-KOPA  |  Inactive Account Analysis Report")
    print(f"  Generated : {summary['generated_at']}")
    print(f"  Threshold : {summary['threshold_days']} days")
    print(SEP)

    print(f"\n{'OVERALL SUMMARY':^65}")
    print(sep)
    print(f"  Total accounts analysed : {summary['total_accounts']}")
    print(f"  Active accounts         : {summary['total_active']}")
    print(f"  Inactive accounts       : {summary['total_inactive']}  "
          f"({summary['inactive_pct']}%)")
    print(f"  Never signed in         : {summary['never_signed_in']}")
    print(f"  Disabled & inactive     : {summary['disabled_inactive']}")

    print(f"\n{'INACTIVE ACCOUNTS BY DEPARTMENT':^65}")
    print(sep)
    print(f"  {'Department':<22} {'Inactive':>8}  {'% of Dept':>10}")
    print(f"  {'-'*22} {'-'*8}  {'-'*10}")
    for dept, stats in summary["dept_stats"].items():
        print(
            f"  {dept:<22} {stats['count']:>8}  {stats['pct_of_dept']:>9.1f}%"
        )

    print(f"\n{'AFFECTED USERS':^65}")
    print(sep)
    print(f"  {'Name':<24} {'Department':<18} {'Last Sign-In':<14} {'Enabled'}")
    print(f"  {'-'*24} {'-'*18} {'-'*14} {'-'*7}")
    for u in sorted(inactive_users, key=lambda x: x["department"]):
        date_str = u["last_signin"].strftime("%Y-%m-%d") if u["last_signin"] else "Never"
        enabled_str = "Yes" if u["enabled"] else "No"
        print(
            f"  {u['name']:<24} {u['department']:<18} {date_str:<14} {enabled_str}"
        )

    print(f"\n{SEP}\n")


# ─── HTML Report ──────────────────────────────────────────────────────────────

def _dept_rows_html(dept_stats: dict) -> str:
    rows = []
    for dept, stats in dept_stats.items():
        bar_w = min(int(stats["pct_of_dept"]), 100)
        rows.append(
            f"<tr>"
            f"<td>{dept}</td>"
            f"<td class='num'>{stats['count']}</td>"
            f"<td>"
            f"  <div class='bar-wrap'>"
            f"    <div class='bar' style='width:{bar_w}%'></div>"
            f"    <span>{stats['pct_of_dept']:.1f}%</span>"
            f"  </div>"
            f"</td>"
            f"</tr>"
        )
    return "\n".join(rows)


def _user_rows_html(inactive_users: list[dict]) -> str:
    rows = []
    for u in sorted(inactive_users, key=lambda x: (x["department"], x["name"])):
        date_str = u["last_signin"].strftime("%Y-%m-%d") if u["last_signin"] else "Never"
        enabled_cls = "badge-yes" if u["enabled"] else "badge-no"
        enabled_lbl = "Enabled" if u["enabled"] else "Disabled"
        rows.append(
            f"<tr>"
            f"<td>{u['name']}</td>"
            f"<td>{u['email']}</td>"
            f"<td>{u['department']}</td>"
            f"<td>{u['job_title']}</td>"
            f"<td class='num'>{date_str}</td>"
            f"<td><span class='badge {enabled_cls}'>{enabled_lbl}</span></td>"
            f"</tr>"
        )
    return "\n".join(rows)


def generate_html_report(
    summary: dict,
    inactive_users: list[dict],
    output_path: Path,
) -> None:
    """Write a self-contained HTML executive report."""
    dept_rows = _dept_rows_html(summary["dept_stats"])
    user_rows = _user_rows_html(inactive_users)

    top_dept = list(summary["dept_stats"].keys())[0] if summary["dept_stats"] else "N/A"
    top_dept_count = (
        summary["dept_stats"][top_dept]["count"] if summary["dept_stats"] else 0
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>Inactive Account Report — M-KOPA</title>
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: 'Segoe UI', Arial, sans-serif;
      background: #f4f6f9;
      color: #2d3748;
      padding: 2rem;
    }}
    .container {{ max-width: 1100px; margin: 0 auto; }}

    /* Header */
    .report-header {{
      background: linear-gradient(135deg, #1a3c5e 0%, #2563eb 100%);
      color: #fff;
      padding: 2rem 2.5rem;
      border-radius: 10px;
      margin-bottom: 2rem;
    }}
    .report-header h1 {{ font-size: 1.8rem; margin-bottom: .3rem; }}
    .report-header p  {{ font-size: .9rem; opacity: .85; }}
    .meta {{ margin-top: 1rem; font-size: .8rem; opacity: .75; }}

    /* KPI Cards */
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 1rem;
      margin-bottom: 2rem;
    }}
    .kpi-card {{
      background: #fff;
      border-radius: 8px;
      padding: 1.2rem 1.5rem;
      box-shadow: 0 1px 4px rgba(0,0,0,.08);
      border-left: 4px solid #2563eb;
    }}
    .kpi-card.danger  {{ border-left-color: #dc2626; }}
    .kpi-card.warning {{ border-left-color: #d97706; }}
    .kpi-card.success {{ border-left-color: #16a34a; }}
    .kpi-label {{ font-size: .75rem; text-transform: uppercase;
                  letter-spacing: .06em; color: #6b7280; }}
    .kpi-value {{ font-size: 2rem; font-weight: 700; margin-top: .2rem; }}

    /* Section */
    section {{
      background: #fff;
      border-radius: 8px;
      padding: 1.5rem 2rem;
      margin-bottom: 1.5rem;
      box-shadow: 0 1px 4px rgba(0,0,0,.08);
    }}
    section h2 {{
      font-size: 1.05rem;
      color: #1a3c5e;
      border-bottom: 2px solid #e5e7eb;
      padding-bottom: .6rem;
      margin-bottom: 1rem;
    }}

    /* Insight box */
    .insight {{
      background: #eff6ff;
      border-left: 4px solid #2563eb;
      padding: .75rem 1rem;
      border-radius: 4px;
      font-size: .88rem;
      margin-bottom: 1rem;
      line-height: 1.6;
    }}

    /* Tables */
    table {{ width: 100%; border-collapse: collapse; font-size: .88rem; }}
    th {{ background: #f1f5f9; text-align: left; padding: .55rem .8rem;
          font-weight: 600; color: #374151; }}
    td {{ padding: .5rem .8rem; border-bottom: 1px solid #f0f0f0; }}
    tr:last-child td {{ border-bottom: none; }}
    tr:hover td {{ background: #f8fafc; }}
    .num {{ text-align: right; font-variant-numeric: tabular-nums; }}

    /* Bar chart */
    .bar-wrap {{ display: flex; align-items: center; gap: .5rem; }}
    .bar {{ height: 12px; background: #2563eb; border-radius: 3px;
            min-width: 2px; transition: width .3s; }}
    .bar-wrap span {{ font-size: .8rem; color: #6b7280; white-space: nowrap; }}

    /* Badges */
    .badge {{ display: inline-block; padding: .15rem .55rem;
              border-radius: 99px; font-size: .75rem; font-weight: 600; }}
    .badge-yes {{ background: #dcfce7; color: #166534; }}
    .badge-no  {{ background: #fee2e2; color: #991b1b; }}

    footer {{
      text-align: center;
      font-size: .75rem;
      color: #9ca3af;
      margin-top: 2rem;
    }}
  </style>
</head>
<body>
<div class="container">

  <div class="report-header">
    <h1>Inactive User Account Report</h1>
    <p>Identity & Access Management — Inactivity Analysis</p>
    <div class="meta">
      Generated: {summary['generated_at']} &nbsp;|&nbsp;
      Inactivity threshold: {summary['threshold_days']} days &nbsp;|&nbsp;
      Confidential — Internal Use Only
    </div>
  </div>

  <!-- KPI Cards -->
  <div class="kpi-grid">
    <div class="kpi-card">
      <div class="kpi-label">Total Accounts</div>
      <div class="kpi-value">{summary['total_accounts']}</div>
    </div>
    <div class="kpi-card danger">
      <div class="kpi-label">Inactive Accounts</div>
      <div class="kpi-value">{summary['total_inactive']}</div>
    </div>
    <div class="kpi-card warning">
      <div class="kpi-label">Inactivity Rate</div>
      <div class="kpi-value">{summary['inactive_pct']}%</div>
    </div>
    <div class="kpi-card success">
      <div class="kpi-label">Active Accounts</div>
      <div class="kpi-value">{summary['total_active']}</div>
    </div>
    <div class="kpi-card warning">
      <div class="kpi-label">Never Signed In</div>
      <div class="kpi-value">{summary['never_signed_in']}</div>
    </div>
    <div class="kpi-card danger">
      <div class="kpi-label">Disabled &amp; Inactive</div>
      <div class="kpi-value">{summary['disabled_inactive']}</div>
    </div>
  </div>

  <!-- Executive Insights -->
  <section>
    <h2>Executive Insights</h2>
    <div class="insight">
      <strong>{summary['inactive_pct']}%</strong> of all accounts
      ({summary['total_inactive']} of {summary['total_accounts']}) have not
      signed in within the last <strong>{summary['threshold_days']} days</strong>,
      which may indicate orphaned or redundant accounts posing a potential
      security risk.
    </div>
    <div class="insight">
      <strong>{top_dept}</strong> has the highest number of inactive accounts
      ({top_dept_count}), making it the primary focus area for access review and
      account remediation.
    </div>
    <div class="insight">
      <strong>{summary['never_signed_in']}</strong> account(s) have no recorded
      sign-in activity at all — these should be prioritised for immediate
      review or deprovisioning.
    </div>
    <div class="insight">
      <strong>{summary['disabled_inactive']}</strong> inactive account(s) are
      already disabled. While lower risk, their continued existence adds
      administrative overhead and should be considered for full deprovisioning.
    </div>
  </section>

  <!-- Department Breakdown -->
  <section>
    <h2>Inactive Accounts by Department</h2>
    <table>
      <thead>
        <tr>
          <th>Department</th>
          <th class="num">Inactive Count</th>
          <th>% of Department</th>
        </tr>
      </thead>
      <tbody>
        {dept_rows}
      </tbody>
    </table>
  </section>

  <!-- Affected Users -->
  <section>
    <h2>Affected Users — Full List</h2>
    <table>
      <thead>
        <tr>
          <th>Name</th>
          <th>Email</th>
          <th>Department</th>
          <th>Job Title</th>
          <th class="num">Last Sign-In</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        {user_rows}
      </tbody>
    </table>
  </section>

  <footer>
    M-KOPA Inactive Account Report &mdash; Generated {summary['generated_at']} &mdash; Confidential
  </footer>

</div>
</body>
</html>
"""
    output_path.write_text(html, encoding="utf-8")


# ─── Markdown Report ──────────────────────────────────────────────────────────

def generate_markdown_report(
    summary: dict,
    inactive_users: list[dict],
    output_path: Path,
) -> None:
    """Write an executive Markdown report."""
    lines = [
        "# Inactive User Account Report — M-KOPA",
        "",
        f"> **Generated:** {summary['generated_at']}  ",
        f"> **Inactivity Threshold:** {summary['threshold_days']} days  ",
        f"> **Classification:** Confidential — Internal Use Only",
        "",
        "---",
        "",
        "## Executive Summary",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Total Accounts | {summary['total_accounts']} |",
        f"| Active Accounts | {summary['total_active']} |",
        f"| **Inactive Accounts** | **{summary['total_inactive']}** |",
        f"| Inactivity Rate | {summary['inactive_pct']}% |",
        f"| Never Signed In | {summary['never_signed_in']} |",
        f"| Disabled & Inactive | {summary['disabled_inactive']} |",
        "",
        "---",
        "",
        "## Key Insights",
        "",
    ]

    top_dept = list(summary["dept_stats"].keys())[0] if summary["dept_stats"] else "N/A"
    top_count = summary["dept_stats"][top_dept]["count"] if summary["dept_stats"] else 0

    lines += [
        f"- **{summary['inactive_pct']}%** of all accounts have not signed in "
        f"within {summary['threshold_days']} days, indicating potential orphaned "
        f"or redundant accounts with an associated security risk.",
        "",
        f"- **{top_dept}** has the highest inactive account count ({top_count}), "
        f"and should be the primary focus for access review.",
        "",
        f"- **{summary['never_signed_in']}** account(s) have never signed in — "
        f"candidates for immediate deprovisioning review.",
        "",
        f"- **{summary['disabled_inactive']}** inactive account(s) are already "
        f"disabled but remain provisioned — should be formally deprovisioned.",
        "",
        "---",
        "",
        "## Inactive Accounts by Department",
        "",
        "| Department | Inactive Count | % of Department |",
        "|------------|:--------------:|:---------------:|",
    ]

    for dept, stats in summary["dept_stats"].items():
        lines.append(
            f"| {dept} | {stats['count']} | {stats['pct_of_dept']:.1f}% |"
        )

    lines += [
        "",
        "---",
        "",
        "## Affected Users",
        "",
        "| Name | Email | Department | Job Title | Last Sign-In | Enabled |",
        "|------|-------|------------|-----------|:------------:|:-------:|",
    ]

    for u in sorted(inactive_users, key=lambda x: (x["department"], x["name"])):
        date_str = u["last_signin"].strftime("%Y-%m-%d") if u["last_signin"] else "Never"
        enabled_str = "Yes" if u["enabled"] else "No"
        lines.append(
            f"| {u['name']} | {u['email']} | {u['department']} "
            f"| {u['job_title']} | {date_str} | {enabled_str} |"
        )

    lines += [
        "",
        "---",
        "",
        "*Report generated by M-KOPA Inactive Account Analyzer.*",
    ]

    output_path.write_text("\n".join(lines), encoding="utf-8")


# ─── Entry Point ──────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Identify and report on inactive M-KOPA user accounts."
    )
    parser.add_argument(
        "--input", "-i",
        default="data/sample_users.csv",
        help="Path to the CSV file (default: data/sample_users.csv)",
    )
    parser.add_argument(
        "--threshold", "-t",
        type=int,
        default=90,
        help="Inactivity threshold in days (default: 90)",
    )
    parser.add_argument(
        "--output-dir", "-o",
        default="output",
        help="Directory to write reports into (default: output/)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"\nLoading data from: {args.input}")
    raw_rows = load_and_validate_csv(args.input)
    users = [normalise_row(r) for r in raw_rows]
    print(f"  {len(users)} records loaded.")

    active, inactive = identify_inactive_accounts(users, threshold_days=args.threshold)
    dept_groups = group_by_department(inactive)
    summary = compute_summary(users, inactive, dept_groups, args.threshold)

    print_console_summary(summary, inactive)

    html_path = out_dir / "report_inactive_users.html"
    md_path   = out_dir / "report_inactive_users.md"

    generate_html_report(summary, inactive, html_path)
    generate_markdown_report(summary, inactive, md_path)

    print(f"HTML report saved : {html_path}")
    print(f"Markdown report   : {md_path}\n")


if __name__ == "__main__":
    main()
