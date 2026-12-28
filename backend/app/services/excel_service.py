from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill


def generate_report_excel(title: str, summary_rows: list[tuple[str, str | float | int]], sheets: dict[str, tuple[list[str], list[list]]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"

    header_fill = PatternFill(start_color="059669", end_color="059669", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    ws.append([f"SolarCare Pro - {title}"])
    ws["A1"].font = Font(size=14, bold=True)
    ws.append([])
    ws.append(["Metric", "Value"])
    for cell in ws[3]:
        cell.fill = header_fill
        cell.font = header_font

    for k, v in summary_rows:
        ws.append([k, v])

    ws.column_dimensions["A"].width = 36
    ws.column_dimensions["B"].width = 24

    for sheet_name, (headers, rows) in sheets.items():
        s = wb.create_sheet(title=sheet_name[:31])
        s.append(headers)
        for cell in s[1]:
            cell.fill = header_fill
            cell.font = header_font
        for row in rows:
            s.append(row)
        for col_cells in s.columns:
            max_len = max((len(str(c.value or "")) for c in col_cells), default=10)
            s.column_dimensions[col_cells[0].column_letter].width = min(max_len + 4, 40)

    out = BytesIO()
    wb.save(out)
    return out.getvalue()
