import json
import os
import re
from datetime import datetime, timedelta

from django.conf import settings

from .xlsx_writer import write_xlsx

COLUMNS = (
    "pilot",
    "datetime",
    "latitude",
    "longitude",
    "gps_altitude_m",
    "pressure_altitude_m",
)

# B kaydı (IGC standardı):
# B HHMMSS DDMMmmm[N/S] DDDMMmmm[E/W] [A/V] PPPPP(basınç irtifası) GGGGG(GPS irtifası)
B_RECORD = re.compile(
    r"^B(\d{2})(\d{2})(\d{2})"
    r"(\d{2})(\d{5})([NS])"
    r"(\d{3})(\d{5})([EW])"
    r"[AV]"
    r"(-\d{4}|\d{5})(-\d{4}|\d{5})"
)
# HFDTE280709 (eski) veya HFDTEDATE:280709,01 (yeni)
DATE_RECORD = re.compile(r"^HFDTE(?:DATE:)?(\d{6})")
# HFPLTPILOT:Ad Soyad veya HFPLTPILOTINCHARGE:Ad Soyad
PILOT_RECORD = re.compile(r"^H[FOP]PLT[^:]*:(.*)$")

SECONDS_PER_DAY = 24 * 60 * 60


class IGCParseError(ValueError):
    """Kullanıcıya gösterilebilecek, dosya içeriğinden kaynaklanan hata."""


def parse_trackpoint(line):
    """Geçerli bir B satırını sözlüğe çevirir; geçersizse None döner."""
    match = B_RECORD.match(line)
    if not match:
        return None
    (hh, mm, ss, lat_deg, lat_min, lat_hem, lon_deg, lon_min, lon_hem, p_alt, g_alt) = (
        match.groups()
    )
    hours, minutes, seconds = int(hh), int(mm), int(ss)
    if hours > 23 or minutes > 59 or seconds > 59:
        return None

    latitude = int(lat_deg) + int(lat_min) / 1000 / 60
    if lat_hem == "S":
        latitude *= -1
    longitude = int(lon_deg) + int(lon_min) / 1000 / 60
    if lon_hem == "W":
        longitude *= -1

    return {
        "seconds": hours * 3600 + minutes * 60 + seconds,
        "latitude": latitude,
        "longitude": longitude,
        "pressure_altitude_m": int(p_alt),
        "gps_altitude_m": int(g_alt),
    }


def _find(pattern, lines):
    for line in lines:
        match = pattern.match(line)
        if match:
            return match.group(1).strip()
    return None


def getdata(file_data):
    """IGC metnini, anahtarları COLUMNS olan sözlüklerden oluşan listeye çevirir."""
    lines = [line.strip() for line in file_data.splitlines()]

    flight_date = _find(DATE_RECORD, lines)
    if not flight_date:
        raise IGCParseError("Dosyada uçuş tarihi (HFDTE satırı) bulunamadı.")
    try:
        start = datetime.strptime(flight_date, "%d%m%y")
    except ValueError as exc:
        raise IGCParseError("Dosyadaki uçuş tarihi geçersiz.") from exc

    pilot_name = _find(PILOT_RECORD, lines) or ""

    points = [p for p in (parse_trackpoint(line) for line in lines if line.startswith("B")) if p]
    if not points:
        raise IGCParseError("Dosyada geçerli konum kaydı (B satırı) bulunamadı.")

    # Gece yarısını (UTC) geçen uçuşlarda saat geriye döner; bir gün ekle.
    # Aynı zamana ait kayıtlardan yalnızca ilki alınır.
    rows = []
    seen = set()
    day_offset = 0
    previous = points[0]["seconds"]
    for point in points:
        if point["seconds"] < previous - SECONDS_PER_DAY // 2:
            day_offset += SECONDS_PER_DAY
        previous = point["seconds"]
        elapsed = point["seconds"] + day_offset
        if elapsed in seen:
            continue
        seen.add(elapsed)
        rows.append(
            {
                "pilot": pilot_name,
                "datetime": start + timedelta(seconds=elapsed),
                "latitude": point["latitude"],
                "longitude": point["longitude"],
                "gps_altitude_m": point["gps_altitude_m"],
                "pressure_altitude_m": point["pressure_altitude_m"],
            }
        )
    return rows


def convert_igc_to_excel(file_data):
    rows = getdata(file_data)
    return write_xlsx(COLUMNS, ([row[column] for column in COLUMNS] for row in rows))


def fligth_data_to_json(flight_data):
    # Cesium için [boylam, enlem, yükseklik]. Arazi modeliyle uyumlu olduğu ve basınç
    # sensörü olmayan cihazlarda da dolu geldiği için GPS irtifası kullanılır.
    points = [
        [round(row["longitude"], 10), round(row["latitude"], 10), row["gps_altitude_m"]]
        for row in getdata(flight_data)
    ]
    return json.dumps(points, separators=(",", ":"))


def sample_fligth_data():
    test_file_path = os.path.join(settings.BASE_DIR, "static", "sample_igc_file.igc")
    if os.path.exists(test_file_path):
        with open(test_file_path, "r", encoding="utf-8") as f:
            flight_data = f.read()
        return fligth_data_to_json(flight_data)
