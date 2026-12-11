# Boston Game Day Transit Analysis
#
#   make            everything: venv, data, all notebooks (2024 analysis + 2025 out-of-year test)
#   make install    create .venv and install requirements.txt
#   make data       download 2024 MBTA headways, gated entries, weather; scrape 2024 game schedules
#   make run        clean the data and run the 2024 analysis notebooks
#   make run-2025   download 2025 data and run the 2025 out-of-year test
#   make test       run the unit tests
#   make clean      remove the venv and the data files this Makefile downloads/generates
#
# Use a different interpreter with:  make PYTHON=python3.12

PYTHON ?= python3
VENV   := .venv
PY     := $(VENV)/bin/python
RUN_NB := $(PY) -m nbconvert --to notebook --execute --inplace

GAMES_2024 := data/redsox_2024_home_games.csv data/celtics_2024_home_games.csv data/bruins_2024_home_games.csv
CLEANED    := data/green_headways_clean.csv

.PHONY: all install data data-2025 games-2024 run run-2025 test clean

all: run run-2025

# --- environment -------------------------------------------------------------
install: $(VENV)/.installed

$(VENV)/.installed: requirements.txt
	$(PYTHON) -m venv $(VENV)
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r requirements.txt
	touch $@

# --- data ---------------------------------------------------------------------
# download_data.py skips files that already exist, so this is cheap to rerun
data: install games-2024
	$(PY) scripts/download_data.py

data-2025: install
	$(PY) scripts/download_data.py --year 2025

# the scraping notebook writes all three schedules at once; run it only if one is missing
games-2024: install
	@for f in $(GAMES_2024); do \
	  if [ ! -f $$f ]; then $(RUN_NB) scraping-boston-sports.ipynb; exit $$?; fi; \
	done; echo "game schedules: already scraped"

# cleaning writes green_headways_clean.csv, green_hourly_clean.csv and shutdown_days.csv
$(CLEANED): | data
	$(RUN_NB) cleaning-mbta-data.ipynb

# --- analysis -----------------------------------------------------------------
# notebooks run from their own folder, so final-analysis/ reads ../data
run: $(CLEANED)
	$(RUN_NB) game-day-analysis.ipynb
	$(RUN_NB) final-analysis/final_analysis.ipynb

run-2025: $(CLEANED) data-2025
	$(RUN_NB) final-analysis/test_2025.ipynb

# --- tests --------------------------------------------------------------------
test: install
	$(PY) -m pytest -q

# removes only what this Makefile creates; other files you keep in data/ are left alone
clean:
	rm -rf $(VENV) data/Headways_2024 data/Headways_2025
	rm -f data/GSE_2024.csv data/boston_weather_202[45]_hourly.csv $(GAMES_2024) data/*_2025_home_games.csv
	rm -f data/green_headways_clean.csv data/green_hourly.csv data/green_hourly_clean.csv data/shutdown_days.csv
	rm -f data/hourly_202[45].csv data/route_counts_*.csv data/station_names.csv
