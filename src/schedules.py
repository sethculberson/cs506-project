"""Home game schedules for any calendar year (same sources as scraping-boston-sports.ipynb).

Red Sox: MLB Stats API. Celtics and Bruins: ESPN schedule API.
Each function returns one row per home game: date, team, opponent, venue, is_home, game_type, start_time
(start_time in Boston local time, 'YYYY-MM-DD HH:MM').
"""
import pandas as pd
import requests

MLB_URL = 'https://statsapi.mlb.com/api/v1/schedule?sportId=1&teamId=111&season={year}'
ESPN_URL = 'https://site.api.espn.com/apis/site/v2/sports/{sport}/teams/bos/schedule?season={season}&seasontype={season_type}'
ESPN_TEAMS = {'Celtics': ('basketball/nba', 'Boston Celtics'), 'Bruins': ('hockey/nhl', 'Boston Bruins')}
ESPN_SEASON_TYPES = {1: 'Preseason', 2: 'Regular Season', 3: 'Postseason', 4: 'Play-In'}
MLB_GAME_TYPES = {'S': 'Preseason', 'E': 'Exhibition', 'R': 'Regular Season', 'F': 'Postseason',
                  'D': 'Postseason', 'L': 'Postseason', 'W': 'Postseason'}


def local_time(utc_string):
    return pd.to_datetime(utc_string).tz_convert('America/New_York')


def parse_mlb(payload):
    """Red Sox home games at Fenway Park from an MLB Stats API schedule response."""
    rows = []
    for day in payload.get('dates', []):
        for game in day.get('games', []):
            if game.get('status', {}).get('detailedState') in ('Postponed', 'Cancelled'):
                continue
            home = game['teams']['home']['team']['name']
            if home != 'Boston Red Sox' or game.get('venue', {}).get('name') != 'Fenway Park':
                continue
            start = local_time(game['gameDate'])
            rows.append({'date': day['date'], 'team': 'Red Sox', 'opponent': game['teams']['away']['team']['name'],
                         'venue': 'Fenway Park', 'is_home': True,
                         'game_type': MLB_GAME_TYPES.get(game.get('gameType', 'R'), 'Regular Season'),
                         'start_time': start.strftime('%Y-%m-%d %H:%M')})
    return pd.DataFrame(rows)


def parse_espn(payload, team_name, team, season_type_name):
    """Home games at TD Garden from an ESPN team schedule response."""
    rows = []
    for event in payload.get('events', []):
        start = local_time(event['date'])
        competitors = event['competitions'][0]['competitors']
        home = next(c for c in competitors if c['homeAway'] == 'home')
        away = next(c for c in competitors if c['homeAway'] == 'away')
        if home['team']['displayName'] != team_name:
            continue
        rows.append({'date': start.strftime('%Y-%m-%d'), 'team': team, 'opponent': away['team']['displayName'],
                     'venue': 'TD Garden', 'is_home': True, 'game_type': season_type_name,
                     'start_time': start.strftime('%Y-%m-%d %H:%M')})
    return pd.DataFrame(rows)


def redsox_home_games(year):
    response = requests.get(MLB_URL.format(year=year), timeout=60)
    response.raise_for_status()
    return parse_mlb(response.json())


def espn_home_games(team, year):
    """Celtics or Bruins home games in calendar year `year` (two ESPN seasons overlap each calendar year)."""
    sport, team_name = ESPN_TEAMS[team]
    frames = []
    for season in (year, year + 1):            # ESPN season 2025 = 2024-25, season 2026 = 2025-26
        for season_type, type_name in ESPN_SEASON_TYPES.items():
            response = requests.get(ESPN_URL.format(sport=sport, season=season, season_type=season_type), timeout=60)
            if response.status_code != 200:
                continue
            frames.append(parse_espn(response.json(), team_name, team, type_name))
    games = pd.concat([f for f in frames if len(f)], ignore_index=True)
    games = games[games['date'].str.startswith(str(year))]
    return games.drop_duplicates(subset=['date']).sort_values('date').reset_index(drop=True)
