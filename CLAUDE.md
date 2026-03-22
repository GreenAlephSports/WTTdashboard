# CLAUDE.md — WTTdashboard Codebase Guide

## Project Overview

WTTdashboard is a **sports betting analytics platform** built for "GreenAleph" — a sports betting operation. The platform tracks wagers across NBA, NCAAB, NHL, NFL, Tennis, and MLB. It focuses on:

- **Principal deployment** (dollars staked per league)
- **Realized profit/loss** tracking
- **Expected Value (EV)** analysis for futures and parlays
- **Futures odds monitoring** across 8 sportsbooks

The stack is **Python + Streamlit + MySQL + Pandas/Matplotlib/Plotly**.

---

## Repository Structure

```
WTTdashboard/
├── app.py                          # Main Streamlit dashboard (2,900+ lines, 13 pages)
├── app_backup.py                   # Backup of main app
├── ev_dashboard.py                 # EV snapshot calculator (standalone script)
├── ev-table.py                     # Futures EV table Streamlit app
├── mlb_app.py                      # MLB odds tracker Streamlit app
├── mlb_principal_viz_app.py        # MLB principal breakdown Streamlit app
├── participant-odds.py             # Participant odds viewer Streamlit app
├── update_ev.py                    # Scheduled EV update script (runs via GitHub Actions)
├── requirements.txt                # Python dependencies
├── EV-Modeling/                    # Jupyter notebooks for ad-hoc EV analysis
│   ├── NBA_EV_breakdown.ipynb
│   ├── MLB2024_EVA_GA1.ipynb
│   ├── Portfolio_EV_over_time.ipynb
│   ├── NFLPlayoffs_EV_Calculator_WildCardRound2025.ipynb
│   ├── 4-team-tournament_EV-Model.ipynb
│   ├── 8-team-tournament_EV-Model.ipynb
│   └── ...
├── parlay-analysis/                # NBA scenario CSVs and notebooks
├── .github/workflows/
│   └── ev-snapshot.yml             # Daily cron: runs update_ev.py at 18:28 UTC
└── .devcontainer/
    └── devcontainer.json           # Python 3.11, port 8501, auto-installs requirements
```

---

## Application Files

### `app.py` — Main Dashboard
The primary Streamlit app. Uses sidebar navigation to render 13 pages:

| Page | Description |
|------|-------------|
| Main Page | Principal Dashboard (GA1) — active principal by league, $ deployed, realized profit |
| Principal Volume | Volume breakdown by league |
| Betting Frequency | Betting frequency patterns |
| NBA Charts | Active NBA bets, parlay analysis |
| NCAAB Charts | Active NCAAB bets |
| NHL Charts | Active NHL bets |
| NFL Charts | Active NFL bets |
| NFL Playoffs EV | EV analysis for NFL playoffs |
| Tennis Charts | Futures and active tennis bets |
| MLB Charts | Active MLB bets |
| MLB Principal Tables | Principal tracking for MLB |
| NBA Participant Positions | Participant-level NBA analytics |
| NFL Participant Positions | Participant-level NFL analytics |

**Database connection**: Uses `st.secrets` for credentials (Streamlit Cloud Secrets).

### `ev_dashboard.py` — EV Snapshot Calculator
Standalone script that:
1. Fetches active NBA futures bets from the betting database
2. Looks up best odds from the futures database at bet placement date
3. Calculates parlay probability = product of individual leg probabilities
4. Allocates EV proportionally across parlay legs
5. Writes snapshot to `ev_history` table

### `update_ev.py` — Scheduled EV Update
Runs daily via GitHub Actions. Uses `BET_*` and `FUT_*` environment variables (not `st.secrets`). Writes to `ev_history` table.

### `ev-table.py` — Futures EV Table App
Streamlit app displaying EV metrics for NBA championship, conference, division, and award markets. Interactive filtering and visualization.

### `mlb_app.py` / `participant-odds.py`
Lightweight Streamlit apps for tracking live MLB odds and NBA/NFL participant positions. These have hardcoded database credentials (see Security section).

---

## Database Architecture

### Dual MySQL Databases on AWS RDS

**Betting Database** (`us-east-1`):
- Endpoint: `betting-db.cp86ssaw6cm7.us-east-1.rds.amazonaws.com`
- Tables: `bets`, `legs`, `ev_history`

**Futures Database** (`us-east-2`):
- Endpoint: `greenalephfutures.cnwukek8ge3b.us-east-2.rds.amazonaws.com`
- Tables: `NBAChampionship`, `NBAEasternConference`, `NBAWesternConference`, NBA division tables, etc.

### Key Table Schemas

**`bets`**: WagerID, DollarsAtStake, PotentialPayout, NetProfit, WhichBankroll, WLCA (Win/Loss/Cashout/Active), DateTimePlaced

**`legs`**: WagerID, LeagueName, EventType, EventLabel, ParticipantName, LegCount

**`ev_history`**: snapshot_date, expected_value

**Futures tables** (e.g. `NBAChampionship`): team_name, date_created, and one column per sportsbook (BetMGM, DraftKings, Caesars, ESPNBet, FanDuel, BallyBet, RiversCasino, Bet365)

### Credential Handling

| Context | Credential Method |
|---------|------------------|
| `app.py` | `st.secrets["DB_HOST"]` etc. (Streamlit Cloud) |
| `update_ev.py` / CI | `os.environ["BET_HOST"]` / `FUT_HOST` etc. |
| `ev-table.py`, `participant-odds.py`, `mlb_app.py` | **Hardcoded** (needs refactor — see Security) |

---

## Core Utilities and Shared Functions

These functions appear across multiple files. Always use consistent implementations:

```python
def american_odds_to_decimal(american_odds: int) -> float:
    """Converts American odds (e.g. +150, -110) to decimal multiplier."""

def american_odds_to_prob(american_odds: int) -> float:
    """Returns implied probability from American odds."""

def best_odds_decimal_prob(row) -> tuple[float, float]:
    """Returns (best_decimal_odds, best_implied_probability) across all sportsbooks."""

def cast_odds(value) -> int | None:
    """Parses odds values from DB (handles string/int/None, regex for +/- format)."""
```

### Key Mappings

**`futures_table_map`**: `dict[(EventType, EventLabel), table_name]` — maps bet leg metadata to futures DB table

**`team_alias_map`**: Normalizes 30 NBA team names to short aliases (e.g. `"Boston Celtics" → "BOS"`)

**`sportsbook_cols`**: `["BetMGM", "DraftKings", "Caesars", "ESPNBet", "FanDuel", "BallyBet", "RiversCasino", "Bet365"]`

---

## Environment Variables

### For GitHub Actions / `update_ev.py`
```
BET_HOST    # Betting DB hostname
BET_USER    # Betting DB username
BET_PW      # Betting DB password
BET_DB      # Betting DB database name

FUT_HOST    # Futures DB hostname
FUT_USER    # Futures DB username
FUT_PW      # Futures DB password
FUT_DB      # Futures DB database name
```

### For Streamlit Apps (`app.py`)
Configured via Streamlit Cloud Secrets UI or `.streamlit/secrets.toml` locally:
```toml
DB_HOST = "..."
DB_USER = "..."
DB_PASSWORD = "..."
DB_NAME = "..."
```

---

## Development Workflow

### Local Setup

```bash
# Uses devcontainer (Python 3.11)
pip install -r requirements.txt

# Run main dashboard
streamlit run app.py

# Run other apps
streamlit run ev-table.py
streamlit run mlb_principal_viz_app.py
```

Port 8501 is exposed automatically in devcontainer/Codespaces.

### GitHub Actions / CI

The only automated workflow is `ev-snapshot.yml`:
- **Trigger**: Daily cron `28 18 * * *` (1:28 AM EDT) + `workflow_dispatch`
- **Action**: Runs `python update_ev.py` with DB secrets injected as environment variables
- **Required Secrets** (set in GitHub repo settings): `BET_HOST`, `BET_USER`, `BET_PW`, `BET_DB`, `FUT_HOST`, `FUT_USER`, `FUT_PW`, `FUT_DB`

### No Test Suite

There are no automated tests. Validation is manual (run app, inspect charts). When making changes:
- Test by running the relevant Streamlit app locally
- Check database query results by printing DataFrames before rendering
- Verify EV calculations match expected output in Jupyter notebooks

---

## Dependencies (`requirements.txt`)

```
streamlit==1.30.0
pandas==2.1.4
matplotlib==3.8.0
mysql-connector-python==8.3.0
plotly
pymysql
sqlalchemy
```

---

## Code Conventions

### SQL Queries
- Raw SQL strings throughout (no ORM). Always use parameterized queries or string-formatted queries with validated inputs.
- Database connections are opened per query in most scripts; close connections explicitly.

### Streamlit Structure
- Use `st.sidebar.radio()` for top-level navigation in multi-page apps
- Cache database queries with `@st.cache_data` where appropriate (reduces RDS load)
- Use `st.columns()` for side-by-side metric display

### Plotting
- **Matplotlib** for static bar charts, line charts
- **Plotly** for interactive charts (hover, zoom)
- Titles, labels, and tick formatting are set explicitly on every chart — don't skip these

### EV Calculations
- Always convert American odds to decimal before arithmetic
- EV formula: `EV = (prob_win * payout) - (prob_lose * stake)`
- For parlays: combined probability = product of individual leg probabilities
- Allocate EV across parlay legs proportionally by excess decimal odds

### Data Types
- Odds from DB may arrive as strings, ints, or None — always run through `cast_odds()`
- Profit/loss columns use `float`; stake/payout use `float`
- Dates stored as `DATETIME` in MySQL; parse with `pd.to_datetime()`

---

## Security Notes

**Known Issues (do not replicate)**:
- `ev-table.py`, `participant-odds.py`, and `mlb_app.py` contain hardcoded DB credentials. Do not add new hardcoded credentials anywhere.
- When modifying those files, migrate credentials to environment variables using `os.environ.get()`.

**Pattern to follow** (from `update_ev.py`):
```python
import os
host = os.environ.get("BET_HOST")
user = os.environ.get("BET_USER")
pw   = os.environ.get("BET_PW")
db   = os.environ.get("BET_DB")
```

---

## Jupyter Notebooks (`EV-Modeling/`)

These are ad-hoc research notebooks, not part of the production app. They are used to:
- Model tournament EV for specific events (NFL playoffs, NBA championship rounds)
- Prototype new EV calculation approaches before integrating into the app
- Analyze historical portfolio performance

When adding new sports or bet types, prototype in a notebook first.

---

## Common Tasks

### Add a New Dashboard Page to `app.py`
1. Add the page name to the `st.sidebar.radio()` options list
2. Add an `elif page == "New Page Name":` block
3. Query the database using the existing connection pattern
4. Render with `st.dataframe()`, `st.pyplot()`, or `st.plotly_chart()`

### Add a New Futures Market
1. Create the table in the futures DB with the same schema as existing futures tables
2. Add the mapping to `futures_table_map` in `ev_dashboard.py` and `ev-table.py`
3. Add team name normalizations to `team_alias_map` if needed

### Update the EV Snapshot Logic
Modify `update_ev.py` (used in production CI) and keep `ev_dashboard.py` in sync for local/notebook use.

### Add a New Sportsbook
Add the column name to `sportsbook_cols` list in `ev_dashboard.py`, `ev-table.py`, and anywhere `best_odds_decimal_prob()` iterates over sportsbooks.

---

## Architecture Decisions

- **Streamlit over Flask/FastAPI**: Chosen for rapid development and built-in data widgets, no frontend needed.
- **Raw SQL over ORM**: Keeps queries explicit and easy to debug; the schema is stable.
- **Dual RDS instances**: Separation of betting records (transactional) from futures odds (reference data).
- **Matplotlib + Plotly**: Matplotlib for batch/static charts, Plotly for interactive Streamlit charts.
- **Daily CI cron**: EV snapshots run once per day rather than on-demand to limit DB load.
