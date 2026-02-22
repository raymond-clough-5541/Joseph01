# Hebrew Text Analyzer Script

This repository includes `analyze_hebrew_text.py`, a CLI script for analyzing complex text documents that mix:
- Hebrew script
- English transliterations
- Bible verse references (e.g., `Genesis 1:1`)

## Quick start

```bash
python3 analyze_hebrew_text.py your_text.txt
```

## Useful options

- `--top 50` show top 50 tokens
- `--stopwords stopwords.txt` remove frequent filler words
- `--translit-map transliterations.json` use custom transliteration grouping
- `--json-out report.json` save full machine-readable report

## Transliteration map format

```json
{
  "yhwh": ["YHWH", "Yahweh", "Adonai", "HaShem"],
  "elohim": ["Elohim", "Elohiym"]
}
```

## Stopwords file format

One word per line. Lines starting with `#` are ignored.
