from django.test import SimpleTestCase

from pages.utilities.IGC_file_parse import (
    IGCParseError,
    fligth_data_to_json,
    getdata,
    parse_trackpoint,
)

# B HHMMSS DDMMmmmN DDDMMmmmE A PPPPP GGGGG
B1 = "B1019084001872N03219696EA0106801130"
B2 = "B1019094001871N03219696EA0106801129"


def igc(*lines):
    return "\r\n".join(lines) + "\r\n"


class ParseTrackpointTests(SimpleTestCase):
    def test_fields(self):
        p = parse_trackpoint(B1)
        self.assertEqual(p["seconds"], 10 * 3600 + 19 * 60 + 8)
        self.assertAlmostEqual(p["latitude"], 40 + 1.872 / 60)
        self.assertAlmostEqual(p["longitude"], 32 + 19.696 / 60)
        # IGC standardı: önce basınç, sonra GPS irtifası
        self.assertEqual(p["pressure_altitude_m"], 1068)
        self.assertEqual(p["gps_altitude_m"], 1130)

    def test_south_west_and_negative_altitude(self):
        p = parse_trackpoint("B1200003330000S07030000WA-0012-0005")
        self.assertAlmostEqual(p["latitude"], -33.5)
        self.assertAlmostEqual(p["longitude"], -70.5)
        self.assertEqual(p["pressure_altitude_m"], -12)
        self.assertEqual(p["gps_altitude_m"], -5)

    def test_extra_fields_after_altitudes_are_ignored(self):
        self.assertIsNotNone(parse_trackpoint(B1 + "0120513"))

    def test_invalid_lines_return_none(self):
        for line in ("B10190", "B1019084001872X03219696EA0106801130", "B9919084001872N03219696EA0106801130", ""):
            self.assertIsNone(parse_trackpoint(line), line)


class GetDataTests(SimpleTestCase):
    def test_new_and_old_date_formats(self):
        for header in ("HFDTEDATE:050725,01", "HFDTE050725"):
            df = getdata(igc(header, B1))
            self.assertEqual(str(df["datetime"].iloc[0]), "2025-07-05 10:19:08")

    def test_pilot_variants_and_missing_pilot(self):
        self.assertEqual(getdata(igc("HFDTE050725", "HFPLTPILOTINCHARGE: Ayşe Yılmaz", B1))["pilot"].iloc[0], "Ayşe Yılmaz")
        self.assertEqual(getdata(igc("HFDTE050725", "HFPLTPILOT:Ali", B1))["pilot"].iloc[0], "Ali")
        self.assertEqual(getdata(igc("HFDTE050725", B1))["pilot"].iloc[0], "")

    def test_skips_broken_b_lines(self):
        df = getdata(igc("HFDTE050725", B1, "B1019", "BXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX", B2))
        self.assertEqual(len(df), 2)

    def test_duplicate_times_removed(self):
        self.assertEqual(len(getdata(igc("HFDTE050725", B1, B1, B2))), 2)

    def test_midnight_rollover(self):
        df = getdata(igc("HFDTE050725", "B2359594001872N03219696EA0106801130", "B0000014001872N03219696EA0106801130"))
        self.assertEqual(str(df["datetime"].iloc[1]), "2025-07-06 00:00:01")

    def test_missing_date(self):
        with self.assertRaisesMessage(IGCParseError, "uçuş tarihi"):
            getdata(igc(B1))

    def test_invalid_date(self):
        with self.assertRaisesMessage(IGCParseError, "geçersiz"):
            getdata(igc("HFDTE993425", B1))

    def test_no_valid_b_records(self):
        with self.assertRaisesMessage(IGCParseError, "B satırı"):
            getdata(igc("HFDTE050725", "B123"))

    def test_json_uses_gps_altitude(self):
        self.assertEqual(fligth_data_to_json(igc("HFDTE050725", B1)), "[[32.3282666667,40.0312,1130]]")
