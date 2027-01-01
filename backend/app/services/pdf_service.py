from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_invoice_pdf(invoice_data: dict, company_settings: dict) -> bytes:
    """Generates a clean Indian GST-compliant PDF tax invoice."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    styles = getSampleStyleSheet()
    story = []

    currency = company_settings.get("currency_symbol", "INR ")
    if currency == "₹":
        currency = "Rs. "

    story.append(Paragraph(f"<b>{company_settings.get('company_name', 'SolarCare Pro')}</b>", styles["Title"]))
    story.append(Paragraph(f"<b>Proprietor / Owner: {company_settings.get('owner_name', 'Basavaraj Biradar')}</b>", styles["Normal"]))
    if company_settings.get("company_address"):
        story.append(Paragraph(f"{company_settings.get('company_address')}", styles["Normal"]))
    story.append(Paragraph(f"GSTIN: {company_settings.get('company_gstin') or 'N/A'} | Phone: {company_settings.get('company_phone') or 'N/A'}", styles["Normal"]))
    story.append(Spacer(1, 8))

    meta_table = Table(
        [
            ["TAX INVOICE", f"Invoice #: {invoice_data['invoice_number']}"],
            [f"Bill To: {invoice_data['customer_name']}", f"Invoice Date: {invoice_data['invoice_date']}"],
            [f"Customer GSTIN: {invoice_data.get('customer_gstin') or 'N/A'}", f"Due Date: {invoice_data['due_date']}"],
            [f"Status: {invoice_data['status'].upper()}", f"Billing Cycle: {invoice_data['billing_cycle'].upper()}"],
        ],
        colWidths=[105 * mm, 69 * mm],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#059669")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#E2E8F0")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 10))

    rows = [["#", "Description", "Approved Panels", "Rate", "Amount"]]
    for idx, item in enumerate(invoice_data.get("items", []), start=1):
        rows.append(
            [
                str(idx),
                item["description"],
                str(item["approved_panels"]),
                f"{currency}{float(item['unit_rate']):.2f}",
                f"{currency}{float(item['line_total']):,.2f}",
            ]
        )

    items_table = Table(rows, colWidths=[12 * mm, 82 * mm, 28 * mm, 24 * mm, 28 * mm])
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#E2E8F0")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(items_table)
    story.append(Spacer(1, 10))

    totals = [
        ["Subtotal", f"{currency}{float(invoice_data['subtotal']):,.2f}"],
        ["Additional Charges", f"{currency}{float(invoice_data['additional_charges']):,.2f}"],
        ["Discount", f"- {currency}{float(invoice_data['discount_amount']):,.2f}"],
    ]
    if float(invoice_data.get("igst_amount", 0)) > 0:
        totals.append([f"IGST ({invoice_data['gst_percent']}%)", f"{currency}{float(invoice_data['igst_amount']):,.2f}"])
    else:
        half_gst = float(invoice_data["gst_percent"]) / 2.0
        totals.append([f"CGST ({half_gst:.1f}%)", f"{currency}{float(invoice_data['cgst_amount']):,.2f}"])
        totals.append([f"SGST ({half_gst:.1f}%)", f"{currency}{float(invoice_data['sgst_amount']):,.2f}"])

    totals.extend(
        [
            ["GRAND TOTAL", f"{currency}{float(invoice_data['total_amount']):,.2f}"],
            ["Amount Paid", f"{currency}{float(invoice_data['amount_paid']):,.2f}"],
            ["Balance Due", f"{currency}{float(invoice_data['balance_due']):,.2f}"],
        ]
    )

    tot_table = Table(totals, colWidths=[126 * mm, 48 * mm])
    tot_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("FONTNAME", (0, -3), (-1, -3), "Helvetica-Bold"),
                ("BACKGROUND", (0, -3), (-1, -3), colors.HexColor("#ECFDF5")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#E2E8F0")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(tot_table)
    story.append(Spacer(1, 14))
    story.append(Paragraph("Thank you for choosing SolarCare Pro for your commercial solar maintenance.", styles["Italic"]))

    doc.build(story)
    return buffer.getvalue()


def generate_payslip_pdf(data: dict) -> bytes:
    """Generates an individual employee PDF payslip with SolarCare Pro & Basavaraj Biradar header."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"<b>{data.get('company_name', 'SolarCare Pro')}</b>", styles["Title"]),
        Paragraph(f"Proprietor / Owner: <b>{data.get('owner_name', 'Basavaraj Biradar')}</b> | PAYSLIP", styles["Normal"]),
        Spacer(1, 10),
    ]

    meta = Table(
        [
            ["Payslip #", data["payslip_number"], "Salary Month", data["period_label"]],
            ["Employee", data["employee_name"], "Employee ID", data["employee_code"]],
            ["Attended Shifts", str(data["attended_shifts"]), "Morning / Evening", f"{data['morning_shifts']} / {data['evening_shifts']}"],
            ["Working Hours", f"{data['working_hours']:.2f} hrs", "Salary Type", data["salary_type"].replace("_", " ").title()],
        ],
        colWidths=[34 * mm, 53 * mm, 36 * mm, 51 * mm],
    )
    meta.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ECFDF5")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#E2E8F0")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta)
    story.append(Spacer(1, 12))

    fin = Table(
        [
            ["Earnings / Deductions", "Amount (INR)"],
            ["Basic Earnings", f"Rs. {data['basic_earnings']:,.2f}"],
            ["Allowances", f"Rs. {data['allowances']:,.2f}"],
            ["Overtime Earnings", f"Rs. {data['overtime_earnings']:,.2f}"],
            ["Gross Salary", f"Rs. {data['gross_salary']:,.2f}"],
            ["Advance Deduction", f"- Rs. {data['advance_deduction']:,.2f}"],
            ["Other Deductions", f"- Rs. {data['other_deductions']:,.2f}"],
            ["NET PAYABLE", f"Rs. {data['net_payable']:,.2f}"],
            ["Amount Paid", f"Rs. {data['amount_paid']:,.2f}"],
            ["Outstanding Salary", f"Rs. {data['balance_due']:,.2f}"],
            ["Payment Status", data["payment_status"].upper()],
        ],
        colWidths=[116 * mm, 58 * mm],
    )
    fin.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#059669")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ALIGN", (1, 1), (1, -1), "RIGHT"),
                ("FONTNAME", (0, 7), (-1, 7), "Helvetica-Bold"),
                ("BACKGROUND", (0, 7), (-1, 7), colors.HexColor("#ECFDF5")),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#E2E8F0")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(fin)
    story.append(Spacer(1, 14))
    story.append(Paragraph("This is a system-generated payslip issued by SolarCare Pro.", styles["Italic"]))

    doc.build(story)
    return buffer.getvalue()


def generate_report_pdf(title: str, summary_rows: list[tuple[str, str]], table_headers: list[str], table_rows: list[list[str]]) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"<b>SolarCare Pro — {title}</b>", styles["Title"]),
        Paragraph("Authorized Business Owner: <b>Basavaraj Biradar</b>", styles["Normal"]),
        Spacer(1, 8),
    ]

    if summary_rows:
        st = Table([["Metric", "Value"]] + [[k, v] for k, v in summary_rows], colWidths=[100 * mm, 76 * mm])
        st.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0284C7")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#E2E8F0")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(st)
        story.append(Spacer(1, 12))

    if table_headers and table_rows:
        col_w = 176 * mm / len(table_headers)
        dt = Table([table_headers] + table_rows, colWidths=[col_w] * len(table_headers))
        dt.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#E2E8F0")),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(dt)

    doc.build(story)
    return buffer.getvalue()


def generate_payslip_pdf(data: dict) -> bytes:
    """Generates an individual employee PDF payslip with SolarCare Pro & Basavaraj Biradar header."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"<b>{data.get('company_name', 'SolarCare Pro')}</b>", styles["Title"]),
        Paragraph(f"Proprietor / Owner: <b>{data.get('owner_name', 'Basavaraj Biradar')}</b> | PAYSLIP", styles["Normal"]),
        Spacer(1, 10),
    ]

    meta = Table(
        [
            ["Payslip #", data["payslip_number"], "Salary Month", data["period_label"]],
            ["Employee", data["employee_name"], "Employee ID", data["employee_code"]],
            ["Attended Shifts", str(data["attended_shifts"]), "Morning / Evening", f"{data['morning_shifts']} / {data['evening_shifts']}"],
            ["Working Hours", f"{data['working_hours']:.2f} hrs", "Salary Type", data["salary_type"].replace("_", " ").title()],
        ],
        colWidths=[34 * mm, 53 * mm, 36 * mm, 51 * mm],
    )
    meta.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ECFDF5")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#E2E8F0")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta)
    story.append(Spacer(1, 12))

    fin = Table(
        [
            ["Earnings / Deductions", "Amount (INR)"],
            ["Basic Earnings", f"Rs. {data['basic_earnings']:,.2f}"],
            ["Allowances", f"Rs. {data['allowances']:,.2f}"],
            ["Overtime Earnings", f"Rs. {data['overtime_earnings']:,.2f}"],
            ["Gross Salary", f"Rs. {data['gross_salary']:,.2f}"],
            ["Advance Deduction", f"- Rs. {data['advance_deduction']:,.2f}"],
            ["Other Deductions", f"- Rs. {data['other_deductions']:,.2f}"],
            ["NET PAYABLE", f"Rs. {data['net_payable']:,.2f}"],
            ["Amount Paid", f"Rs. {data['amount_paid']:,.2f}"],
            ["Outstanding Salary", f"Rs. {data['balance_due']:,.2f}"],
            ["Payment Status", data["payment_status"].upper()],
        ],
        colWidths=[116 * mm, 58 * mm],
    )
    fin.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#059669")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ALIGN", (1, 1), (1, -1), "RIGHT"),
                ("FONTNAME", (0, 7), (-1, 7), "Helvetica-Bold"),
                ("BACKGROUND", (0, 7), (-1, 7), colors.HexColor("#ECFDF5")),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#E2E8F0")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(fin)
    story.append(Spacer(1, 14))
    story.append(Paragraph("This is a system-generated payslip issued by SolarCare Pro.", styles["Italic"]))

    doc.build(story)
    return buffer.getvalue()
