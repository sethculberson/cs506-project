"""Download the raw data into data/.

    python scripts/download_data.py                       # 2024: headways, gated entries, weather
    python scripts/download_data.py --year 2025           # 2025: headways and weather (for the out-of-year test)
    python scripts/download_data.py --only weather        # one dataset only

Creates:
    data/Headways_<year>/<year>-MM_Headway.csv   MBTA headways, one file per month
    data/GSE_2024.csv                            MBTA gated station entries, 2024
    data/boston_weather_<year>_hourly.csv        hourly weather for Boston

The 2024 game schedules come from scraping-boston-sports.ipynb (run by `make data`);
the 2025 schedules are downloaded by final-analysis/test_2025.ipynb.
Files that already exist are skipped.
"""
import argparse
import io
import os
import sys
import zipfile

import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from src.data_sources import (MBTA_GATED_ENTRIES, MBTA_HEADWAYS, item_url,   # noqa: E402
                              weather_json_to_frame, weather_url)

DATA = os.path.join(os.path.dirname(__file__), '..', 'data')


def fetch(url):
    print(f'  downloading {url}')
    response = requests.get(url, timeout=900)
    response.raise_for_status()
    return response.content


def headways(year):
    target = os.path.join(DATA, f'Headways_{year}')
    if os.path.isdir(target) and len(os.listdir(target)) >= 12:
        print(f'headways {year}: already downloaded'); return
    print(f'headways {year}: MBTA Rapid Transit Headways {year} (about 200 MB)')
    with zipfile.ZipFile(io.BytesIO(fetch(item_url(MBTA_HEADWAYS[year])))) as z:
        z.extractall(DATA)          # creates data/Headways_<year>/<year>-MM_Headway.csv
    print(f'  saved {len(os.listdir(target))} files to {target}')


def gated_entries(year):
    target = os.path.join(DATA, f'GSE_{year}.csv')
    if os.path.exists(target):
        print(f'gated entries {year}: already downloaded'); return
    print(f'gated entries: MBTA Gated Station Entries, all years (about 76 MB); keeping {year}')
    with zipfile.ZipFile(io.BytesIO(fetch(item_url(MBTA_GATED_ENTRIES)))) as z:
        with z.open(f'GSE_by_year/GSE_{year}.csv') as src, open(target, 'wb') as dst:
            dst.write(src.read())
    print(f'  saved {target}')


def weather(year):
    target = os.path.join(DATA, f'boston_weather_{year}_hourly.csv')
    if os.path.exists(target):
        print(f'weather {year}: already downloaded'); return
    print(f'weather {year}: Open-Meteo historical archive, hourly')
    response = requests.get(weather_url(year), timeout=120)
    response.raise_for_status()
    weather_json_to_frame(response.json()).to_csv(target, index=False)
    print(f'  saved {target}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--year', type=int, default=2024, choices=sorted(MBTA_HEADWAYS))
    parser.add_argument('--only', choices=['headways', 'gse', 'weather'], help='download one dataset only')
    args = parser.parse_args()
    os.makedirs(DATA, exist_ok=True)
    steps = {'headways': headways, 'weather': weather}
    if args.year == 2024:
        steps['gse'] = gated_entries         # ridership is only used for 2024
    for name, step in steps.items():
        if args.only in (None, name):
            step(args.year)
