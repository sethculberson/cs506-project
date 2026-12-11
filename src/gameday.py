"""Core logic for the Boston game-day Green Line analysis.

These functions are used by final-analysis/final_analysis.ipynb and are
covered by the tests in tests/test_gameday.py.
"""
import numpy as np
import pandas as pd

# Hours relative to the game's start hour -> game window.
# For a 7pm game: 5-6pm pre, 7-8pm during, 9-10pm post.
WINDOW_BY_HOUR = {-2: 'pre', -1: 'pre', 0: 'during', 1: 'during', 2: 'post', 3: 'post'}
NIGHT_START_HOUR = 17          # games starting at 5pm or later are night games
SERVICE_DAY_CUTOFF_HOUR = 3    # MBTA service day runs 3am to 3am
BRANCH_SHARE_THRESHOLD = 0.8   # share of trains needed to label a station with one branch


def expected_wait(headways):
    """Expected wait (min) for a rider arriving at a random time.

    E[W] = sum(h^2) / (2 * sum(h)) = mean(h) / 2 * (1 + CV^2)
    (Osuna & Newell, 1972; Larson & Odoni, 1981).
    """
    h = np.asarray(headways, dtype=float)
    if h.size == 0 or h.sum() <= 0:
        return np.nan
    return float((h ** 2).sum() / (2 * h.sum()))


def wait_from_sums(sum_h, sum_h2):
    """Expected wait from pre-aggregated sums of headways and squared headways."""
    sum_h = np.asarray(sum_h, dtype=float)
    sum_h2 = np.asarray(sum_h2, dtype=float)
    with np.errstate(divide='ignore', invalid='ignore'):
        return np.where(sum_h > 0, sum_h2 / (2 * sum_h), np.nan)


def window_label(hours_from_start):
    """Map hours after the game start to 'pre' / 'during' / 'post' / 'none'.

    Works on a number or a pandas Series; missing values (no game that day) give 'none'.
    """
    s = pd.Series(hours_from_start)
    labels = s.map(WINDOW_BY_HOUR).fillna('none')
    return labels.iloc[0] if np.isscalar(hours_from_start) else labels.to_numpy()


def game_term(window, start_hour):
    """Combine a window with night/day, e.g. ('post', 19) -> 'post_night'. 'none' stays 'none'."""
    window = np.asarray(window, dtype=object)
    start_hour = np.asarray(start_hour, dtype=float)
    kind = np.where(start_hour >= NIGHT_START_HOUR, 'night', 'day')
    out = np.where(window == 'none', 'none', np.char.add(np.char.add(window.astype(str), '_'), kind))
    return out.item() if out.ndim == 0 else out


def to_service_day(timestamps):
    """Convert clock timestamps to (service_date, hour) like the MBTA data.

    Times between midnight and 3am belong to the previous service day, as hours 24, 25, 26.
    """
    t = pd.to_datetime(pd.Series(timestamps))
    hour = t.dt.hour.to_numpy().copy()
    date = t.dt.normalize()
    late = hour < SERVICE_DAY_CUTOFF_HOUR
    date = date - pd.to_timedelta(late.astype(int), unit='D')
    hour[late] += 24
    return date.to_numpy(), hour


def branch_from_shares(route_counts):
    """Label each station with its branch, or 'Trunk' if no branch runs >= 80% of its trains.

    route_counts: Series indexed by (parent_station, route_id) with train counts.
    """
    share = route_counts / route_counts.groupby(level=0).transform('sum')
    top = share.groupby(level=0).idxmax().str[1]
    return top.where(share.groupby(level=0).max() >= BRANCH_SHARE_THRESHOLD, 'Trunk')


# ---------- cleaning rules (same as cleaning-mbta-data.ipynb) ----------
MIN_HEADWAY_SEC, MAX_HEADWAY_SEC = 30, 3600      # under 30 s = same train twice; over 1 hour = data gap
SHUTDOWN_SHARE = 0.7                            # under 70% of a station's usual service that weekday = shutdown


def clean_headways(df):
    """Green Line revenue trips with a usable headway, plus 'hour' and 'headway_min' columns."""
    df = df[df['route_id'].str.startswith('Green')]
    df = df[~df['trip_id'].astype(str).str.startswith('NONREV')]
    df = df.dropna(subset=['headway_trunk_seconds', 'stop_departure_sec'])
    df = df[(df['headway_trunk_seconds'] >= MIN_HEADWAY_SEC) & (df['headway_trunk_seconds'] <= MAX_HEADWAY_SEC)].copy()
    df['service_date'] = pd.to_datetime(df['service_date'])
    df['hour'] = (df['stop_departure_sec'] // 3600).astype(int)      # 24 and 25 = 12am and 1am
    df['headway_min'] = df['headway_trunk_seconds'] / 60
    return df


def shutdown_days(station_day):
    """Station-days with no trains, or under 70% of that station's median for the same weekday.

    station_day: DataFrame with parent_station, service_date, n_departures (all directions and hours).
    Returns parent_station, service_date, bad=True for each shutdown station-day.
    """
    sd = station_day.copy()
    sd['service_date'] = pd.to_datetime(sd['service_date'])
    sd['weekday'] = sd['service_date'].dt.day_of_week
    sd['typical'] = sd.groupby(['parent_station', 'weekday'])['n_departures'].transform('median')
    sd['low_service'] = sd['n_departures'] < SHUTDOWN_SHARE * sd['typical']
    # every station paired with every date; a station with no trains that day doesn't appear, so fill in 0
    full = pd.MultiIndex.from_product([sd['parent_station'].unique(), sd['service_date'].unique()],
                                      names=['parent_station', 'service_date']).to_frame(index=False)
    sd = full.merge(sd, on=['parent_station', 'service_date'], how='left')
    sd['n_departures'] = sd['n_departures'].fillna(0)
    sd['low_service'] = (sd['low_service'] == True) | (sd['n_departures'] == 0)   # missing = no trains
    bad = sd.loc[sd['low_service'], ['parent_station', 'service_date']].copy()
    bad['bad'] = True
    return bad.reset_index(drop=True)
