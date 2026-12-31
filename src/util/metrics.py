"""
Metrics collection module
"""

from prometheus_client import Counter, Histogram, Gauge, Summary
import time
from typing import Optional

class MetricsCollector:
    """Collects and exposes application metrics."""
    
    def __init__(self):
        # Counters
        self.jobs_started = Counter('aegisrecover_jobs_started_total', 'Total jobs started')
        self.jobs_completed = Counter('aegisrecover_jobs_completed_total', 'Total jobs completed')
        self.jobs_failed = Counter('aegisrecover_jobs_failed_total', 'Total jobs failed')
        
        # Histograms
        self.scan_duration = Histogram('aegisrecover_scan_duration_seconds', 'Scan duration in seconds')
        self.recovery_duration = Histogram('aegisrecover_recovery_duration_seconds', 'Recovery duration in seconds')
        
        # Gauges
        self.active_jobs = Gauge('aegisrecover_active_jobs', 'Number of active jobs')
        self.storage_usage = Gauge('aegisrecover_storage_usage_bytes', 'Storage usage in bytes')
        
        # Summaries
        self.chunk_processing_time = Summary('aegisrecover_chunk_processing_seconds', 'Time spent processing chunks')
    
    def start_job(self):
        """Record job start."""
        self.jobs_started.inc()
        self.active_jobs.inc()
    
    def complete_job(self):
        """Record job completion."""
        self.jobs_completed.inc()
        self.active_jobs.dec()
    
    def fail_job(self):
        """Record job failure."""
        self.jobs_failed.inc()
        self.active_jobs.dec()
    
    def record_scan_duration(self, duration: float):
        """
        Record scan duration.
        
        Args:
            duration: Scan duration in seconds
        """
        self.scan_duration.observe(duration)
    
    def record_recovery_duration(self, duration: float):
        """
        Record recovery duration.
        
        Args:
            duration: Recovery duration in seconds
        """
        self.recovery_duration.observe(duration)
    
    def update_storage_usage(self, bytes_used: int):
        """
        Update storage usage gauge.
        
        Args:
            bytes_used: Bytes used
        """
        self.storage_usage.set(bytes_used)
    
    def time_chunk_processing(self):
        """Time chunk processing."""
        return self.chunk_processing_time.time()

# Global metrics collector instance
metrics_collector = MetricsCollector()

def get_metrics() -> MetricsCollector:
    """
    Get the global metrics collector.
    
    Returns:
        MetricsCollector instance
    """
    return metrics_collector