#!/usr/bin/env python3
"""
Bufferbloat Testing Module

Measures network latency under load to detect bufferbloat issues.
Inspired by betterspeedtest.sh and Waveform speed tests.
"""

import time
import statistics
import threading
import subprocess
import re
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional, List, Dict, Tuple
from pathlib import Path
import json

# Import speed testing utilities
from speedtest_utils import SpeedTester


@dataclass
class LatencyStats:
    """Statistical summary of latency measurements."""
    min: float
    percentile_10: float
    median: float
    avg: float
    percentile_90: float
    max: float
    stddev: float
    samples: int
    
    def to_dict(self):
        return asdict(self)


@dataclass
class BufferbloatResult:
    """Complete bufferbloat test results."""
    timestamp: str
    test_duration: int
    
    # Baseline
    idle_latency: LatencyStats
    idle_latency_samples: Optional[List[float]] = None
    
    # Download test
    download_speed_mbps: Optional[float] = None
    download_latency: Optional[LatencyStats] = None
    download_latency_samples: Optional[List[float]] = None
    download_latency_increase: Optional[float] = None
    download_grade: Optional[str] = None
    download_grade_desc: Optional[str] = None
    
    # Upload test
    upload_speed_mbps: Optional[float] = None
    upload_latency: Optional[LatencyStats] = None
    upload_latency_samples: Optional[List[float]] = None
    upload_latency_increase: Optional[float] = None
    upload_grade: Optional[str] = None
    upload_grade_desc: Optional[str] = None
    
    # Overall
    overall_grade: str = "F"
    packet_loss_percent: float = 0.0
    connection_assessment: dict = None
    
    # Metadata
    test_server: str = "auto"
    ping_target: str = "8.8.8.8"
    run_label: str = ""
    
    def to_dict(self):
        """Convert to dictionary for JSON export."""
        result = {}
        for key, value in asdict(self).items():
            if isinstance(value, LatencyStats):
                result[key] = value.to_dict()
            else:
                result[key] = value
        return result
    
    def save_json(self, filepath: Path):
        """Save results to JSON file."""
        with open(filepath, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)


class BufferbloatTest:
    """
    Bufferbloat test engine.
    
    Measures idle latency, then performs download and upload tests
    while monitoring latency to detect bufferbloat.
    """
    
    def __init__(
        self,
        ping_target: str = "8.8.8.8",
        test_server: Optional[str] = None,
        run_label: str = "",
        output_dir: str = "logs",
    ):
        """
        Initialize bufferbloat test.
        
        Args:
            ping_target: Host to ping for latency measurements
            test_server: Speed test server URL (None = auto-detect)
            run_label: Optional label for this test
            output_dir: Directory for output files
        """
        self.ping_target = ping_target
        self.test_server = test_server or "auto"
        self.run_label = run_label
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Ping collection
        self.ping_samples: List[float] = []
        self.ping_failures = 0
        self.ping_lock = threading.Lock()
        self.stop_pinging = threading.Event()
        
    def _parse_ping_time(self, output: str) -> Optional[float]:
        """Extract ping time from ping command output."""
        # Windows: "time=XXms" or "time<XXms"
        match = re.search(r'time[=<](\d+(?:\.\d+)?)ms', output, re.IGNORECASE)
        if match:
            return float(match.group(1))
        
        # Linux/Mac: "time=XX.X ms"
        match = re.search(r'time=(\d+(?:\.\d+)?)\s*ms', output, re.IGNORECASE)
        if match:
            return float(match.group(1))
        
        return None
    
    def _ping_once(self) -> Optional[float]:
        """Execute a single ping and return latency in ms."""
        try:
            # Windows ping command
            result = subprocess.run(
                ['ping', '-n', '1', '-w', '2000', self.ping_target],
                capture_output=True,
                text=True,
                timeout=3
            )
            
            if result.returncode == 0:
                return self._parse_ping_time(result.stdout)
            return None
            
        except (subprocess.TimeoutExpired, Exception):
            return None
    
    def _ping_worker(self, interval: float = 1.0):
        """Background thread that collects ping samples."""
        while not self.stop_pinging.is_set():
            start_time = time.time()
            
            latency = self._ping_once()
            
            with self.ping_lock:
                if latency is not None:
                    self.ping_samples.append(latency)
                else:
                    self.ping_failures += 1
            
            # Sleep for remaining interval
            elapsed = time.time() - start_time
            sleep_time = max(0, interval - elapsed)
            if sleep_time > 0:
                self.stop_pinging.wait(sleep_time)
    
    def _calculate_stats(self, samples: List[float]) -> LatencyStats:
        """Calculate statistical summary of latency samples."""
        if not samples:
            return LatencyStats(0, 0, 0, 0, 0, 0, 0, 0)
        
        sorted_samples = sorted(samples)
        n = len(sorted_samples)
        
        return LatencyStats(
            min=sorted_samples[0],
            percentile_10=sorted_samples[max(0, int(n * 0.1) - 1)] if n >= 10 else sorted_samples[0],
            median=statistics.median(sorted_samples),
            avg=statistics.mean(sorted_samples),
            percentile_90=sorted_samples[min(n - 1, int(n * 0.9))] if n >= 10 else sorted_samples[-1],
            max=sorted_samples[-1],
            stddev=statistics.stdev(sorted_samples) if n > 1 else 0,
            samples=n
        )
    
    def _calculate_grade(self, latency_increase_ms: float) -> Tuple[str, str]:
        """
        Calculate bufferbloat grade based on latency increase.
        
        Grading scale (based on DSLReports/Waveform):
        A: <20ms    (Excellent - no bufferbloat)
        B: 20-40ms  (Good - slight bufferbloat)
        C: 40-100ms (Fair - moderate bufferbloat)
        D: 100-200ms (Poor - significant bufferbloat)
        F: >200ms   (Critical - severe bufferbloat)
        """
        if latency_increase_ms < 20:
            return 'A', 'Excellent - No bufferbloat detected'
        elif latency_increase_ms < 40:
            return 'B', 'Good - Slight bufferbloat'
        elif latency_increase_ms < 100:
            return 'C', 'Fair - Moderate bufferbloat'
        elif latency_increase_ms < 200:
            return 'D', 'Poor - Significant bufferbloat'
        else:
            return 'F', 'Critical - Severe bufferbloat'
    
    def _assess_connection_quality(
        self,
        download_grade: Optional[str],
        upload_grade: Optional[str]
    ) -> dict:
        """
        Assess what activities work well on this connection.
        
        Returns dict of activities and whether they'll work well.
        """
        # Default to True if test wasn't run
        dl_good = download_grade in ['A', 'B'] if download_grade else True
        ul_good = upload_grade in ['A', 'B'] if upload_grade else True
        dl_excellent = download_grade == 'A' if download_grade else True
        ul_excellent = upload_grade == 'A' if upload_grade else True
        
        return {
            'web_browsing': True,  # Works with almost any connection
            'audio_calls': ul_good,  # Needs good upload
            'video_streaming_4k': dl_good,  # Needs good download
            'video_conferencing': dl_good and ul_good,  # Needs both
            'low_latency_gaming': dl_excellent and ul_excellent  # Needs excellent both ways
        }
    
    def measure_idle_latency(self, duration: int = 10) -> LatencyStats:
        """
        Measure baseline latency without load.
        
        Args:
            duration: How long to measure in seconds (default: 10)
        
        Returns:
            LatencyStats with baseline measurements
        """
        print(f"\nMEASURING baseline latency (idle) for {duration} seconds...")
        
        # Reset samples
        with self.ping_lock:
            self.ping_samples = []
            self.ping_failures = 0
        
        # Start ping worker
        self.stop_pinging.clear()
        ping_thread = threading.Thread(target=self._ping_worker, args=(1.0,))
        ping_thread.start()
        
        # Wait for duration
        time.sleep(duration)
        
        # Stop pinging
        self.stop_pinging.set()
        ping_thread.join()
        
        # Calculate stats
        with self.ping_lock:
            samples = self.ping_samples.copy()
            failures = self.ping_failures
        
        stats = self._calculate_stats(samples)
        
        print(f"   OK Baseline: {stats.median:.1f}ms median, {stats.avg:.1f}ms avg")
        print(f"   OK Range: {stats.min:.1f}ms - {stats.max:.1f}ms")
        if failures > 0:
            print(f"   WARNING Packet loss: {failures}/{failures + len(samples)} ({failures/(failures+len(samples))*100:.1f}%)")
        
        return stats
    
    def test_download_with_ping(
        self,
        duration: int = 60,
        num_streams: int = 5
    ) -> Tuple[Optional[float], Optional[LatencyStats]]:
        """
        Perform download test while measuring latency.
        
        Args:
            duration: Test duration in seconds
            num_streams: Number of simultaneous download streams
        
        Returns:
            Tuple of (speed_mbps, latency_stats)
        """
        print(f"\nDOWNLOAD TEST: Monitoring latency during a {duration}s load...")
        
        # Reset samples
        with self.ping_lock:
            self.ping_samples = []
            self.ping_failures = 0
        
        # Start ping worker
        self.stop_pinging.clear()
        ping_thread = threading.Thread(target=self._ping_worker, args=(1.0,))
        ping_thread.start()
        
        # Perform download speed test
        print(f"   Starting {num_streams} download streams...")
        tester = SpeedTester(num_streams=num_streams)
        
        try:
            speed_mbps = tester.test_download_speed(duration=duration)
            print(f"   OK Download complete: {speed_mbps:.1f} Mbps")
        except Exception as e:
            print(f"   WARNING Download test failed: {e}")
            speed_mbps = None
        
        # Stop pinging
        self.stop_pinging.set()
        ping_thread.join()
        
        # Calculate stats
        with self.ping_lock:
            samples = self.ping_samples.copy()
        
        stats = self._calculate_stats(samples)
        
        if stats.samples > 0:
            print(f"   OK Latency under load: {stats.median:.1f}ms median, {stats.avg:.1f}ms avg")
        
        return speed_mbps, stats
    
    def test_upload_with_ping(
        self,
        duration: int = 60,
        num_streams: int = 5
    ) -> Tuple[Optional[float], Optional[LatencyStats]]:
        """
        Perform upload test while measuring latency.
        
        Args:
            duration: Test duration in seconds
            num_streams: Number of simultaneous upload streams
        
        Returns:
            Tuple of (speed_mbps, latency_stats)
        """
        print(f"\nUPLOAD TEST: Monitoring latency during a {duration}s load...")
        
        # Reset samples
        with self.ping_lock:
            self.ping_samples = []
            self.ping_failures = 0
        
        # Start ping worker
        self.stop_pinging.clear()
        ping_thread = threading.Thread(target=self._ping_worker, args=(1.0,))
        ping_thread.start()
        
        # Perform upload speed test
        print(f"   Starting {num_streams} upload streams...")
        tester = SpeedTester(num_streams=num_streams)
        
        try:
            speed_mbps = tester.test_upload_speed(duration=duration)
            print(f"   OK Upload complete: {speed_mbps:.1f} Mbps")
        except Exception as e:
            print(f"   WARNING Upload test failed: {e}")
            speed_mbps = None
        
        # Stop pinging
        self.stop_pinging.set()
        ping_thread.join()
        
        # Calculate stats
        with self.ping_lock:
            samples = self.ping_samples.copy()
        
        stats = self._calculate_stats(samples)
        
        if stats.samples > 0:
            print(f"   OK Latency under load: {stats.median:.1f}ms median, {stats.avg:.1f}ms avg")
        
        return speed_mbps, stats
    
    def run_full_test(
        self,
        idle_duration: int = 10,
        test_duration: int = 60,
        test_download: bool = True,
        test_upload: bool = True
    ) -> BufferbloatResult:
        """
        Run complete bufferbloat test.
        
        Args:
            idle_duration: Baseline measurement duration (default: 10s)
            test_duration: Download/upload test duration (default: 60s)
            test_download: Whether to test download (default: True)
            test_upload: Whether to test upload (default: True)
        
        Returns:
            BufferbloatResult with complete test data
        """
        print("=" * 60)
        print("BUFFERBLOAT TEST")
        print("=" * 60)
        print(f"Target: {self.ping_target}")
        print(f"Test Server: {self.test_server}")
        
        start_time = datetime.now()
        
        # Step 1: Measure idle latency
        idle_stats = self.measure_idle_latency(idle_duration)
        with self.ping_lock:
            idle_samples = self.ping_samples.copy()
        
        # Step 2: Download test
        download_speed = None
        download_stats = None
        download_samples = None
        download_increase = None
        download_grade = None
        download_grade_desc = None
        
        if test_download:
            download_speed, download_stats = self.test_download_with_ping(test_duration)
            with self.ping_lock:
                download_samples = self.ping_samples.copy()
            if download_stats and download_stats.samples > 0:
                download_increase = download_stats.median - idle_stats.median
                download_grade, download_grade_desc = self._calculate_grade(download_increase)
            print(f"   Grade: {download_grade} ({download_grade_desc})")
        
        # Step 3: Upload test
        upload_speed = None
        upload_stats = None
        upload_samples = None
        upload_increase = None
        upload_grade = None
        upload_grade_desc = None
        
        if test_upload:
            upload_speed, upload_stats = self.test_upload_with_ping(test_duration)
            with self.ping_lock:
                upload_samples = self.ping_samples.copy()
            if upload_stats and upload_stats.samples > 0:
                upload_increase = upload_stats.median - idle_stats.median
                upload_grade, upload_grade_desc = self._calculate_grade(upload_increase)
            print(f"   Grade: {upload_grade} ({upload_grade_desc})")
        
        # Calculate overall grade (worst of the two)
        grades = [g for g in [download_grade, upload_grade] if g is not None]
        if grades:
            # F > D > C > B > A, so we sort reverse and take first
            overall_grade = sorted(grades, reverse=True)[0]
        else:
            overall_grade = 'N/A'
        
        # Assess connection quality
        connection_assessment = self._assess_connection_quality(download_grade, upload_grade)
        
        # Calculate packet loss
        total_samples = idle_stats.samples
        if download_stats:
            total_samples += download_stats.samples
        if upload_stats:
            total_samples += upload_stats.samples
        
        total_failures = self.ping_failures
        packet_loss = (total_failures / (total_failures + total_samples) * 100) if total_samples > 0 else 0
        
        # Create result object
        result = BufferbloatResult(
            timestamp=start_time.isoformat(),
            test_duration=idle_duration + (test_duration if test_download else 0) + (test_duration if test_upload else 0),
            idle_latency=idle_stats,
            idle_latency_samples=idle_samples,
            download_speed_mbps=download_speed,
            download_latency=download_stats,
            download_latency_samples=download_samples,
            download_latency_increase=download_increase,
            download_grade=download_grade,
            download_grade_desc=download_grade_desc,
            upload_speed_mbps=upload_speed,
            upload_latency=upload_stats,
            upload_latency_samples=upload_samples,
            upload_latency_increase=upload_increase,
            upload_grade=upload_grade,
            upload_grade_desc=upload_grade_desc,
            overall_grade=overall_grade,
            packet_loss_percent=packet_loss,
            connection_assessment=connection_assessment,
            test_server=self.test_server,
            ping_target=self.ping_target,
            run_label=self.run_label
        )
        
        # Print summary
        self._print_summary(result)
        
        # Save results
        timestamp = start_time.strftime("%Y%m%d_%H%M%S")
        label_suffix = f"_{self.run_label}" if self.run_label else ""
        json_file = self.output_dir / f"bufferbloat_{timestamp}{label_suffix}.json"
        result.save_json(json_file)
        print(f"\nSAVED Results saved to: {json_file}")
        
        return result
    
    def _print_summary(self, result: BufferbloatResult):
        """Print formatted summary of test results."""
        print("\n" + "=" * 60)
        print("BUFFERBLOAT TEST RESULTS")
        print("=" * 60)
        
        print(f"\nOVERALL GRADE: {result.overall_grade}")
        
        print("\nBASELINE (Idle Latency):")
        print(f"   Median: {result.idle_latency.median:.1f}ms")
        print(f"   Average: {result.idle_latency.avg:.1f}ms")
        print(f"   Range: {result.idle_latency.min:.1f}ms - {result.idle_latency.max:.1f}ms")
        
        if result.download_speed_mbps is not None or result.download_latency:
            print("\nDOWNLOAD TEST:")
            if result.download_speed_mbps:
                print(f"   Speed: {result.download_speed_mbps:.1f} Mbps")
            if result.download_latency:
                print(f"   Latency: {result.download_latency.median:.1f}ms median ({result.download_latency_increase:+.1f}ms)")
                print(f"   Grade: {result.download_grade} - {result.download_grade_desc}")
        
        if result.upload_speed_mbps is not None or result.upload_latency:
            print("\nUPLOAD TEST:")
            if result.upload_speed_mbps:
                print(f"   Speed: {result.upload_speed_mbps:.1f} Mbps")
            if result.upload_latency:
                print(f"   Latency: {result.upload_latency.median:.1f}ms median ({result.upload_latency_increase:+.1f}ms)")
                print(f"   Grade: {result.upload_grade} - {result.upload_grade_desc}")
        
        print("\nCONNECTION QUALITY:")
        for activity, works in result.connection_assessment.items():
            icon = "OK" if works else "WARNING"
            name = activity.replace('_', ' ').title()
            print(f"   {icon} {name}")
        
        if result.packet_loss_percent > 0:
            print(f"\nPACKET LOSS: {result.packet_loss_percent:.2f}%")
        
        print("=" * 60)


if __name__ == "__main__":
    # Simple test when run directly
    test = BufferbloatTest(ping_target="8.8.8.8")
    result = test.run_full_test(
        idle_duration=10,
        test_duration=15,  # Short test for demo
        test_download=True,
        test_upload=True
    )
