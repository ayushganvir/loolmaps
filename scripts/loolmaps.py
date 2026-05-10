#!/usr/bin/env python3
"""LOL Maps: three-worker Google Maps lead collection wrapper.

This project wraps gosom/google-maps-scraper without Docker. It runs one CLI
scrape per city so each city can use its own geo coordinates.
"""

from __future__ import annotations

import argparse
import csv
import html
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
RAW_ROOT = ROOT / "data" / "raw"
CLEAN_ROOT = ROOT / "data" / "clean"
EXPORT_ROOT = ROOT / "exports"
LOG_ROOT = ROOT / "logs"
TMP_ROOT = ROOT / "tmp"

DEPTH = 10
RADIUS = 50000
ZOOM = 12
LANG = "en"
EXIT_ON_INACTIVITY = "10m"

CLEAN_FIELDS = [
    "state",
    "city",
    "search_keywords",
    "google_maps_url",
    "business_name",
    "category",
    "address",
    "website",
    "phone",
    "emails",
    "avg_review",
    "review_count",
    "latitude",
    "longitude",
    "place_id",
    "cid",
    "source_file",
]


@dataclass(frozen=True)
class City:
    state: str
    city: str
    lat: str
    lon: str

    @property
    def slug(self) -> str:
        text = f"{self.state}-{self.city}".lower().replace("/", "-").replace("&", "and")
        return re.sub(r"[^a-z0-9]+", "-", text).strip("-")

    @property
    def keywords(self) -> list[str]:
        return [
            f"hospitals in {self.city}, {self.state}",
            f"clinics in {self.city}, {self.state}",
        ]

    @property
    def raw_path(self) -> Path:
        return RAW_ROOT / self.state_slug / f"{self.slug}.csv"

    @property
    def clean_path(self) -> Path:
        return CLEAN_ROOT / self.state_slug / f"{self.slug}.csv"

    @property
    def state_slug(self) -> str:
        return self.state.lower().replace(" ", "_")


CITIES = [
    City("Maharashtra", "Mumbai", "19.0760", "72.8777"),
    City("Maharashtra", "Pune", "18.5204", "73.8567"),
    City("Maharashtra", "Nagpur", "21.1458", "79.0882"),
    City("Maharashtra", "Thane", "19.2183", "72.9781"),
    City("Maharashtra", "Nashik", "19.9975", "73.7898"),
    City("Maharashtra", "Chhatrapati Sambhajinagar/Aurangabad", "19.8762", "75.3433"),
    City("Maharashtra", "Solapur", "17.6599", "75.9064"),
    City("Maharashtra", "Kolhapur", "16.7050", "74.2433"),
    City("Maharashtra", "Amravati", "20.9374", "77.7796"),
    City("Maharashtra", "Nanded", "19.1383", "77.3210"),
    City("Chhattisgarh", "Raipur", "21.2514", "81.6296"),
    City("Chhattisgarh", "Bhilai", "21.1938", "81.3509"),
    City("Chhattisgarh", "Bilaspur", "22.0797", "82.1409"),
    City("Chhattisgarh", "Korba", "22.3595", "82.7501"),
    City("Chhattisgarh", "Durg", "21.1904", "81.2849"),
    City("Chhattisgarh", "Rajnandgaon", "21.0971", "81.0302"),
    City("Chhattisgarh", "Raigarh", "21.8974", "83.3950"),
    City("Chhattisgarh", "Jagdalpur", "19.0748", "82.0080"),
    City("Chhattisgarh", "Ambikapur", "23.1355", "83.1818"),
    City("Chhattisgarh", "Dhamtari", "20.7072", "81.5486"),
    City("Madhya Pradesh", "Indore", "22.7196", "75.8577"),
    City("Madhya Pradesh", "Bhopal", "23.2599", "77.4126"),
    City("Madhya Pradesh", "Jabalpur", "23.1815", "79.9864"),
    City("Madhya Pradesh", "Gwalior", "26.2183", "78.1828"),
    City("Madhya Pradesh", "Ujjain", "23.1765", "75.7885"),
    City("Madhya Pradesh", "Sagar", "23.8388", "78.7378"),
    City("Madhya Pradesh", "Dewas", "22.9676", "76.0534"),
    City("Madhya Pradesh", "Satna", "24.6005", "80.8322"),
    City("Madhya Pradesh", "Ratlam", "23.3315", "75.0367"),
    City("Madhya Pradesh", "Rewa", "24.5362", "81.3037"),
    City("Karnataka", "Bengaluru", "12.9716", "77.5946"),
    City("Karnataka", "Hubballi-Dharwad", "15.3647", "75.1240"),
    City("Karnataka", "Mysuru", "12.2958", "76.6394"),
    City("Karnataka", "Kalaburagi", "17.3297", "76.8343"),
    City("Karnataka", "Mangaluru", "12.9141", "74.8560"),
    City("Karnataka", "Belagavi", "15.8497", "74.4977"),
    City("Karnataka", "Davanagere", "14.4644", "75.9218"),
    City("Karnataka", "Ballari", "15.1394", "76.9214"),
    City("Karnataka", "Vijayapura", "16.8302", "75.7100"),
    City("Karnataka", "Shivamogga", "13.9299", "75.5681"),
    City("Haryana", "Faridabad", "28.4089", "77.3178"),
    City("Haryana", "Gurugram", "28.4595", "77.0266"),
    City("Haryana", "Panipat", "29.3909", "76.9635"),
    City("Haryana", "Ambala", "30.3782", "76.7767"),
    City("Haryana", "Yamunanagar", "30.1290", "77.2674"),
    City("Haryana", "Rohtak", "28.8955", "76.6066"),
    City("Haryana", "Hisar", "29.1492", "75.7217"),
    City("Haryana", "Karnal", "29.6857", "76.9905"),
    City("Haryana", "Sonipat", "28.9931", "77.0151"),
    City("Haryana", "Panchkula", "30.6942", "76.8606"),
    City("Punjab", "Ludhiana", "30.9010", "75.8573"),
    City("Punjab", "Amritsar", "31.6340", "74.8723"),
    City("Punjab", "Jalandhar", "31.3260", "75.5762"),
    City("Punjab", "Patiala", "30.3398", "76.3869"),
    City("Punjab", "Bathinda", "30.2110", "74.9455"),
    City("Punjab", "Mohali/SAS Nagar", "30.7046", "76.7179"),
    City("Punjab", "Hoshiarpur", "31.5143", "75.9115"),
    City("Punjab", "Pathankot", "32.2643", "75.6421"),
    City("Punjab", "Moga", "30.8165", "75.1717"),
    City("Punjab", "Batala", "31.8183", "75.2025"),
]


def ensure_dirs() -> None:
    for path in (RAW_ROOT, CLEAN_ROOT, EXPORT_ROOT, LOG_ROOT, TMP_ROOT):
        path.mkdir(parents=True, exist_ok=True)


def numeric(row: dict[str, str], field: str) -> float:
    try:
        return float(row.get(field) or 0)
    except ValueError:
        return 0


def dedupe_key(row: dict[str, str]) -> str:
    for field in ("place_id", "cid", "google_maps_url"):
        value = (row.get(field) or "").strip()
        if value:
            return f"{field}:{value}"
    return ""


def sort_key(row: dict[str, str]) -> tuple[float, float, str]:
    return (-numeric(row, "review_count"), -numeric(row, "avg_review"), row.get("business_name", "").lower())


def clean_city(city: City) -> tuple[int, int]:
    if not city.raw_path.exists() or city.raw_path.stat().st_size == 0:
        return 0, 0
    city.clean_path.parent.mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()
    rows: list[dict[str, str]] = []
    raw_rows = 0
    with city.raw_path.open(newline="", encoding="utf-8") as src:
        for source in csv.DictReader(src):
            raw_rows += 1
            row = {
                "state": city.state,
                "city": city.city,
                "search_keywords": " | ".join(city.keywords),
                "google_maps_url": source.get("link", ""),
                "business_name": source.get("title", ""),
                "category": source.get("category", ""),
                "address": source.get("address", ""),
                "website": source.get("website", ""),
                "phone": source.get("phone", ""),
                "emails": source.get("emails", ""),
                "avg_review": source.get("review_rating", ""),
                "review_count": source.get("review_count", ""),
                "latitude": source.get("latitude", ""),
                "longitude": source.get("longitude", ""),
                "place_id": source.get("place_id", ""),
                "cid": source.get("cid", ""),
                "source_file": str(city.raw_path),
            }
            key = dedupe_key(row)
            if key and key in seen:
                continue
            if key:
                seen.add(key)
            rows.append(row)
    rows.sort(key=sort_key)
    with city.clean_path.open("w", newline="", encoding="utf-8") as dst:
        writer = csv.DictWriter(dst, fieldnames=CLEAN_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return raw_rows, len(rows)


def run_city(city: City, scraper_bin: Path, force: bool = False) -> None:
    if city.clean_path.exists() and not force:
        print(f"skip clean exists: {city.state} / {city.city}", flush=True)
        return
    city.raw_path.parent.mkdir(parents=True, exist_ok=True)
    query_file = TMP_ROOT / f"{city.slug}.txt"
    query_file.write_text("\n".join(city.keywords) + "\n", encoding="utf-8")
    cmd = [
        str(scraper_bin),
        "-input", str(query_file),
        "-results", str(city.raw_path),
        "-email",
        "-lang", LANG,
        "-geo", f"{city.lat},{city.lon}",
        "-zoom", str(ZOOM),
        "-radius", str(RADIUS),
        "-depth", str(DEPTH),
        "-exit-on-inactivity", EXIT_ON_INACTIVITY,
        "-c", "1",
    ]
    print(f"start: {city.state} / {city.city}", flush=True)
    started = time.time()
    result = subprocess.run(cmd, cwd=ROOT)
    raw_rows, clean_rows = clean_city(city)
    elapsed = int(time.time() - started)
    print(f"done: {city.state} / {city.city} exit={result.returncode} raw_rows={raw_rows} clean_rows={clean_rows} seconds={elapsed}", flush=True)


def run_worker(index: int, count: int, scraper_bin: Path, force: bool = False) -> None:
    if index < 0 or index >= count:
        raise SystemExit("--index must be between 0 and --count - 1")
    for city in CITIES[index::count]:
        run_city(city, scraper_bin, force=force)


def copy_seed_from_web(web_data: Path) -> None:
    """Copy completed Web UI CSVs into LOL Maps raw paths when filenames are known."""
    mapping = {
        "4a41c239-df8e-4bd5-af83-c1663e971a5b": "maharashtra-mumbai",
        "d86b88a7-9ce9-41ea-a430-b4122b95bab3": "maharashtra-pune",
        "a878e587-870f-4c59-9cd0-c668b359bda7": "maharashtra-nagpur",
        "aec8aaef-4f56-449e-825c-dedd292680cb": "maharashtra-thane",
        "fee9b457-ad2f-4598-ab15-1d5df77edf9c": "maharashtra-nashik",
        "761e25a8-a7c3-44a2-9750-6bb5a6e7a8c4": "maharashtra-chhatrapati-sambhajinagar-aurangabad",
        "1213064a-4881-404a-8f20-e54db0eb5911": "maharashtra-solapur",
        "e672d13e-cd05-458f-9298-29baf2d426f3": "maharashtra-kolhapur",
        "9feaa2b4-fef3-4493-b965-e66d9845dbd0": "maharashtra-amravati",
        "91192363-54af-49b1-9220-86d29972a8ba": "maharashtra-nanded",
        "78e6efc4-6d7f-40a0-ae5a-228c2d5786a3": "chhattisgarh-raipur",
        "ae9d816d-6116-4171-b53d-73c834bc467e": "chhattisgarh-bhilai",
        "ae4f8224-cc57-4000-8afd-a06589ba75fc": "chhattisgarh-bilaspur",
        "bb2196a6-32d4-40e0-b244-ec67e00dab0b": "chhattisgarh-korba",
        "4da99725-c21d-4937-af1e-ec601d184171": "chhattisgarh-durg",
        "430549c5-8ff8-4352-942e-06c9ba229afd": "chhattisgarh-rajnandgaon",
        "2fd149fd-0d12-4ee2-a6e4-5a02e3f875cd": "chhattisgarh-raigarh",
        "ae1c455b-ebdf-4422-807c-5bed9e16b097": "chhattisgarh-jagdalpur",
        "2dfc459d-c129-45a7-b7f0-70fbe34f6b48": "chhattisgarh-ambikapur",
        "124f838a-947b-4ec0-98c8-c193251bd00a": "chhattisgarh-dhamtari",
        "a5acc932-1be2-4a16-bd07-4c969720c417": "madhya-pradesh-indore",
    }
    by_slug = {city.slug: city for city in CITIES}
    copied = 0
    for job_id, slug in mapping.items():
        city = by_slug.get(slug)
        source = web_data / f"{job_id}.csv"
        if city and source.exists() and source.stat().st_size > 0 and not city.raw_path.exists():
            city.raw_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, city.raw_path)
            clean_city(city)
            copied += 1
    print(f"seeded_from_web={copied}", flush=True)


def collect_clean_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    for city in CITIES:
        if city.raw_path.exists() and (not city.clean_path.exists() or city.clean_path.stat().st_mtime < city.raw_path.stat().st_mtime):
            clean_city(city)
        if not city.clean_path.exists():
            continue
        with city.clean_path.open(newline="", encoding="utf-8") as src:
            for row in csv.DictReader(src):
                key = dedupe_key(row)
                if key and key in seen:
                    continue
                if key:
                    seen.add(key)
                rows.append({field: row.get(field, "") for field in CLEAN_FIELDS})
    rows.sort(key=sort_key)
    return rows


def write_master_csv(rows: list[dict[str, str]]) -> Path:
    EXPORT_ROOT.mkdir(parents=True, exist_ok=True)
    path = EXPORT_ROOT / "hospital_clinic_leads_master.csv"
    with path.open("w", newline="", encoding="utf-8") as dst:
        writer = csv.DictWriter(dst, fieldnames=CLEAN_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def excel_col(index: int) -> str:
    result = ""
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        result = chr(65 + remainder) + result
    return result


def clean_xml_text(value: str) -> str:
    return "".join(
        char
        for char in value
        if char in "\t\n\r" or ord(char) >= 0x20
    )


def xml_attr(value: str) -> str:
    return html.escape(clean_xml_text(value), quote=True)


def sheet_xml(rows: list[list[str]]) -> str:
    xml_rows = []
    for r_idx, row in enumerate(rows, start=1):
        cells = []
        for c_idx, value in enumerate(row, start=1):
            ref = f"{excel_col(c_idx - 1)}{r_idx}"
            value = clean_xml_text("" if value is None else str(value))
            cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{html.escape(value)}</t></is></c>')
        xml_rows.append(f'<row r="{r_idx}">{"".join(cells)}</row>')
    dimension = f"A1:{excel_col(len(CLEAN_FIELDS)-1)}{max(len(rows), 1)}"
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <dimension ref="{dimension}"/>
  <sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>
  <sheetData>{''.join(xml_rows)}</sheetData>
  <autoFilter ref="{dimension}"/>
</worksheet>'''


def sheet_name(value: str, used: set[str]) -> str:
    cleaned = re.sub(r"[\[\]:*?/\\]", "-", value).strip() or "Sheet"
    cleaned = re.sub(r"\s+", " ", cleaned)
    base = cleaned[:31]
    name = base
    suffix = 2
    while name in used:
        suffix_text = f" {suffix}"
        name = f"{base[:31-len(suffix_text)]}{suffix_text}"
        suffix += 1
    used.add(name)
    return name


def rows_for_city(rows: list[dict[str, str]], city: City) -> list[dict[str, str]]:
    city_rows = [
        row
        for row in rows
        if row.get("state") == city.state and row.get("city") == city.city
    ]
    city_rows.sort(key=sort_key)
    return city_rows


def matrix_for_rows(rows: list[dict[str, str]]) -> list[list[str]]:
    return [CLEAN_FIELDS] + [[row.get(field, "") for field in CLEAN_FIELDS] for row in rows]


def write_xlsx(rows: list[dict[str, str]]) -> Path:
    path = EXPORT_ROOT / "hospital_clinic_leads_master.xlsx"
    used_names: set[str] = set()
    sheets: list[tuple[str, list[list[str]]]] = [
        (sheet_name("Top Leads", used_names), matrix_for_rows(rows)),
    ]
    for city in CITIES:
        city_rows = rows_for_city(rows, city)
        if not city_rows:
            continue
        sheets.append((sheet_name(city.city, used_names), matrix_for_rows(city_rows)))

    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        worksheet_overrides = "\n".join(
            f'  <Override PartName="/xl/worksheets/sheet{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for idx in range(1, len(sheets) + 1)
        )
        zf.writestr("[Content_Types].xml", f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
{worksheet_overrides}
</Types>''')
        zf.writestr("_rels/.rels", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>''')
        workbook_sheets = "\n".join(
            f'    <sheet name="{xml_attr(name)}" sheetId="{idx}" r:id="rId{idx}"/>'
            for idx, (name, _) in enumerate(sheets, start=1)
        )
        zf.writestr("xl/workbook.xml", f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>
{workbook_sheets}
  </sheets>
</workbook>''')
        workbook_rels = "\n".join(
            f'  <Relationship Id="rId{idx}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{idx}.xml"/>'
            for idx in range(1, len(sheets) + 1)
        )
        zf.writestr("xl/_rels/workbook.xml.rels", f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
{workbook_rels}
</Relationships>''')
        for idx, (_, matrix) in enumerate(sheets, start=1):
            zf.writestr(f"xl/worksheets/sheet{idx}.xml", sheet_xml(matrix))
    return path


def export_all() -> None:
    rows = collect_clean_rows()
    csv_path = write_master_csv(rows)
    xlsx_path = write_xlsx(rows)
    print(f"master_rows={len(rows)}", flush=True)
    print(f"master_csv={csv_path}", flush=True)
    print(f"master_xlsx={xlsx_path}", flush=True)


def write_manifest() -> None:
    path = EXPORT_ROOT / "city_manifest.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as dst:
        writer = csv.DictWriter(dst, fieldnames=["state", "city", "latitude", "longitude", "status", "raw_csv", "clean_csv"])
        writer.writeheader()
        for city in CITIES:
            if city.clean_path.exists():
                status = "done"
            elif city.raw_path.exists() and city.raw_path.stat().st_size > 0:
                status = "raw_only"
            else:
                status = "pending"
            writer.writerow({
                "state": city.state,
                "city": city.city,
                "latitude": city.lat,
                "longitude": city.lon,
                "status": status,
                "raw_csv": str(city.raw_path) if city.raw_path.exists() else "",
                "clean_csv": str(city.clean_path) if city.clean_path.exists() else "",
            })
    counts: dict[str, int] = {}
    with path.open(newline="", encoding="utf-8") as src:
        for row in csv.DictReader(src):
            counts[row["status"]] = counts.get(row["status"], 0) + 1
    print(f"manifest={path}", flush=True)
    print(f"status_counts={counts}", flush=True)


def main(argv: Iterable[str] | None = None) -> int:
    ensure_dirs()
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)

    seed = sub.add_parser("seed-from-web")
    seed.add_argument("--web-data", default="../google-maps-scraper/gmapsdata")

    worker = sub.add_parser("run-worker")
    worker.add_argument("--index", type=int, required=True)
    worker.add_argument("--count", type=int, default=3)
    worker.add_argument("--scraper-bin", default="../google-maps-scraper/google-maps-scraper")
    worker.add_argument("--force", action="store_true")

    sub.add_parser("export")
    sub.add_parser("status")

    args = parser.parse_args(argv)
    if args.cmd == "seed-from-web":
        copy_seed_from_web((ROOT / args.web_data).resolve())
        write_manifest()
    elif args.cmd == "run-worker":
        run_worker(args.index, args.count, (ROOT / args.scraper_bin).resolve(), force=args.force)
        write_manifest()
        export_all()
    elif args.cmd == "export":
        write_manifest()
        export_all()
    elif args.cmd == "status":
        write_manifest()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
