#!/usr/bin/env python3
"""
Speed Test Utilities

Provides HTTP-based download and upload speed testing
using multiple simultaneous connections.
"""

import time
import threading
import urllib.request
import urllib.error
from typing import List, Optional, Callable
import io


# Public test file URLs for download testing
TEST_FILES = {
    'small': 'http://speedtest.tele2.net/10MB.zip',  # 10MB
    'medium': 'http://speedtest.tele2.net/100MB.zip',  # 100MB - infinite stream
    'large': 'http://speedtest.tele2.net/1GB.zip',  # 1GB - infinite stream
    'cloudflare': 'https://speed.cloudflare.com/__down?bytes=100000000',  # 100MB
}


class SpeedTester:
    """
    HTTP-based speed tester with multi-threaded downloads/uploads.
    """
    
    def __init__(self, num_streams: int = 5, timeout: int = 10):
        """
        Initialize speed tester.
        
        Args:
            num_streams: Number of simultaneous connections (default: 5)
            timeout: Connection timeout in seconds (default: 10)
        """
        self.num_streams = num_streams
        self.timeout = timeout
        self.bytes_downloaded = 0
        self.bytes_uploaded = 0
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        
    def _download_worker(
        self,
        url: str,
        duration: float,
        progress_callback: Optional[Callable] = None
    ):
        """Worker thread for downloading data."""
        start_time = time.time()
        bytes_read = 0
        
        try:
            while time.time() - start_time < duration and not self.stop_event.is_set():
                try:
                    # Open connection
                    with urllib.request.urlopen(url, timeout=self.timeout) as response:
                        chunk_size = 65536  # 64KB chunks
                        
                        # Read until duration expires
                        while time.time() - start_time < duration and not self.stop_event.is_set():
                            chunk = response.read(chunk_size)
                            if not chunk:
                                break
                            
                            bytes_read += len(chunk)
                            
                            with self.lock:
                                self.bytes_downloaded += len(chunk)
                            
                            if progress_callback:
                                progress_callback(len(chunk))
                
                except urllib.error.URLError:
                    # Connection failed, try again
                    time.sleep(0.1)
                    continue
                
        except Exception as e:
            print(f"Download worker error: {e}")
    
    def _upload_worker(
        self,
        url: str,
        duration: float,
        progress_callback: Optional[Callable] = None
    ):
        """Worker thread for uploading data."""
        start_time = time.time()
        bytes_sent = 0
        
        # Generate random data to upload
        chunk_size = 65536  # 64KB chunks
        upload_data = b'0' * chunk_size
        
        try:
            while time.time() - start_time < duration and not self.stop_event.is_set():
                try:
                    # Create request with data
                    req = urllib.request.Request(
                        url,
                        data=upload_data,
                        method='POST',
                        headers={'Content-Type': 'application/octet-stream'}
                    )
                    
                    # Send data
                    with urllib.request.urlopen(req, timeout=self.timeout) as response:
                        response.read()  # Consume response
                    
                    bytes_sent += len(upload_data)
                    
                    with self.lock:
                        self.bytes_uploaded += len(upload_data)
                    
                    if progress_callback:
                        progress_callback(len(upload_data))
                
                except urllib.error.URLError:
                    # Connection failed, try again
                    time.sleep(0.1)
                    continue
                
        except Exception as e:
            print(f"Upload worker error: {e}")
    
    def test_download_speed(
        self,
        duration: float = 10.0,
        url: Optional[str] = None,
        progress_callback: Optional[Callable] = None
    ) -> float:
        """
        Test download speed using multiple simultaneous connections.
        
        Args:
            duration: How long to test in seconds
            url: Download URL (default: auto-select)
            progress_callback: Optional callback(bytes) for progress updates
        
        Returns:
            Download speed in Mbps
        """
        # Reset counters
        with self.lock:
            self.bytes_downloaded = 0
        self.stop_event.clear()
        
        # Use default URL if none provided
        if url is None:
            url = TEST_FILES['medium']
        
        # Start worker threads
        threads = []
        for _ in range(self.num_streams):
            thread = threading.Thread(
                target=self._download_worker,
                args=(url, duration, progress_callback)
            )
            thread.start()
            threads.append(thread)
        
        # Wait for all threads
        for thread in threads:
            thread.join()
        
        # Calculate speed
        with self.lock:
            total_bytes = self.bytes_downloaded
        
        # Convert to Mbps
        speed_mbps = (total_bytes * 8) / (duration * 1_000_000)
        
        return speed_mbps
    
    def test_upload_speed(
        self,
        duration: float = 10.0,
        url: Optional[str] = None,
        progress_callback: Optional[Callable] = None
    ) -> float:
        """
        Test upload speed using multiple simultaneous connections.
        
        Args:
            duration: How long to test in seconds
            url: Upload URL (default: httpbin.org)
            progress_callback: Optional callback(bytes) for progress updates
        
        Returns:
            Upload speed in Mbps
        """
        # Reset counters
        with self.lock:
            self.bytes_uploaded = 0
        self.stop_event.clear()
        
        # Use default URL if none provided
        if url is None:
            # Use Tele2 speedtest for upload testing (more reliable than httpbin)
            url = 'http://speedtest.tele2.net/upload.php'
        
        # Start worker threads
        threads = []
        for _ in range(self.num_streams):
            thread = threading.Thread(
                target=self._upload_worker,
                args=(url, duration, progress_callback)
            )
            thread.start()
            threads.append(thread)
        
        # Wait for all threads
        for thread in threads:
            thread.join()
        
        # Calculate speed
        with self.lock:
            total_bytes = self.bytes_uploaded
        
        # Convert to Mbps
        speed_mbps = (total_bytes * 8) / (duration * 1_000_000)
        
        return speed_mbps
    
    def stop(self):
        """Stop all active transfers."""
        self.stop_event.set()


if __name__ == "__main__":
    # Simple test when run directly
    print("Testing speed tester...")

    tester = SpeedTester(num_streams=3)

    print("\nTesting download speed (10 seconds)...")
    dl_speed = tester.test_download_speed(duration=10)
    print(f"   Download: {dl_speed:.2f} Mbps")

    print("\nTesting upload speed (10 seconds)...")
    ul_speed = tester.test_upload_speed(duration=10)
    print(f"   Upload: {ul_speed:.2f} Mbps")

