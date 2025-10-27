#!/usr/bin/env python3
"""
Ping visualization tool - Create graphs from ping test data.
Requires matplotlib (optional - install with: pip install matplotlib)
"""

from pathlib import Path
from typing import List

from wifi_monitor.analysis import PingRun


class PingVisualizer:
    def __init__(self, csv_file: str):
        """Load ping data from CSV."""
        self.run = PingRun.from_csv(csv_file)

    @property
    def csv_file(self) -> Path:
        return self.run.path

    def _time_series(self) -> tuple[List[float], List[float], List[bool]]:
        times: List[float] = []
        pings: List[float] = []
        spikes: List[bool] = []

        for record in self.run.records:
            if record.ping_ms is None:
                continue
            times.append(record.elapsed_seconds)
            pings.append(record.ping_ms)
            spikes.append(record.is_spike)
        return times, pings, spikes

    def plot_ping_over_time(self, output_file: str | None = None) -> None:
        """Create a plot of ping latency over time."""
        try:
            import matplotlib.pyplot as plt
        except ImportError:
            print("ERROR: matplotlib not installed.")
            print("Install with: pip install matplotlib")
            return

        times, pings, spikes = self._time_series()
        if not times:
            print("No data to plot.")
            return

        fig, ax = plt.subplots(figsize=(14, 6))
        ax.plot(times, pings, "b-", alpha=0.6, linewidth=1, label="Ping latency")

        spike_times = [t for t, flag in zip(times, spikes) if flag]
        spike_pings = [p for p, flag in zip(pings, spikes) if flag]

        if spike_times:
            ax.scatter(
                spike_times,
                spike_pings,
                color="red",
                s=50,
                alpha=0.7,
                label="Detected spikes",
                zorder=5,
            )

        avg_ping = sum(pings) / len(pings)
        ax.axhline(
            y=avg_ping,
            color="green",
            linestyle="--",
            linewidth=1,
            alpha=0.7,
            label=f"Average: {avg_ping:.1f}ms",
        )

        ax.set_xlabel("Time (seconds)", fontsize=11)
        ax.set_ylabel("Latency (ms)", fontsize=11)
        ax.set_title(f"Ping Latency Over Time - {self.csv_file.stem}", fontsize=13, fontweight="bold")
        ax.legend(loc="upper left")
        ax.grid(True, alpha=0.3)

        plt.tight_layout()
        if output_file:
            plt.savefig(output_file, dpi=100)
            print(f"Graph saved to: {output_file}")
        else:
            plt.show()

    def plot_latency_distribution(self, output_file: str | None = None) -> None:
        """Create a histogram of ping latency distribution."""
        try:
            import matplotlib.pyplot as plt
        except ImportError:
            print("ERROR: matplotlib not installed.")
            print("Install with: pip install matplotlib")
            return

        samples = self.run.latency_samples
        if not samples:
            print("No data to plot.")
            return

        fig, ax = plt.subplots(figsize=(10, 6))
        ax.hist(samples, bins=50, color="skyblue", edgecolor="black", alpha=0.7)

        avg = sum(samples) / len(samples)
        ax.axvline(
            x=avg,
            color="red",
            linestyle="--",
            linewidth=2,
            label=f"Average: {avg:.1f}ms",
        )

        ax.set_xlabel("Latency (ms)", fontsize=11)
        ax.set_ylabel("Frequency", fontsize=11)
        ax.set_title(f"Ping Latency Distribution - {self.csv_file.stem}", fontsize=13, fontweight="bold")
        ax.legend()
        ax.grid(True, alpha=0.3, axis="y")

        plt.tight_layout()
        if output_file:
            plt.savefig(output_file, dpi=100)
            print(f"Graph saved to: {output_file}")
        else:
            plt.show()


def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Visualize ping test data with graphs.",
        epilog="""
Examples:
  # Plot ping over time (show on screen)
  python visualize_ping.py logs/ping_log_20250101_120000.csv --time
  
  # Save graphs to files
  python visualize_ping.py logs/ping_log_20250101_120000.csv --time -o ping_over_time.png
  python visualize_ping.py logs/ping_log_20250101_120000.csv --dist -o distribution.png
        """
    )
    
    parser.add_argument(
        'csv_file',
        help='CSV log file to visualize'
    )
    parser.add_argument(
        '--time',
        action='store_true',
        help='Plot ping latency over time'
    )
    parser.add_argument(
        '--dist',
        action='store_true',
        help='Plot latency distribution histogram'
    )
    parser.add_argument(
        '-o', '--output',
        help='Save output to file (PNG)'
    )
    
    args = parser.parse_args()
    
    try:
        visualizer = PingVisualizer(args.csv_file)
        
        if args.time:
            visualizer.plot_ping_over_time(args.output)
        elif args.dist:
            visualizer.plot_latency_distribution(args.output)
        else:
            # Default: show both
            visualizer.plot_ping_over_time()
            visualizer.plot_latency_distribution()
    
    except FileNotFoundError:
        print(f"ERROR: File not found: {args.csv_file}")
        return 1
    except Exception as e:
        print(f"ERROR: {e}")
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main())
