# Livestream Chat Analytics

Portfolio project: analyzing chat data from livestreams (currently Twitch channel `altitudesr`).

## Current Approach

**CSV-first, incremental.** Raw chat CSVs are placed in `data/raw/` and analyzed in Jupyter notebooks. No CLI or database yet — building incrementally.

## Quick Start

### 1. Install dependencies

```powershell
pip install pandas numpy matplotlib seaborn vaderSentiment jupyter
```

### 2. Add your chat CSV

Place your Twitch chat export in `data/raw/`. Format:

```
time,user_name,user_color,message
51,malikmvp4,#daa520,"morning boys"
63,malikmvp4,#daa520,"good day to be a nuggets fan"
```

### 3. Run the notebook

```powershell
python -m notebook notebooks/
```

Open `01_minimal.ipynb` and run cells in order.

## What's Working

- [x] CSV loading
- [x] Basic stats (top chatters)
- [x] Sentiment analysis (VADER)

## What's Planned

| Phase | Status |
|-------|--------|
| Sports topic detection | Next |
| Activity patterns / time series | Planned |
| Chatter profiles | Planned |
| Database integration | Planned |
| YouTube/Kick support | Planned |

## Project Structure

```
livestream-chat-analytics/
├── notebooks/
│   └── 01_minimal.ipynb          # Start here
├── data/
│   └── raw/                      # Place CSVs here
├── config/
│   └── settings.yaml             # Future: sports topics, thresholds
├── src/                          # Source code (being built incrementally)
│   ├── database.py               # SQLite schema
│   ├── analysis/                 # Analysis modules
│   └── platforms/                # Platform harvesters
└── requirements.txt
```

## License

MIT
