# Order Audit Tracer

Automatically align timelines of HIS orders, pharmacy dispensing, and nursing execution records, marking abnormal breakpoints for manual review. Pure rule engine, no LLM dependency.

## Features

- **Multi-source Data Adapter**: Supports CSV and JSON formats for HIS orders, pharmacy dispensing, and nursing execution data
- **Timeline Alignment Engine**: Groups by patient ID + order ID, automatically sorts and aligns timelines
- **Breakpoint Detection**: Supports 5 types of breakpoint detection (time contradiction, missing环节, sequence anomaly, time window exceeded, status conflict)
- **Multi-format Reports**: Supports JSON, CSV, HTML, and Rich CLI color output
- **CLI Tools**: Provides commands like analyze, view, stats, filter

## Installation

```bash
pip install -r requirements.txt
```

## Quick Start

### 1. Generate Sample Data

```bash
python scripts/generate_sample_data.py
```

### 2. Analyze Data

```bash
python -m src.cli analyze --data-dir data/sample --output output/report.json
```

### 3. View Results

```bash
python -m src.cli view --order-id ORD001
python -m src.cli stats --period 2024-01
```

## Command Reference

- `analyze` - Analyze order timelines, detect breakpoints
- `view` - View single order timeline
- `stats` - Display statistics
- `filter` - Filter analysis results
- `export` - Export reports
- `generate-config` - Generate default config file

## Configuration

Edit `config.yaml` to modify time window thresholds and detection rule switches.

## Project Structure

```
order-audit-tracer/
├── src/              # Source code
│   ├── cli.py        # CLI commands
│   ├── config.py     # Configuration
│   ├── models.py     # Data models
│   ├── data_adapter.py  # Data adapter
│   ├── timeline_aligner.py  # Timeline alignment
│   ├── breakpoint_detector.py  # Breakpoint detection
│   └── report_generator.py  # Report generation
├── data/sample/      # Sample data
├── tests/            # Tests
└── scripts/          # Utility scripts
```

## License

MIT

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
