from pathlib import Path

from openpyxl import load_workbook

from ci.positioning import (
    analyze,
    export_xlsx,
    make_saturation_chart,
    make_timeline_chart,
)


def synthetic_result():
    return analyze(
        {
            "alpha.example": [
                {
                    "final_url": "https://alpha.example/",
                    "text": "Fast and clear",
                    "title": "Fast",
                    "headings": ["Clear"],
                },
                {
                    "final_url": "https://alpha.example/post",
                    "text": "Fast",
                    "published": "2025-04",
                },
            ],
            "beta.example": [
                {
                    "final_url": "https://beta.example/",
                    "text": "Clear",
                    "title": "Simple",
                }
            ],
        },
        {"Velocity": ["fast"], "Clarity": ["clear"]},
    )


def test_export_xlsx_writes_auditable_sheets_and_formulas(tmp_path):
    output = export_xlsx(
        synthetic_result(), tmp_path / "analysis.xlsx", focus_domain="alpha.example"
    )

    workbook = load_workbook(output, data_only=False)

    assert workbook.sheetnames == [
        "Summary",
        "Presence",
        "Mentions",
        "Terms",
        "Headings",
        "Timeline",
    ]
    assert workbook["Presence"]["D2"].value == "=SUM(B2:C2)"
    assert workbook["Presence"]["E2"].value == "=D2/2"
    assert workbook["Headings"]["D2"].value == "=SUM(B2:C2)"
    assert workbook["Headings"]["E2"].value == "=COUNTIF(B2:C2,\">0\")/2"
    assert workbook["Timeline"]["B2"].value == "2025-04"
    for sheet in workbook.worksheets:
        assert sheet.sheet_view.showGridLines is False
        assert sheet.page_setup.orientation == "landscape"
        assert sheet.page_setup.fitToWidth == 1


def test_charts_are_created_for_data_and_missing_dates(tmp_path):
    result = synthetic_result()
    saturation = make_saturation_chart(result, tmp_path / "saturation.png")
    timeline = make_timeline_chart(
        result, tmp_path / "timeline.png", ["Velocity", "Clarity"]
    )

    assert saturation.stat().st_size > 1_000
    assert timeline.stat().st_size > 1_000

    result["timeline"] = {"Velocity": {}, "Clarity": {}}
    empty_timeline = make_timeline_chart(
        result, tmp_path / "empty-timeline.png", ["Velocity"]
    )
    assert Path(empty_timeline).stat().st_size > 1_000
