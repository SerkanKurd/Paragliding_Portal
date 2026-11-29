"""Tek sayfalık, düz bir tabloyu .xlsx olarak yazar (yalnızca standart kütüphane).

.xlsx, içinde XML dosyaları olan bir zip'tir. Binlerce satırlık basit tablolarda
openpyxl/pandas'a göre çok daha hızlıdır. Desteklenen hücre tipleri: str, int, float,
datetime (saat dilimsiz) ve None (boş hücre).
"""

import io
import re
import zipfile
from datetime import datetime
from itertools import chain
from xml.sax.saxutils import escape

MAX_CELL_LENGTH = 32767  # Excel'in hücre başına karakter sınırı
EXCEL_EPOCH = datetime(1899, 12, 30)
# XML 1.0'da bulunamayan karakterler; dosyada kalırlarsa Excel dosyayı açamaz.
INVALID_XML_CHARS = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff￾￿]")

_XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_DOC_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG = "http://schemas.openxmlformats.org/package/2006"
_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml"

_STATIC_PARTS = {
    "[Content_Types].xml": (
        f'{_XML}<Types xmlns="{_PKG}/content-types">'
        '<Default Extension="rels"'
        ' ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{_TYPE}.sheet.main+xml"/>'
        f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{_TYPE}.worksheet+xml"/>'
        f'<Override PartName="/xl/styles.xml" ContentType="{_TYPE}.styles+xml"/>'
        f'<Override PartName="/xl/sharedStrings.xml" ContentType="{_TYPE}.sharedStrings+xml"/>'
        "</Types>"
    ),
    "_rels/.rels": (
        f'{_XML}<Relationships xmlns="{_PKG}/relationships">'
        f'<Relationship Id="rId1" Type="{_DOC_REL}/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    ),
    "xl/workbook.xml": (
        f'{_XML}<workbook xmlns="{_MAIN}" xmlns:r="{_DOC_REL}">'
        '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>'
    ),
    "xl/_rels/workbook.xml.rels": (
        f'{_XML}<Relationships xmlns="{_PKG}/relationships">'
        f'<Relationship Id="rId1" Type="{_DOC_REL}/worksheet" Target="worksheets/sheet1.xml"/>'
        f'<Relationship Id="rId2" Type="{_DOC_REL}/styles" Target="styles.xml"/>'
        f'<Relationship Id="rId3" Type="{_DOC_REL}/sharedStrings" Target="sharedStrings.xml"/>'
        "</Relationships>"
    ),
    # Stil 0: varsayılan, stil 1: tarih-saat. Biçim küçük harfli olmalı: macOS önizlemesi
    # büyük harfli DD'yi yılın günü olarak gösterir (5 Temmuz -> 2025-07-186).
    "xl/styles.xml": (
        f'{_XML}<styleSheet xmlns="{_MAIN}">'
        '<numFmts count="1"><numFmt numFmtId="164" formatCode="yyyy-mm-dd hh:mm:ss"/></numFmts>'
        '<fonts count="1"><font><sz val="11"/><name val="Calibri"/><family val="2"/></font></fonts>'
        '<fills count="2"><fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
        "</cellXfs>"
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        "</styleSheet>"
    ),
}


def _column_letter(index):
    """0 -> A, 25 -> Z, 26 -> AA"""
    letters = ""
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(ord("A") + remainder) + letters
    return letters


def write_xlsx(header, rows):
    """Başlık ve satırlardan oluşan tabloyu .xlsx dosyası olarak (bytes) döndürür."""
    letters = [_column_letter(i) for i in range(len(header))]
    # Metinler ortak tabloda bir kez tutulur; her satırda yinelenen uzun bir metin
    # (ör. dosyadan gelen pilot adı) dosyayı ve belleği şişirmez.
    strings = {}

    def cell(ref, value):
        if value is None or value == "":
            return ""
        if isinstance(value, str):
            # Metin olarak yazılır; "=" ile başlasa bile formül olarak çalışmaz.
            return f'<c r="{ref}" t="s"><v>{strings.setdefault(value, len(strings))}</v></c>'
        if isinstance(value, datetime):
            delta = value - EXCEL_EPOCH
            return f'<c r="{ref}" s="1"><v>{delta.days + delta.seconds / 86400!r}</v></c>'
        return f'<c r="{ref}"><v>{value!r}</v></c>'

    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in _STATIC_PARTS.items():
            archive.writestr(name, content)

        # Satırlar belleğe toplanmadan doğrudan zip'e yazılır.
        with (
            archive.open("xl/worksheets/sheet1.xml", "w") as raw,
            io.TextIOWrapper(raw, encoding="utf-8", newline="") as sheet,
        ):
            sheet.write(f'{_XML}<worksheet xmlns="{_MAIN}"><sheetData>')
            for number, row in enumerate(chain([header], rows), start=1):
                cells = "".join(
                    cell(f"{letter}{number}", value)
                    for letter, value in zip(letters, row, strict=True)
                )
                sheet.write(f'<row r="{number}">{cells}</row>')
            sheet.write("</sheetData></worksheet>")

        items = "".join(
            '<si><t xml:space="preserve">'
            + escape(INVALID_XML_CHARS.sub("", text)[:MAX_CELL_LENGTH])
            + "</t></si>"
            for text in strings
        )
        archive.writestr(
            "xl/sharedStrings.xml",
            f'{_XML}<sst xmlns="{_MAIN}" uniqueCount="{len(strings)}">{items}</sst>',
        )
    return output.getvalue()
