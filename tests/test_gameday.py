import numpy as np
import pandas as pd
import pytest

from src.data_sources import item_url, weather_json_to_frame, weather_url
from src.gameday import (branch_from_shares, expected_wait, game_term, to_service_day,
                         wait_from_sums, window_label)


# ---------- expected wait ----------
def test_regular_trains_wait_half_the_headway():
    assert expected_wait([6, 6, 6, 6]) == pytest.approx(3.0)


def test_bunched_trains_wait_longer():
    # same 6-minute average gap, but alternating 2 and 10 minutes
    assert expected_wait([2, 10, 2, 10]) == pytest.approx(52 / 12)
    assert expected_wait([2, 10, 2, 10]) > expected_wait([6, 6, 6, 6])


def test_cv_form_matches_sum_form():
    h = np.array([3.0, 7.0, 4.5, 9.0, 1.5])
    cv = h.std() / h.mean()               # population std, as in mean(h^2)
    assert expected_wait(h) == pytest.approx(h.mean() / 2 * (1 + cv ** 2))


def test_wait_from_sums_matches_expected_wait():
    h = np.array([2.0, 10.0, 4.0])
    assert wait_from_sums(h.sum(), (h ** 2).sum()) == pytest.approx(expected_wait(h))


def test_empty_headways_give_nan():
    assert np.isnan(expected_wait([]))
    assert np.isnan(wait_from_sums(0.0, 0.0))


# ---------- game windows ----------
def test_window_labels_for_a_7pm_game():
    hours = pd.Series([16, 17, 18, 19, 20, 21, 22, 23])
    labels = window_label(hours - 19)
    assert list(labels) == ['none', 'pre', 'pre', 'during', 'during', 'post', 'post', 'none']


def test_no_game_is_none():
    assert window_label(np.nan) == 'none'
    assert list(window_label(pd.Series([np.nan, 2.0]))) == ['none', 'post']


def test_game_term_night_and_day():
    assert game_term('post', 19) == 'post_night'
    assert game_term('post', 13) == 'post_day'
    assert game_term('pre', 17) == 'pre_night'          # 5pm counts as night
    assert game_term('none', 19) == 'none'
    assert list(game_term(np.array(['post', 'none']), np.array([19, 19]))) == ['post_night', 'none']


# ---------- service day ----------
def test_after_midnight_belongs_to_previous_service_day():
    dates, hours = to_service_day(['2024-06-14 22:00', '2024-06-15 00:30', '2024-06-15 01:00', '2024-06-15 03:00'])
    assert list(hours) == [22, 24, 25, 3]
    assert [str(pd.Timestamp(d).date()) for d in dates] == ['2024-06-14', '2024-06-14', '2024-06-14', '2024-06-15']


# ---------- branch labels ----------
def test_branch_labels():
    counts = pd.Series({('place-fenwy', 'Green-D'): 95, ('place-fenwy', 'Green-C'): 5,
                        ('place-kencl', 'Green-B'): 40, ('place-kencl', 'Green-C'): 30, ('place-kencl', 'Green-D'): 30})
    counts.index.names = ['parent_station', 'route_id']
    labels = branch_from_shares(counts)
    assert labels['place-fenwy'] == 'Green-D'      # 95% D, a few diverted C trains
    assert labels['place-kencl'] == 'Trunk'        # shared by several branches


# ---------- data sources ----------
def test_weather_json_to_frame():
    payload = {'hourly': {'time': ['2024-01-01T00:00', '2024-01-01T01:00'], 'temperature_2m': [27.2, 27.0],
                          'precipitation': [0.0, 0.02], 'snowfall': [0.0, 0.0]}}
    df = weather_json_to_frame(payload)
    assert list(df.columns) == ['time', 'temperature_f', 'precipitation_in', 'snowfall_in']
    assert df['precipitation_in'].tolist() == [0.0, 0.02]


def test_urls():
    assert item_url('abc').endswith('/items/abc/data')
    assert 'start_date=2024-01-01' in weather_url(2024) and 'end_date=2024-12-31' in weather_url(2024)


# ---------- cleaning rules ----------
def test_clean_headways_rules():
    from src.gameday import clean_headways
    raw = pd.DataFrame({
        'service_date': ['2025-06-01'] * 6,
        'route_id': ['Green-B', 'Green-C', 'Red', 'Green-D', 'Green-E', 'Green-B'],
        'trip_id': ['1', 'NONREV-9', '2', '3', '4', 'ADDED-5'],
        'stop_departure_sec': [79200, 79200, 79200, 90000, 79200, 79200],
        'headway_trunk_seconds': [300, 300, 300, 20, np.nan, 3600],
    })
    clean = clean_headways(raw)
    assert clean['trip_id'].tolist() == ['1', 'ADDED-5']     # drops NONREV, other lines, < 30 s, missing
    assert clean['hour'].tolist() == [22, 22]
    assert clean['headway_min'].tolist() == [5.0, 60.0]


def test_shutdown_days():
    from src.gameday import shutdown_days
    dates = pd.date_range('2025-06-02', periods=4, freq='7D')     # four Mondays
    sd = pd.DataFrame({'parent_station': ['A'] * 4 + ['B'] * 3,
                       'service_date': list(dates) + list(dates[:3]),
                       'n_departures': [100, 100, 50, 100, 80, 80, 80]})
    bad = shutdown_days(sd)
    pairs = set(zip(bad['parent_station'], bad['service_date'].dt.strftime('%Y-%m-%d')))
    assert pairs == {('A', '2025-06-16'), ('B', '2025-06-23')}   # 50 < 0.7 x 100; B has no trains on the 4th Monday


# ---------- schedules ----------
def test_parse_mlb_keeps_fenway_home_games():
    from src.schedules import parse_mlb
    game = lambda home, venue, state='Final', date='2025-06-14T23:10:00Z': {
        'teams': {'home': {'team': {'name': home}}, 'away': {'team': {'name': 'New York Yankees'}}},
        'venue': {'name': venue}, 'status': {'detailedState': state}, 'gameType': 'R', 'gameDate': date}
    payload = {'dates': [{'date': '2025-06-14', 'games': [game('Boston Red Sox', 'Fenway Park'),
                                                          game('New York Yankees', 'Yankee Stadium'),
                                                          game('Boston Red Sox', 'Fenway Park', state='Postponed')]}]}
    df = parse_mlb(payload)
    assert len(df) == 1
    assert df.loc[0, 'start_time'] == '2025-06-14 19:10'          # 23:10 UTC = 7:10pm in Boston


def test_parse_espn_keeps_home_games():
    from src.schedules import parse_espn
    ev = lambda home, away, date: {'date': date, 'competitions': [{'competitors': [
        {'homeAway': 'home', 'team': {'displayName': home}}, {'homeAway': 'away', 'team': {'displayName': away}}]}]}
    payload = {'events': [ev('Boston Celtics', 'New York Knicks', '2025-03-01T00:30Z'),
                          ev('Miami Heat', 'Boston Celtics', '2025-03-03T00:30Z')]}
    df = parse_espn(payload, 'Boston Celtics', 'Celtics', 'Regular Season')
    assert len(df) == 1 and df.loc[0, 'date'] == '2025-02-28'     # 7:30pm Boston time on Feb 28


def test_clean_headways_hour_is_integer_even_with_blank_times():
    # a blank departure time makes pandas read the column as floats; hours must still be 6, not 6.0
    from src.gameday import clean_headways
    raw = pd.DataFrame({'service_date': ['2025-06-01'] * 2, 'route_id': ['Green-B'] * 2, 'trip_id': ['1', '2'],
                        'stop_departure_sec': [21600.0, np.nan], 'headway_trunk_seconds': [300, 300]})
    clean = clean_headways(raw)
    assert clean['hour'].tolist() == [6] and clean['hour'].dtype.kind == 'i'
