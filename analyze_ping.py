#!/usr/bin/env python3
"""
Ping data analyzer - Compare and visualize ping test results.
Useful for analyzing WiFi vs powerline ethernet performance.
"""

from pathlib import Path

from wifi_monitor.analysis import PingRun


class PingAnalyzer:
    """Backward-compatible wrapper around the shared analysis utilities."""

    def __init__(self, csv_file: str):
        self.run = PingRun.from_csv(csv_file)

    @property
    def csv_file(self) -> Path:
        return self.run.path

    def get_stats(self) -> dict:
        """Return computed statistics as a dictionary."""
        return self.run.stats().to_dict()

    def get_burst_analysis(self, window_size: int = 15) -> list:
        """Return burst events as a list of dictionaries."""
        return [burst.to_dict() for burst in self.run.burst_events(window_size)]

    def print_report(self) -> None:
        """Print detailed analysis report."""
        stats = self.run.stats()
        bursts = self.run.burst_events()

        print(f"\n{'=' * 70}")
        print("DETAILED PING ANALYSIS")
        print(f"{'=' * 70}")
        print(f"File: {self.csv_file}")
        print(f"Duration: {stats.duration:.1f} seconds\n")

        print("BASIC STATISTICS:")
        print(f"  Total successful pings: {stats.total_pings}")
        print(f"  Failed pings: {stats.failed_pings}")
        print(f"  Success rate: {stats.success_rate:.2f}%")

        print("\nLATENCY DISTRIBUTION:")
        print(f"  Min: {stats.min:.2f}ms")
        print(f"  Max: {stats.max:.2f}ms")
        print(f"  Average: {stats.avg:.2f}ms")
        print(f"  Median: {stats.median:.2f}ms")
        print(f"  Std Dev: {stats.stdev:.2f}ms")
        print(f"  95th percentile: {stats.p95:.2f}ms")
        print(f"  99th percentile: {stats.p99:.2f}ms")

        print("\nSPIKE ANALYSIS:")
        print(f"  Total spikes detected: {stats.spike_count}")

        if bursts:
            print("\n  BURST EVENTS (clusters of spikes within 15s):")
            print(f"  Bursts detected: {len(bursts)}")
            for idx, burst in enumerate(bursts[:5], 1):
                print(
                    f"    {idx}. Time: {burst.start_time:.1f}s-{burst.end_time:.1f}s | "
                    f"Duration: {burst.duration:.1f}s | "
                    f"Spikes: {burst.spike_count} | "
                    f"Peak: {burst.max_ping:.1f}ms"
                )

        print(f"\n{'=' * 70}\n")


def compare_tests(test1_csv: str, test2_csv: str, label1: str = "Test 1", label2: str = "Test 2") -> None:
    """Compare two ping test results."""
    analyzer1 = PingAnalyzer(test1_csv)
    analyzer2 = PingAnalyzer(test2_csv)

    stats1 = analyzer1.run.stats()
    stats2 = analyzer2.run.stats()
    
    print(f"\n{'='*70}")
    print(f"COMPARISON: {label1} vs {label2}")
    print(f"{'='*70}\n")
    
    metrics = [
        ("avg", "Average (ms)", stats1.avg, stats2.avg, "ms"),
        ("median", "Median (ms)", stats1.median, stats2.median, "ms"),
        ("stdev", "Std Dev (ms)", stats1.stdev, stats2.stdev, "ms"),
        ("p95", "95th percentile (ms)", stats1.p95, stats2.p95, "ms"),
        ("p99", "99th percentile (ms)", stats1.p99, stats2.p99, "ms"),
        ("max", "Max (ms)", stats1.max, stats2.max, "ms"),
        ("spike_count", "Spike Count", stats1.spike_count, stats2.spike_count, "count"),
        ("success_rate", "Success Rate (%)", stats1.success_rate, stats2.success_rate, "%"),
    ]
    
    print(f"{'Metric':<25} {label1:<12} {label2:<12} {'Difference':<12}")
    print("-" * 70)
    
    for key, label, val1, val2, unit in metrics:
        if unit == "%":
            diff = val2 - val1
            print(f"{label:<25} {val1:>10.2f}% {val2:>10.2f}% {diff:+10.2f}%")
        elif unit == "count":
            diff = int(val2 - val1)
            print(f"{label:<25} {int(val1):>10} {int(val2):>10} {diff:+10d}")
        else:
            diff = val2 - val1
            print(f"{label:<25} {val1:>10.2f} ms {val2:>10.2f} ms {diff:+10.2f} ms")
    
    print(f"\n{'='*70}\n")


def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Analyze ping test results and compare WiFi vs powerline ethernet.",
        epilog="""
Examples:
  # Analyze a single test
  python analyze_ping.py logs/ping_log_20250101_120000.csv
  
  # Compare WiFi vs Powerline ethernet
  python analyze_ping.py logs/wifi/ping_log_*.csv logs/powerline/ping_log_*.csv --compare
  
  # Quick compare two tests
  python analyze_ping.py --compare \\
    logs/ping_log_wifi.csv \\
    logs/ping_log_powerline.csv \\
    --label1 "WiFi" --label2 "Powerline Ethernet"
        """
    )
    
    parser.add_argument(
        'csv_file',
        nargs='?',
        help='CSV log file to analyze'
    )
    parser.add_argument(
        'csv_file2',
        nargs='?',
        help='Second CSV file for comparison'
    )
    parser.add_argument(
        '--compare',
        action='store_true',
        help='Compare two test results'
    )
    parser.add_argument(
        '--label1',
        default='WiFi',
        help='Label for first test (default: WiFi)'
    )
    parser.add_argument(
        '--label2',
        default='Powerline Ethernet',
        help='Label for second test (default: Powerline Ethernet)'
    )
    
    args = parser.parse_args()
    
    if args.compare and args.csv_file2:
        compare_tests(args.csv_file, args.csv_file2, args.label1, args.label2)
    elif args.csv_file:
        analyzer = PingAnalyzer(args.csv_file)
        analyzer.print_report()
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
