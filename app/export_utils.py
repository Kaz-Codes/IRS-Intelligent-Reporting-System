from io import BytesIO
from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font


XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _cell(value):
    
    
    if value is None:
        return ""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime) and value.tzinfo is not None:


        return value.astimezone().replace(tzinfo=None)
    if isinstance(value, (str, int, float, date, datetime, bool)):
        return value
    return str(value)


def xlsx_response(filename, headers, rows, sheet_title="Export"):
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title

    ws.append(list(headers))
    for cell in ws[1]:
        cell.font = Font(bold=True)

    for row in rows:
        ws.append([_cell(v) for v in row])

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def xlsx_workbook(sheets):


    """Several sheets in one download — `sheets` is [(title, headers, rows)],
    or [(title, banners, headers, rows)] for a sheet with a grouped header.

    Same cell rules as xlsx_response; the header row is bold and frozen so a
    wide sheet keeps its column names in view.

    A BANNER ROW is the two-row header the transportation sheets use: one
    label spanning each group of columns ("Freight Information") above the
    column names. `banners` is parallel to `headers` — one entry per column,
    repeated across the group — and runs of the same label are merged, which
    is what makes it read as one spanning cell rather than the same word
    printed six times. `None` (or a list of all None) means no banner row,
    and the sheet behaves exactly as before.
    """
    wb = Workbook()
    wb.remove(wb.active)

    for sheet in sheets:
        if len(sheet) == 4:
            title, banners, headers, rows = sheet
        else:
            title, headers, rows = sheet
            banners = None

        ws = wb.create_sheet(title=title[:31])          

        if banners and any(banners):
            ws.append([b or "" for b in banners])
            for cell in ws[1]:
                cell.font = Font(bold=True)


            start = 0
            for i in range(1, len(banners) + 1):
                if i == len(banners) or banners[i] != banners[start]:
                    if banners[start] and i - start > 1:
                        ws.merge_cells(start_row=1, start_column=start + 1,
                                       end_row=1, end_column=i)
                    start = i

        header_row = ws.max_row + 1 if (banners and any(banners)) else 1
        ws.append(list(headers))
        for cell in ws[header_row]:
            cell.font = Font(bold=True)
        ws.freeze_panes = f"A{header_row + 1}"
        for row in rows:
            ws.append([_cell(v) for v in row])
        
        for i, header in enumerate(headers, start=1):
            ws.column_dimensions[ws.cell(row=header_row, column=i).column_letter].width = min(max(len(str(header)) + 2, 12), 40)

    return wb


def xlsx_workbook_response(filename, sheets):

    buffer = BytesIO()
    xlsx_workbook(sheets).save(buffer)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
