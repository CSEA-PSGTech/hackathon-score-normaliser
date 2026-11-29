"""Styled XLSX export (Rankings + Raw Scores) from a result dict."""
import io
import re


def build_xlsx(r):
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, Border, Side, PatternFill

    crit_ids = [c["id"] for c in r["criteria"]]
    wb = Workbook()
    hdr_font = Font(bold=True, color="FFFFFF")
    hdr_fill = PatternFill(start_color="000000", end_color="000000", fill_type="solid")
    thin = Border(*(Side(style="thin"),) * 4)

    def write(ws, headers, data_rows):
        for col, h in enumerate(headers, 1):
            c = ws.cell(row=1, column=col, value=h)
            c.font, c.fill, c.border = hdr_font, hdr_fill, thin
            c.alignment = Alignment(horizontal="center")
        for i, dr in enumerate(data_rows, 2):
            for col, v in enumerate(dr, 1):
                ws.cell(row=i, column=col, value=v).border = thin

    ws1 = wb.active
    ws1.title = "Rankings"
    write(ws1, ["Rank", "Team ID", "Team Name", "Avg Raw Score", "Normalized Score", "Num Judges"],
          [[t["rank"], t["team_id"], t["team_name"], t["avg_raw"], t["normalized"], t["num_judges"]]
           for t in r["ranking"]])
    for col, w in zip("ABCDEF", [8, 16, 26, 16, 18, 12]):
        ws1.column_dimensions[col].width = w

    ws2 = wb.create_sheet("Raw Scores")
    write(ws2, ["Judge", "Team ID", "Team Name"] + crit_ids + ["Raw", "Normalized", "Batch Rank"],
          [[o["judge"], o["team_id"], o["team_name"]] + [o.get(cid, 0) for cid in crit_ids]
           + [round(o["raw"], 2), o.get("score_norm"), o.get("batch_rank")] for o in r["combined"]])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def xlsx_name(result):
    ev = re.sub(r"[^\w.-]+", "_", (result["meta"].get("event") or "results")).strip("_") or "results"
    return f"{ev}_normalized.xlsx"
