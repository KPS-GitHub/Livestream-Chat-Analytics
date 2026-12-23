# Quick Start Guide

## 1. Install dependencies

```powershell
pip install pandas numpy matplotlib seaborn vaderSentiment jupyter
```

## 2. Add your chat CSV

Place Twitch chat exports in `data/raw/`. Format:

```
time,user_name,user_color,message
```

## 3. Run the notebook

```powershell
python -m notebook notebooks/
```

Open `01_minimal.ipynb` and run cells top to bottom.

## Current Status

- CSV loading ✓
- Basic stats ✓
- Sentiment analysis ✓
- Sports detection → next
- Database → later
- CLI → later
