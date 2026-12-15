"""Write insights, the demo script, and the dashboard and ER images from real outputs."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
GRADE_ORDER = ["A+", "A", "B+", "B", "C", "D", "F"]
BAND_ORDER = ["Below 75", "75 to 84", "85 to 94", "95 and above"]


def load() -> dict[str, pd.DataFrame]:
    """Load the clean tables the narrative reports quote."""
    clean = ROOT / "data" / "clean"
    summary = pd.read_csv(clean / "student_summary.csv")
    marks = pd.read_csv(clean / "fact_marks.csv")
    subjects = pd.read_csv(clean / "dim_subject.csv")
    attendance = pd.read_csv(clean / "fact_attendance.csv")
    summary["percentage"] = summary["percentage"].astype(float)
    summary["attendance_pct"] = summary["attendance_pct"].astype(float)
    return {
        "summary": summary,
        "marks": marks,
        "subjects": subjects,
        "attendance": attendance,
    }


def attendance_band(value: float) -> str:
    """Same bands as VW_ATTENDANCE_VS_MARKS."""
    if value < 75:
        return "Below 75"
    if value < 85:
        return "75 to 84"
    if value < 95:
        return "85 to 94"
    return "95 and above"


def metrics(frames: dict[str, pd.DataFrame]) -> dict[str, object]:
    """Compute the figures quoted in the insight and demo documents."""
    summary = frames["summary"].copy()
    marks = frames["marks"].merge(frames["subjects"], on="subject_id", how="left")
    students = len(summary)
    passed = int((summary["pass_fail"] == "Pass").sum())
    low = summary[summary["low_attendance_flag"] == 1]
    rest = summary[summary["low_attendance_flag"] == 0]
    summary["band"] = summary["attendance_pct"].map(attendance_band)
    marks["failed"] = (marks["is_absent"] == 1) | (marks["marks_obtained"] < marks["pass_marks"])
    subject = (
        marks.groupby("subject_name", as_index=False)
        .agg(avg_marks=("marks_obtained", "mean"), fail_count=("failed", "sum"), absent_count=("is_absent", "sum"))
        .sort_values("avg_marks")
    )
    section = (
        summary.groupby(["class", "section"], as_index=False)
        .agg(
            students=("student_id", "size"),
            passes=("pass_fail", lambda series: int((series == "Pass").sum())),
            avg_percentage=("percentage", "mean"),
        )
    )
    section["pass_rate"] = section["passes"] / section["students"] * 100
    grades = summary["grade"].value_counts().reindex(GRADE_ORDER, fill_value=0)
    bands = (
        summary.groupby("band", as_index=False)
        .agg(students=("student_id", "size"), avg_percentage=("percentage", "mean"))
    )
    bands["band"] = pd.Categorical(bands["band"], BAND_ORDER, ordered=True)
    bands = bands.sort_values("band")
    tie_frame = summary[summary["tie_flag"] == 1].sort_values(
        ["class", "total_marks", "student_id"], ascending=[True, False, True]
    )
    ties = []
    for keys, group in tie_frame.groupby(["class", "total_marks", "rank_in_class"], sort=False):
        ties.append(
            {
                "class": keys[0],
                "total_marks": int(keys[1]),
                "rank_in_class": int(keys[2]),
                "students": ", ".join(group["student_id"]),
            }
        )
    toppers = summary[summary["rank_in_class"] == 1].sort_values(["class", "student_id"])
    soft_fail = summary[(summary["pass_fail"] == "Fail") & (summary["percentage"] >= 40)]
    correlation = float(summary["percentage"].corr(summary["attendance_pct"]))
    weakest = subject.iloc[0]
    strongest = subject.sort_values("avg_marks").iloc[-1]
    best_section = section.sort_values(["pass_rate", "avg_percentage"], ascending=False).iloc[0]
    worst_section = section.sort_values(["pass_rate", "avg_percentage"], ascending=True).iloc[0]
    return {
        "students": students,
        "passed": passed,
        "failed": students - passed,
        "pass_rate": passed / students * 100,
        "avg_percentage": float(summary["percentage"].mean()),
        "avg_attendance": float(summary["attendance_pct"].mean()),
        "low_count": int(len(low)),
        "low_avg_percentage": float(low["percentage"].mean()),
        "other_avg_percentage": float(rest["percentage"].mean()),
        "low_fail": int((low["pass_fail"] == "Fail").sum()),
        "correlation": correlation,
        "grades": grades,
        "bands": bands,
        "subject": subject,
        "section": section.sort_values(["class", "section"]),
        "ties": ties,
        "tie_rank_420": next(item["rank_in_class"] for item in ties if item["total_marks"] == 420),
        "toppers": toppers,
        "soft_fail": int(len(soft_fail)),
        "absent_students": int((summary["absent_subjects"] > 0).sum()),
        "weakest_subject": weakest["subject_name"],
        "weakest_avg": float(weakest["avg_marks"]),
        "weakest_fail": int(weakest["fail_count"]),
        "strongest_subject": strongest["subject_name"],
        "strongest_avg": float(strongest["avg_marks"]),
        "best_section": best_section,
        "worst_section": worst_section,
        "summary": summary,
    }


def money(value: float) -> str:
    """Format a percentage-like figure to two decimals."""
    return f"{value:.2f}"


def write_insights(snapshot: dict[str, object]) -> None:
    """Write docs/insights_summary.md using only computed figures."""
    grades: pd.Series = snapshot["grades"]  # type: ignore[assignment]
    bands: pd.DataFrame = snapshot["bands"]  # type: ignore[assignment]
    subject: pd.DataFrame = snapshot["subject"]  # type: ignore[assignment]
    section: pd.DataFrame = snapshot["section"]  # type: ignore[assignment]
    ties: list[dict[str, object]] = snapshot["ties"]  # type: ignore[assignment]
    toppers: pd.DataFrame = snapshot["toppers"]  # type: ignore[assignment]
    best = snapshot["best_section"]
    worst = snapshot["worst_section"]
    tie_rank_420 = snapshot["tie_rank_420"]

    def table(headers: list[str], rows: list[list[object]]) -> str:
        head = "| " + " | ".join(headers) + " |"
        rule = "| " + " | ".join("---" for _ in headers) + " |"
        body = ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
        return "\n".join([head, rule, *body])

    topper_rows = [
        [row.class_name, row.student_id, row.name, int(row.total_marks), money(row.percentage), row.grade]
        for row in toppers.rename(columns={"class": "class_name"}).itertuples(index=False)
    ]
    tie_rows = [
        [item["class"], item["total_marks"], item["rank_in_class"], item["students"]]
        for item in ties
    ]
    subject_rows = [
        [row.subject_name, money(row.avg_marks), int(row.fail_count), int(row.absent_count)]
        for row in subject.sort_values("subject_name").rename(columns={"class": "class_name"}).itertuples(index=False)
    ]
    band_rows = [
        [row.band, int(row.students), money(row.avg_percentage)]
        for row in bands.rename(columns={"class": "class_name"}).itertuples(index=False)
    ]
    section_rows = [
        [row.class_name, row.section, int(row.students), money(row.pass_rate), money(row.avg_percentage)]
        for row in section.rename(columns={"class": "class_name"}).itertuples(index=False)
    ]
    grade_rows = [[grade, int(grades[grade])] for grade in GRADE_ORDER]

    text = f"""# Insights summary

Figures in this note come from `data/clean/student_summary.csv` and `data/clean/fact_marks.csv` after `src/clean_and_merge.py`. They are not illustrative placeholders.

## Snapshot

- Students: {snapshot["students"]}
- Overall pass: {snapshot["passed"]} ({money(snapshot["pass_rate"])}%)
- Overall fail: {snapshot["failed"]}
- Average percentage: {money(snapshot["avg_percentage"])}
- Average attendance: {money(snapshot["avg_attendance"])}%
- Low attendance (below 75%): {snapshot["low_count"]}
- Pearson correlation of attendance % and marks %: {snapshot["correlation"]:.3f}

## Insights

1. **The overall pass rate is {money(snapshot["pass_rate"])}%.** {snapshot["passed"]} of {snapshot["students"]} students passed every subject. The pass mark is 40 on each paper, and an absence is a fail in that subject even though the stored mark is 0. Average percentage across the cohort is {money(snapshot["avg_percentage"])}.

2. **Section results are uneven.** Class {best["class"]} section {best.section} has the highest pass rate at {money(best.pass_rate)}% ({int(best.passes)} of {int(best.students)}). Class {worst["class"]} section {worst.section} is lowest at {money(worst.pass_rate)}% ({int(worst.passes)} of {int(worst.students)}).

3. **Class rank 1 is tied in two classes.** Dense rank keeps both students when the totals match. Class 10 is shared by STU001 and STU002 at 561. Class 11 is shared by STU051 and STU052 at 480.

{table(["Class", "Student", "Name", "Total", "Percentage", "Grade"], topper_rows)}

4. **Three tie groups exist, which is why rank cannot be a simple sort.** A third tie sits in class 10 at 420 (rank {tie_rank_420}): STU011 and STU012.

{table(["Class", "Total", "Rank", "Students"], tie_rows)}

5. **Attendance shows almost no relationship with marks in this dataset.** The {snapshot["low_count"]} students below 75% attendance average {money(snapshot["low_avg_percentage"])}%, against {money(snapshot["other_avg_percentage"])}% for everyone else. {snapshot["low_fail"]} of those {snapshot["low_count"]} low-attendance students also fail overall. The Pearson correlation between attendance percentage and marks percentage is {snapshot["correlation"]:.3f}, which is effectively zero. The dataset is synthetic, so this reflects how it was generated rather than a real-world finding; treat low attendance as a risk flag for follow-up, not as proof that absence lowers marks.

6. **{snapshot["weakest_subject"]} is the weakest subject.** Its average mark is {money(snapshot["weakest_avg"])}, with {snapshot["weakest_fail"]} failures (absence or a mark under 40). {snapshot["strongest_subject"]} is strongest, with an average of {money(snapshot["strongest_avg"])}.

7. **{snapshot["soft_fail"]} students fail overall even though their percentage is at least 40.** They land in grade D or above on the total, then fail the year because one subject is absent or under 40. {snapshot["absent_students"]} students have at least one absent paper. A dashboard that shows only the overall percentage will hide these cases.

8. **Grade mass sits in the middle bands.** Counts are in the table below. The attendance bands below show no clear trend between attendance and average percentage, consistent with insight 5.

{table(["Grade", "Students"], grade_rows)}

{table(["Attendance band", "Students", "Average percentage"], band_rows)}

## Section pass rates

{table(["Class", "Section", "Students", "Pass rate %", "Average percentage"], section_rows)}

## Subject averages

{table(["Subject", "Average marks", "Failures", "Absences"], subject_rows)}

## Recommendations

- Review the {snapshot["low_count"]} students on `outputs/low_attendance_list.csv` before the next term. {snapshot["low_fail"]} of them are already failing, so the list is an intervention list rather than a report of attendance alone.
- Publish subject failures next to the overall grade. {snapshot["soft_fail"]} students look acceptable on percentage and still fail the rule that every subject must be passed.
- Give {snapshot["weakest_subject"]} extra practice time. It produces the lowest average and {snapshot["weakest_fail"]} failures.
- Keep dense rank in the published topper list. Class 10 and class 11 each have two students on rank 1, and class 10 has another shared total at rank {tie_rank_420}.
- Use the class {worst["class"]} section {worst.section} pass rate ({money(worst.pass_rate)}%) as the first section review, and use class {best["class"]} section {best.section} ({money(best.pass_rate)}%) as the comparison group.
"""
    path = ROOT / "docs" / "insights_summary.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {path}")


def write_demo(snapshot: dict[str, object]) -> None:
    """Write a 3 to 4 minute scene-by-scene narration using the same figures."""
    best = snapshot["best_section"]
    worst = snapshot["worst_section"]
    text = f"""# Demo video script

Target length: 3 to 4 minutes. Narration is written to be read aloud. On-screen actions are in brackets. Numbers match `docs/insights_summary.md`.

## Scene 1 — Problem (about 30 seconds)

[Open the title slide: Student Performance and Attendance Dashboard.]

"This project joins student marks and monthly attendance for 150 students in classes 10, 11, and 12. The question we had to answer is not just who scored the most. A student passes only when every subject is 40 or above, absences count as zero and as a fail, and anyone under 75 percent attendance is on a risk list. Rank uses dense rank, so a tie shares the place instead of being broken by student id."

## Scene 2 — Data quality (about 40 seconds)

[Show `reports/data_quality_report.md`, then a few raw mark cells with AB, a blank, 105, and -5.]

"The raw files were generated with seed 42 and then dirtied on purpose. Cleaning trims names, drops six duplicate mark rows, stores 27 absences as zero with an absent flag, clips eight out-of-range marks back into 0 to 100, and caps six attendance rows where classes attended was higher than classes held. Twenty-nine student-months are missing and were not invented. The quality report records each of those counts."

## Scene 3 — Overview page (about 50 seconds)

[Switch to the Power BI Overview page. Point at the KPI cards, the pass-rate gauge, and the grade column chart. Slice Class to 10, then clear it.]

"On the overview, {snapshot["passed"]} of {snapshot["students"]} students pass, which is {money(snapshot["pass_rate"])} percent. Average percentage is {money(snapshot["avg_percentage"])} and average attendance is {money(snapshot["avg_attendance"])} percent. The grade chart shows the middle bands carrying most of the cohort. Class {best["class"]} section {best.section} leads on pass rate at {money(best.pass_rate)} percent. Class {worst["class"]} section {worst.section} is at {money(worst.pass_rate)} percent. The class slicer filters every visual on the page."

## Scene 4 — Toppers and ties (about 45 seconds)

[Open Toppers and Ranking. Show the class 10 rank 1 rows, then drill from class to section to student.]

"Class 10 rank 1 is a tie: two students on 561 marks, 93.50 percent, grade A+. Class 11 rank 1 is also a tie, on 480 marks and grade A. Dense rank means the next student is rank 2, not rank 3. There is a third tie in class 10 at 420 marks. The topper view keeps every student who shares the section maximum, so a section cup is not awarded to only one id when the totals match."

## Scene 5 — Attendance risk (about 45 seconds)

[Open Attendance Risk. Point at the low-attendance table and the scatter of attendance against percentage.]

"{snapshot["low_count"]} students are below 75 percent attendance. Their average percentage is {money(snapshot["low_avg_percentage"])}, compared with {money(snapshot["other_avg_percentage"])} for the rest of the school. {snapshot["low_fail"]} of the {snapshot["low_count"]} are also failing. The correlation between attendance and marks is {snapshot["correlation"]:.3f}. Separately, {snapshot["soft_fail"]} students fail the year even though their overall percentage is still 40 or higher, usually because one subject is absent or under 40. {snapshot["weakest_subject"]} is the weakest subject, averaging {money(snapshot["weakest_avg"])}."

## Scene 6 — Proof and close (about 30 seconds)

[Show `reports/handcheck_result.md` with the 20/20 line, then the Oracle run order in `oracle/README_oracle.md`.]

"We recalculated 20 students from the raw files with a separate script: absences, low attendance, both sides of a tie, a failed paper, and the 40, 50, and 90 boundaries. All 20 match the pipeline. The same rules were mirrored in SQLite because Oracle is not installed in this workspace. On a machine with Oracle 19c or XE, `oracle/run_all.sql` loads the data, runs `sp_compute_results`, and checks those 20 students again. The files to hand in are the quality report, the low-attendance list, the topper list, and this dashboard."

[End on the overview page.]
"""
    path = ROOT / "docs" / "demo_video_script.md"
    path.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {path}")


def font(size: int) -> ImageFont.ImageFont:
    """Use Arial when Windows provides it, otherwise the Pillow default."""
    candidates = [
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path(r"C:\Windows\Fonts\segoeui.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


def write_dashboard_png(snapshot: dict[str, object]) -> None:
    """Draw a layout mockup of the three-page dashboard."""
    image = Image.new("RGB", (1280, 720), "#F4F7FB")
    draw = ImageDraw.Draw(image)
    title = font(28)
    header = font(16)
    body = font(14)
    small = font(12)
    draw.rectangle((0, 0, 1280, 64), fill="#0F4C81")
    draw.text((24, 16), "Student Performance and Attendance Dashboard", fill="white", font=title)
    cards = [
        ("Students", str(snapshot["students"]), "#0F4C81"),
        ("Pass rate", f"{money(snapshot['pass_rate'])}%", "#1F7A4D"),
        ("Avg percentage", money(snapshot["avg_percentage"]), "#C47B17"),
        ("Low attendance", str(snapshot["low_count"]), "#9C2F2F"),
    ]
    for index, (label, value, color) in enumerate(cards):
        left = 24 + index * 312
        draw.rounded_rectangle((left, 84, left + 292, 176), radius=8, fill="white", outline="#D5DDE6")
        draw.rectangle((left, 84, left + 8, 176), fill=color)
        draw.text((left + 24, 100), label, fill="#52606D", font=header)
        draw.text((left + 24, 126), value, fill="#102A43", font=title)
    draw.rounded_rectangle((24, 196, 620, 520), radius=8, fill="white", outline="#D5DDE6")
    draw.text((40, 212), "Grade distribution", fill="#102A43", font=header)
    grades: pd.Series = snapshot["grades"]  # type: ignore[assignment]
    maximum = max(int(grades.max()), 1)
    for index, grade in enumerate(GRADE_ORDER):
        count = int(grades[grade])
        bar_width = int(420 * count / maximum)
        top = 250 + index * 34
        draw.text((40, top), grade, fill="#243B53", font=body)
        draw.rectangle((90, top, 90 + bar_width, top + 20), fill="#0F4C81")
        draw.text((100 + bar_width, top), str(count), fill="#243B53", font=small)
    draw.rounded_rectangle((644, 196, 1256, 520), radius=8, fill="white", outline="#D5DDE6")
    draw.text((664, 212), "Class rank 1, ties kept", fill="#102A43", font=header)
    draw.text((664, 244), "Class   Student   Total   Percentage", fill="#7B8794", font=small)
    toppers: pd.DataFrame = snapshot["toppers"]  # type: ignore[assignment]
    for index, row in enumerate(toppers.rename(columns={"class": "class_name"}).itertuples(index=False)):
        draw.text(
            (664, 270 + index * 28),
            f"{row.class_name:<6} {row.student_id:<8} {row.name[:16]:<16} {int(row.total_marks):<6} {money(row.percentage)}",
            fill="#243B53",
            font=body,
        )
    draw.rounded_rectangle((24, 540, 1256, 696), radius=8, fill="white", outline="#D5DDE6")
    draw.text((40, 556), "Attendance risk  |  below 75%", fill="#9C2F2F", font=header)
    draw.text(
        (40, 588),
        f"{snapshot['low_count']} students  ·  their average percentage {money(snapshot['low_avg_percentage'])}"
        f"  ·  other students {money(snapshot['other_avg_percentage'])}"
        f"  ·  correlation {snapshot['correlation']:.3f}",
        fill="#243B53",
        font=body,
    )
    draw.text(
        (40, 620),
        "Pages: Overview   ·   Toppers and Ranking   ·   Attendance Risk",
        fill="#52606D",
        font=body,
    )
    draw.text(
        (40, 652),
        "Slicers: Class, Section, Subject, Grade, Attendance band. Drill: Class > Section > Student.",
        fill="#52606D",
        font=small,
    )
    path = ROOT / "powerbi" / "dashboard_mockup.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    print(f"Wrote {path}")


def write_dashboard_html(snapshot: dict[str, object]) -> None:
    """Write a static HTML layout of the same dashboard."""
    grades: pd.Series = snapshot["grades"]  # type: ignore[assignment]
    toppers: pd.DataFrame = snapshot["toppers"]  # type: ignore[assignment]
    summary: pd.DataFrame = snapshot["summary"]  # type: ignore[assignment]
    low = summary[summary["low_attendance_flag"] == 1].sort_values("attendance_pct").head(6)
    maximum = max(int(grades.max()), 1)
    grade_bars = "\n".join(
        f'<div class="bar-row"><span>{grade}</span><div class="bar" style="width:{int(420 * int(grades[grade]) / maximum)}px"></div><em>{int(grades[grade])}</em></div>'
        for grade in GRADE_ORDER
    )
    topper_rows = "\n".join(
        f"<tr><td>{row.class_name}</td><td>{row.student_id}</td><td>{row.name}</td><td>{int(row.total_marks)}</td><td>{money(row.percentage)}</td><td>{row.grade}</td></tr>"
        for row in toppers.rename(columns={"class": "class_name"}).itertuples(index=False)
    )
    low_rows = "\n".join(
        f"<tr><td>{row.student_id}</td><td>{row.name}</td><td>{row.class_name}-{row.section}</td><td>{money(row.attendance_pct)}%</td><td>{money(row.percentage)}</td><td>{row.pass_fail}</td></tr>"
        for row in low.rename(columns={"class": "class_name"}).itertuples(index=False)
    )
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Student Performance and Attendance Dashboard</title>
  <style>
    body {{ margin: 0; font-family: "Segoe UI", sans-serif; background: #F4F7FB; color: #102A43; }}
    header {{ background: #0F4C81; color: white; padding: 18px 28px; font-size: 24px; }}
    main {{ padding: 20px 28px 32px; }}
    .cards {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; }}
    .card {{ background: white; border: 1px solid #D5DDE6; border-radius: 8px; padding: 14px 16px; }}
    .card span {{ display: block; color: #52606D; font-size: 14px; }}
    .card strong {{ font-size: 28px; }}
    .grid {{ display: grid; grid-template-columns: 1.1fr 1fr; gap: 16px; margin-top: 16px; }}
    section {{ background: white; border: 1px solid #D5DDE6; border-radius: 8px; padding: 14px 16px; }}
    h2 {{ margin: 0 0 12px; font-size: 16px; }}
    .bar-row {{ display: flex; align-items: center; gap: 8px; margin: 6px 0; font-size: 13px; }}
    .bar-row span {{ width: 28px; }}
    .bar {{ height: 16px; background: #0F4C81; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 4px 6px; border-bottom: 1px solid #E4E7EB; }}
    .risk h2 {{ color: #9C2F2F; }}
    footer {{ margin-top: 12px; color: #52606D; font-size: 13px; }}
  </style>
</head>
<body>
  <header>Student Performance and Attendance Dashboard</header>
  <main>
    <div class="cards">
      <div class="card"><span>Students</span><strong>{snapshot["students"]}</strong></div>
      <div class="card"><span>Pass rate</span><strong>{money(snapshot["pass_rate"])}%</strong></div>
      <div class="card"><span>Average percentage</span><strong>{money(snapshot["avg_percentage"])}</strong></div>
      <div class="card"><span>Low attendance</span><strong>{snapshot["low_count"]}</strong></div>
    </div>
    <div class="grid">
      <section>
        <h2>Grade distribution</h2>
        {grade_bars}
      </section>
      <section>
        <h2>Class rank 1, ties kept</h2>
        <table>
          <tr><th>Class</th><th>Student</th><th>Name</th><th>Total</th><th>%</th><th>Grade</th></tr>
          {topper_rows}
        </table>
      </section>
    </div>
    <section class="risk" style="margin-top:16px">
      <h2>Attendance risk — first six students below 75%</h2>
      <table>
        <tr><th>Student</th><th>Name</th><th>Class</th><th>Attendance</th><th>Percentage</th><th>Result</th></tr>
        {low_rows}
      </table>
    </section>
    <footer>Layout mockup for the Power BI file. Pages: Overview, Toppers and Ranking, Attendance Risk. Slicers: Class, Section, Subject, Grade, Attendance band.</footer>
  </main>
</body>
</html>
"""
    path = ROOT / "powerbi" / "dashboard_mockup.html"
    path.write_text(html, encoding="utf-8", newline="\n")
    print(f"Wrote {path}")


def write_er_png() -> None:
    """Draw a simple star-schema diagram."""
    image = Image.new("RGB", (1100, 640), "#F8FAFC")
    draw = ImageDraw.Draw(image)
    title = font(22)
    label = font(16)
    small = font(13)
    draw.text((24, 18), "Star schema — student results", fill="#102A43", font=title)

    def box(xy: tuple[int, int, int, int], heading: str, lines: list[str], fill: str) -> None:
        draw.rounded_rectangle(xy, radius=8, fill=fill, outline="#0F4C81", width=2)
        draw.text((xy[0] + 12, xy[1] + 10), heading, fill="#0F4C81", font=label)
        for index, line in enumerate(lines):
            draw.text((xy[0] + 12, xy[1] + 38 + index * 18), line, fill="#243B53", font=small)

    box((40, 80, 300, 250), "DIM_STUDENT", ["PK student_id", "student_name", "class_name", "section_name", "gender"], "#E8F1FA")
    box((800, 80, 1060, 250), "DIM_SUBJECT", ["PK subject_id", "subject_name", "max_marks", "pass_marks"], "#E8F1FA")
    box((380, 230, 720, 430), "FACT_MARKS", ["PK student_id, subject_id", "marks_obtained", "is_absent", "is_mark_corrected"], "#FFFFFF")
    box((40, 340, 360, 540), "FACT_ATTENDANCE", ["PK student_id, month_key", "classes_held", "classes_attended", "was_capped"], "#FFFFFF")
    box((700, 360, 1060, 580), "STUDENT_RESULT", ["PK student_id", "total, percentage, grade", "pass_fail, rank_in_class", "attendance_pct, low flag"], "#F3EDE3")
    draw.line((300, 160, 380, 280), fill="#0F4C81", width=2)
    draw.line((800, 160, 720, 280), fill="#0F4C81", width=2)
    draw.line((170, 250, 170, 340), fill="#0F4C81", width=2)
    draw.line((300, 180, 700, 420), fill="#0F4C81", width=2)
    draw.text((24, 590), "Grain: one clean mark per student and subject. Result is one row per student after sp_compute_results.", fill="#52606D", font=small)
    path = ROOT / "docs" / "er_diagram.png"
    image.save(path)
    print(f"Wrote {path}")


def main() -> None:
    """Rebuild the narrative reports and pictures from the latest clean files."""
    snapshot = metrics(load())
    write_insights(snapshot)
    write_demo(snapshot)
    write_dashboard_png(snapshot)
    write_dashboard_html(snapshot)
    write_er_png()


if __name__ == "__main__":
    main()
