import io
import zipfile
from datetime import datetime
from xml.etree import ElementTree

from django.test import SimpleTestCase
from openpyxl import load_workbook

from pages.utilities.IGC_file_parse import COLUMNS, convert_igc_to_excel
from pages.utilities.xlsx_writer import MAX_CELL_LENGTH, _column_letter, write_xlsx


def read(data):
    """Üretilen dosyayı bağımsız bir kütüphaneyle (openpyxl) okur."""
    return load_workbook(io.BytesIO(data)).active


class WriteXlsxTests(SimpleTestCase):
    def test_values_and_types(self):
        when = datetime(2025, 7, 5, 23, 59, 59)
        sheet = read(write_xlsx(["a", "b", "c", "d", "e"], [["Ayşe", when, 40.0312, -12, None]]))
        self.assertEqual(sheet.title, "Sheet1")
        self.assertEqual(
            list(sheet.iter_rows(values_only=True)),
            [("a", "b", "c", "d", "e"), ("Ayşe", when, 40.0312, -12, None)],
        )
        self.assertEqual(sheet["B2"].number_format, "yyyy-mm-dd hh:mm:ss")

    def test_every_second_of_a_day_round_trips(self):
        times = [datetime(2025, 7, 5, s // 3600, s // 60 % 60, s % 60) for s in range(0, 86400, 7)]
        sheet = read(write_xlsx(["t"], ([t] for t in times)))
        self.assertEqual([row[0] for row in sheet.iter_rows(min_row=2, values_only=True)], times)

    def test_special_characters(self):
        text = "  <Ali> & \"Veli\" 'x'  "
        self.assertEqual(read(write_xlsx(["t"], [[text]]))["A2"].value, text)

    def test_invalid_xml_characters_are_removed(self):
        sheet = read(write_xlsx(["t"], [["A\x00\x0b\x1f\ud800￿B"]]))
        self.assertEqual(sheet["A2"].value, "AB")

    def test_formula_like_text_stays_text(self):
        cell = read(write_xlsx(["t"], [['=HYPERLINK("http://example.com")']]))["A2"]
        self.assertEqual(cell.data_type, "s")
        self.assertEqual(cell.value, '=HYPERLINK("http://example.com")')

    def test_long_repeated_text_is_stored_once_and_truncated(self):
        data = write_xlsx(["t"], (["x" * 100_000] for _ in range(1000)))
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertLess(sum(i.file_size for i in archive.infolist()), 200_000)
        sheet = read(data)
        self.assertEqual(len(sheet["A2"].value), MAX_CELL_LENGTH)
        self.assertEqual(sheet["A1001"].value, sheet["A2"].value)

    def test_all_parts_are_well_formed_xml(self):
        with zipfile.ZipFile(io.BytesIO(write_xlsx(["t"], [["x"]]))) as archive:
            self.assertIsNone(archive.testzip())
            for name in archive.namelist():
                ElementTree.fromstring(archive.read(name))

    def test_column_letters(self):
        self.assertEqual([_column_letter(i) for i in (0, 25, 26, 701, 702)], ["A", "Z", "AA", "ZZ", "AAA"])


class ConvertIgcToExcelTests(SimpleTestCase):
    def test_converts_flight(self):
        sheet = read(
            convert_igc_to_excel(
                "HFDTE050725\nHFPLTPILOT:Ayşe Yılmaz\nB1019084001872N03219696EA0106801130\n"
            )
        )
        header, row = sheet.iter_rows(values_only=True)
        self.assertEqual(header, COLUMNS)
        self.assertEqual(row[:2], ("Ayşe Yılmaz", datetime(2025, 7, 5, 10, 19, 8)))
        self.assertAlmostEqual(row[2], 40 + 1.872 / 60)
        self.assertAlmostEqual(row[3], 32 + 19.696 / 60)
        self.assertEqual(row[4:], (1130, 1068))
