"""Where each dataset comes from, and small helpers to turn raw downloads into our CSVs."""
import pandas as pd

ARCGIS_ITEM = 'https://www.arcgis.com/sharing/rest/content/items/{item_id}/data'

# MBTA Open Data Portal items (https://mbta-massdot.opendata.arcgis.com)
MBTA_HEADWAYS = {
    2024: 'ccb2941254944803bbd4e2df58e09906',                # "MBTA Rapid Transit Headways 2024", Headways_2024.zip
    2025: '84c9d171d32945f594fbb4d889153c44',                # "MBTA Rapid Transit Headways 2025", Headways_2025.zip
}
MBTA_HEADWAYS_2024 = MBTA_HEADWAYS[2024]
MBTA_GATED_ENTRIES = '7859894afb5641ce91a2bb03599fdf5b'      # "MBTA Gated Station Entries - Historical", GSE_by_year.zip

# Open-Meteo historical weather archive, hourly, for central Boston
WEATHER_URL = ('https://archive-api.open-meteo.com/v1/archive?latitude=42.35&longitude=-71.07'
               '&start_date={start}&end_date={end}&hourly=temperature_2m,precipitation,snowfall'
               '&temperature_unit=fahrenheit&precipitation_unit=inch&timezone=America%2FNew_York')


def item_url(item_id):
    return ARCGIS_ITEM.format(item_id=item_id)


def weather_url(year=2024):
    return WEATHER_URL.format(start=f'{year}-01-01', end=f'{year}-12-31')


def weather_json_to_frame(payload):
    """Turn an Open-Meteo archive response into our weather table.

    Columns: time, temperature_f, precipitation_in, snowfall_in (one row per hour).
    """
    hourly = payload['hourly']
    return pd.DataFrame({
        'time': hourly['time'],
        'temperature_f': hourly['temperature_2m'],
        'precipitation_in': hourly['precipitation'],
        'snowfall_in': hourly['snowfall'],
    })
