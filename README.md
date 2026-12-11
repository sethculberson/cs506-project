# Game Days on the Green Line

**Do Red Sox, Celtics and Bruins home games slow down Boston's Green Line?**

Authors: Amanda Atlas, Owen Lennox, Seth Culberson · CS 506 Final Project

[![tests](https://github.com/sethculberson/cs506-project/actions/workflows/tests.yml/badge.svg)](https://github.com/sethculberson/cs506-project/actions/workflows/tests.yml)

We combined every Green Line train departure in 2024 with home game schedules, fare-gate entries and hourly weather. We then measured how games change crowding and waiting times at every station.

**What we found:** games bring **3-5× the usual riders** to Kenmore and North Station, but the MBTA barely adds trains, so trains get packed. After Red Sox night games in 2024, riders heading west on the B and C branches waited about **+0.6 min (+9%) longer**. That delay **did not repeat in 2025**, and Celtics/Bruins games had no effect on waits in either year. The clear effect of games is **crowding, not delays**.

---

## How to build and run

```bash
git clone https://github.com/sethculberson/cs506-project.git
cd cs506-project
make
```

`make` reproduces everything from scratch: it creates the environment, downloads all data, and runs every notebook in order. Rerunning it skips data that is already downloaded or cleaned.

| Step | Target | What it does |
|---|---|---|
| 1 | `make install` | Creates `.venv/` and installs `requirements.txt` |
| 2 | `make data` | Scrapes the 2024 home game schedules (`scraping-boston-sports.ipynb`). Runs `scripts/download_data.py` to download the MBTA headways (~180 MB zip), gated station entries (~75 MB zip) and hourly weather into `data/` |
| 3 | `make run` | Cleans the headways (`cleaning-mbta-data.ipynb`), then runs `game-day-analysis.ipynb` and the main analysis, `final-analysis/final_analysis.ipynb` |
| 4 | `make run-2025` | Downloads 2025 headways and weather and runs the out-of-year check, `final-analysis/test_2025.ipynb` |
| | `make test` | Runs the unit tests |
| | `make clean` | Removes `.venv/` and every file the Makefile downloaded or generated |

The notebooks run in place, so their outputs and the figures in `final-analysis/figures/` are regenerated.

**Requirements:** macOS or Linux (Windows via WSL), Python 3.11+, `make`, an internet connection and about 3 GB of free disk space. A different interpreter can be selected with `make PYTHON=python3.12`. Tested on macOS (Python 3.11) and Ubuntu (Python 3.12, in CI).

**Runtime:** depending on your machine, the full `make` takes about 20-60 minutes. Notebooks print nothing while they execute, so a quiet terminal is normal.

## Tests

```bash
make test
```

`tests/test_gameday.py` has 17 small, fast tests of the logic our results depend on (it lives in `src/` and the notebooks import it):

- **Expected-wait formula:** regular trains wait half the headway, bunched trains wait longer, and the two forms of the formula agree
- **Game windows:** the pre / during / post labels for a 7pm game, and night vs day games
- **Service days:** a 12:30am departure belongs to the previous day's service
- **Cleaning rules:** non-revenue trips and impossible headways are dropped, and shutdown station-days are detected
- **Data sources:** schedule parsers keep only home games at Fenway / TD Garden, and the weather and download URLs are built correctly

The tests use small hand-built tables, so they need no downloads. The GitHub workflow (`.github/workflows/tests.yml`) runs `make install` and `make test` on Ubuntu for every push to `main` and every pull request.

## Data

| Dataset | Source | Used for |
|---|---|---|
| Green Line headways, 2024 and 2025 (time between consecutive trains at each stop, every departure) | [MBTA Rapid Transit Headways 2024](https://mbta-massdot.opendata.arcgis.com/datasets/ccb2941254944803bbd4e2df58e09906/about) / 2025, MBTA Open Data Portal | Wait times |
| Gated station entries, 2024 (fare-gate taps per station every 30 min) | [MBTA Gated Station Entries – Historical](https://mbta-massdot.opendata.arcgis.com/datasets/7859894afb5641ce91a2bb03599fdf5b) | Crowding |
| Home game schedules with start times | MLB Stats API (Red Sox), ESPN API (Celtics, Bruins) | Game labels |
| Hourly Boston weather (temperature, precipitation, snow) | [Open-Meteo historical archive](https://open-meteo.com/en/docs/historical-weather-api) | Controls |

The exact download URLs are in `src/data_sources.py`.

## Data processing

1. **Cleaning** (`cleaning-mbta-data.ipynb`, rules in `src/gameday.py`). We keep Green Line revenue trips and drop headways under 30 seconds (the same train recorded twice) or over 1 hour (data gaps). Departures after midnight are assigned to the previous service day. We also drop **shutdown station-days**, where a station ran under 70% of its usual service for that weekday: planned diversions would otherwise look like huge delays.
2. **Expected wait.** For every station, direction, day and hour we compute the wait for a rider who arrives at a random time:

   $$E[W] = \frac{\sum h_i^2}{2\sum h_i}$$

   where $h_i$ are the headways. Unlike the average headway, this counts **bunching**: trains alternating 2 and 10 minutes apart average 6 minutes, but the expected wait is 4.3 minutes, not 3. Hours with fewer than 3 trains are dropped.
3. **Game windows.** Each hour is labelled relative to the game's start: *pre* (2 hours before), *during* (start hour and next), *post* (hours 2-3 after). Fenway (Red Sox) and TD Garden (Celtics, Bruins) are labelled separately, and night games (5pm or later) separately from day games. The post window matches the ridership data, where exits peak 9:30-10pm after a 7pm game.
4. **Controls.** Each hour gets rain, snow, temperature, federal holidays, month, and hour of day split into weekday and weekend.

## Modeling

- **Main model: linear regression at every station and direction (~130).**
  The model predicts each hour's wait from the controls above plus the game-window indicators. The coefficient on each game window is the **extra minutes of wait** compared with a normal hour of the same type, month and weather.
  - We fit every station rather than only the ones that looked affected, which avoids circular testing.
  - Standard errors are clustered by day, with a robustness check that clusters by week.
  - The Benjamini-Hochberg correction handles testing ~130 stations (significant means q < 0.05).
- **One model per area.** Stations on the same branch share trains, so we also fit one pooled regression per branch and direction, with a baseline for each station. This gives one estimate per area.
- **Model comparison.** On held-out days (5 folds split by day), we compared the regression against a historical average, a random forest, tuned gradient boosting and an ensemble. Gradient boosting was tuned on 20 held-aside stations.
- **Out-of-year check.** We applied the identical pipeline to 2025 data to see whether the 2024 effects repeat.

## Results

Our goal was to find the stations and areas most affected by home games, and to estimate the demand and delays games cause.

### 1. Games bring huge crowds, and trains get packed

![Gated entries on game nights vs normal nights](final-analysis/figures/ridership_game_nights.png)

After a 7pm game (9-11pm, 2024):

| Station | Entries per hour, normal night | Entries per hour, game night | Riders per train, normal → game |
|---|---|---|---|
| Kenmore (Red Sox) | 310 | 1,570 (5×) | 10 → 49 |
| North Station (Celtics/Bruins) | 150 | 490 (3×) | 6 → 21 |

Trains per hour barely change, so the extra demand goes onto trains that are already running.

### 2. The most affected areas: westbound B and C branches after Red Sox games (2024)

![Extra wait after night games, by branch and direction](final-analysis/figures/area_effects.png)

| Area (after Red Sox night games, 2024) | Extra wait (95% CI) | % of normal wait |
|---|---|---|
| B branch outbound | **+0.64 min** (0.33 to 0.95) | +9.4% |
| C branch outbound | **+0.58 min** (0.30 to 0.86) | +9.2% |
| Trunk outbound | **+0.20 min** (0.08 to 0.31) | +7.2% |

- All three stay significant with week-clustered errors.
- Near Fenway, the MBTA adds about one inbound D branch train per hour, and waits at Longwood, Brookline Village, Brookline Hills and Beaconsfield get **0.3-0.45 min shorter**.
- **Celtics/Bruins games:** no area or station is significant. At North Station the model rules out any delay bigger than about 8 seconds, since it already runs about 25 trains an hour.
- A simple game-night vs normal-night comparison with no model agrees: westbound waits are about 8% longer after Red Sox games.

### 3. The delay did not repeat in 2025

![2024 vs 2025 game effects](final-analysis/figures/test_2025_replication.png)

- Refitting the same model on 2025, the westbound Red Sox effects drop to about zero: B +0.64 → +0.05 min, C +0.58 → +0.12 min, trunk +0.20 → −0.06 min. No area is significant.
- The Celtics/Bruins "no effect" result does replicate.
- For prediction, game information lowers held-out error by under 1% within 2024. It doesn't help at all when predicting 2025.
- Every model is off by about 1.4 minutes per hour, so most night-to-night variation comes from things no model sees, such as breakdowns and slow zones.

### Conclusion

- **Stations affected:** we identified them. Kenmore and North Station absorb 3-5× normal ridership on game nights. In 2024, the westbound B and C branches and the trunk saw the largest wait increases.
- **Demand:** quantified as entries and riders per train.
- **Delays:** quantified in minutes, with confidence intervals.

Our hypothesis was that games cause delays near the venues. The delay turned out to be small and specific to 2024 (possibly from how service was rearranged that year, or 2024 track work). The robust, large effect of games is actually crowding of trains, something that we didn't consider going into the project. From personal experience, we all agreed that the result immediately makes a lot of sense, and it's understandable that the T train cars weren't solely built to accomodate average daily commutes but also packed events like sports games.

**Limitations:**
- Ridership is measured for 2024 only, and gated entries count only people entering.
- We measure waiting for a train, not slower boarding or trip times.
- Concerts at the venues aren't labelled.
- Weather is from a single point in Boston.
- The full discussion is in `final-analysis/final_analysis.ipynb`.

## Repository layout

```
Makefile                          build + run everything (see above)
requirements.txt
scripts/download_data.py          downloads MBTA headways, gated entries, weather
src/                              shared logic, imported by the notebooks and tested
  gameday.py                      expected wait, game windows, cleaning, shutdown days
  data_sources.py                 dataset URLs and weather parsing
  schedules.py                    home game schedules for any year
tests/test_gameday.py             unit tests (run by CI)
scraping-boston-sports.ipynb      2024 game schedules → data/
cleaning-mbta-data.ipynb          headway cleaning, shutdown days → data/
game-day-analysis.ipynb           first look at game days (midterm)
november-checkin.ipynb            November check-in (superseded; not run by make)
final-analysis/
  final_analysis.ipynb            main analysis: crowding, regression, model comparison
  test_2025.ipynb                 out-of-year replication on 2025
  figures/                        figures used above
```