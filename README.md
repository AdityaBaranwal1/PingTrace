# PingTrace

PingTrace is a Windows-focused toolkit for measuring latency, detecting spikes, and comparing network links. It combines a command-line monitor, automated bufferbloat tests, post-run analysis, and an optional Streamlit dashboard.

## Key Capabilities

- Continuous ICMP monitoring with configurable interval and spike detection.
- CSV, text, and JSON logging for each run (including CPU, memory, and Wi-Fi signal metrics).
- Windows adapter event polling to correlate disconnects, reconnects, and driver issues.
- Active bufferbloat test that loads the network while measuring latency changes.
- Offline analysis utilities for statistics, burst detection, comparisons, and visualizations.
- Streamlit dashboard for real-time charts and run management.

## Installation

Requirements:
- Python 3.8 or newer.
- Windows (uses the built-in `ping` command and the WLAN event log).

Install dependencies:

```bash
pip install -r requirements.txt
```

The project also ships with `setup.bat` if you prefer a guided installation.

## Quick Start

### Run the CLI monitor

```bash
python -m wifi_monitor --duration 1800
```

This pings `8.8.8.8` every second for 30 minutes, writes artifacts into `logs/`, and prints periodic summaries. The legacy entry point (`python ping_monitor.py`) is still available but now forwards to the package CLI.

Common options:

| Option | Description |
| --- | --- |
| `--target 1.1.1.1` | Override the host to ping. |
| `--interval 0.5` | Sample twice per second. |
| `--spike-threshold 25` | Mark spikes when latency jumps more than 25 ms above the running average. |
| `--output-dir runs/wifi` | Write results to a custom folder. |

### Run the bufferbloat test

```bash
python -m wifi_monitor --bufferbloat --idle-duration 10 --test-duration 60
```

The test measures idle latency, then runs download and upload load phases while tracking latency increases. Results are saved as JSON for later review.

### Analyze a run

```bash
python analyze_ping.py logs/ping_log_20250101_120000.csv
```

The report includes success rate, latency distribution, spike counts, and detected burst events. To compare two runs:

```bash
python analyze_ping.py --compare logs/wifi.csv logs/powerline.csv --label1 WiFi --label2 Powerline
```

### Visualize the data

```bash
python visualize_ping.py logs/ping_log_20250101_120000.csv --time
python visualize_ping.py logs/ping_log_20250101_120000.csv --dist -o latency_hist.png
```

### Launch the dashboard

```bash
streamlit run streamlit_app.py
```

Use the sidebar to start or stop runs, inspect real-time plots, trigger bufferbloat tests, and compare historical results.

## Project Structure

```
wifi_monitor/          Core package
  analysis.py          Shared CSV parsing and stats helpers
  cli.py               Command-line interface
  config.py            Argument parsing and defaults
  events.py            Windows adapter event polling
  logging_utils.py     CSV/text/JSON helpers
  monitor.py           Ping monitor implementation
  system.py            Wi-Fi/system metric collection
analyze_ping.py        CLI wrapper for offline analysis
visualize_ping.py      CLI wrapper for matplotlib plots
streamlit_app.py       Optional dashboard
bufferbloat_test.py    Active load test
speedtest_utils.py     Multi-threaded download/upload helpers
requirements.txt       Python dependencies
```

## Tips and Troubleshooting

- Close high-bandwidth applications while testing to avoid unrelated spikes.
- Keep the ping target consistent when comparing two links.
- On long runs, use `--output-dir` to separate results (for example `logs/wifi` and `logs/powerline`).
- If event log access is unavailable, adapter monitoring is skipped automatically.
- Use `analyze_ping.py` after each run to confirm the spike threshold is appropriate for your environment.

## Development Notes

- The monitoring logic lives in the `wifi_monitor` package for reuse across the CLI, Streamlit app, and analysis tools.
- Type hints and modular helpers make it straightforward to plug the monitor into other interfaces.
- Optional dependencies (`matplotlib`, `streamlit`, `plotly`, `pandas`, `pywin32`) are listed in `requirements.txt`; install only what you plan to use.

## License

This project is provided as-is. Feel free to adapt it to your environment.

