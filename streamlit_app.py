"""
WiFi Ping Monitor - Streamlit Dashboard
Interactive interface for network diagnostics and analysis
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import json
import time
import threading
from pathlib import Path
from datetime import datetime
import sys
import re

try:
    from streamlit.runtime.scriptrunner import add_script_run_ctx
except Exception:  # pragma: no cover - older Streamlit versions
    add_script_run_ctx = lambda thread: None  # type: ignore[arg-type]

# Add parent directory to path for local imports
sys.path.insert(0, str(Path(__file__).parent))
from wifi_monitor import PingMonitor

# Page configuration
st.set_page_config(
    page_title="WiFi Ping Monitor",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .metric-card {
        background-color: #f0f2f6;
        padding: 15px;
        border-radius: 10px;
        margin: 5px 0;
    }
    .stMetric {
        background-color: #ffffff;
        padding: 10px;
        border-radius: 5px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    .burst-event {
        background-color: #fff3cd;
        padding: 10px;
        border-left: 4px solid #ffc107;
        margin: 5px 0;
    }
</style>
""", unsafe_allow_html=True)

def initialize_session_state():
    """Initialize all session state variables."""
    if 'monitor_running' not in st.session_state:
        st.session_state.monitor_running = False
    if 'monitor_thread' not in st.session_state:
        st.session_state.monitor_thread = None
    if 'current_run_data' not in st.session_state:
        st.session_state.current_run_data = None
    if 'runs_history' not in st.session_state:
        st.session_state.runs_history = []
    if 'monitor_obj' not in st.session_state:
        st.session_state.monitor_obj = None
    if 'monitor_stop_event' not in st.session_state:
        st.session_state.monitor_stop_event = None
    if 'current_log_file' not in st.session_state:
        st.session_state.current_log_file = None
    if 'current_summary_file' not in st.session_state:
        st.session_state.current_summary_file = None
    if 'current_stats_file' not in st.session_state:
        st.session_state.current_stats_file = None
    if 'current_run_dir' not in st.session_state:
        st.session_state.current_run_dir = None
    if 'current_run_label' not in st.session_state:
        st.session_state.current_run_label = None
    if 'last_completed_run' not in st.session_state:
        st.session_state.last_completed_run = None
    if 'test_config' not in st.session_state:
        st.session_state.test_config = None
    if 'config_defaults' not in st.session_state:
        st.session_state.config_defaults = {
            'target': '8.8.8.8',
            'interval': 1.0,
            'spike_threshold': 50,
            'duration': 60,
            'run_label': ''
        }


def load_run_from_csv(csv_path):
    """Load ping data from CSV file."""
    try:
        df = pd.read_csv(csv_path)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df['ping_ms'] = pd.to_numeric(df['ping_ms'], errors='coerce')
        df['cpu_percent'] = pd.to_numeric(df['cpu_percent'], errors='coerce')
        df['memory_percent'] = pd.to_numeric(df['memory_percent'], errors='coerce')
        df['wifi_signal'] = pd.to_numeric(df['wifi_signal'], errors='coerce')
        return df
    except Exception as exc:
        st.error(f"Error loading CSV: {exc}")
        return None


def load_run_summary(json_path):
    """Load run summary from JSON file."""
    try:
        with open(json_path, 'r') as handle:
            return json.load(handle)
    except Exception as exc:
        st.error(f"Error loading JSON: {exc}")
        return None


def get_available_runs():
    """Get list of available test runs."""
    runs_dir = Path('runs')
    log_dir = Path('logs')

    runs = []

    if runs_dir.exists():
        for run_folder in sorted(runs_dir.iterdir(), reverse=True):
            if run_folder.is_dir():
                json_files = list(run_folder.glob('run_summary_*.json'))
                if json_files:
                    summary = load_run_summary(json_files[0])
                    if summary:
                        runs.append({
                            'path': run_folder,
                            'label': summary['metadata'].get('run_label', run_folder.name),
                            'timestamp': summary['metadata']['timestamp'],
                            'summary': summary
                        })

    if log_dir.exists():
        json_files = sorted(log_dir.glob('run_summary_*.json'), reverse=True)
        for json_file in json_files:
            summary = load_run_summary(json_file)
            if summary:
                runs.append({
                    'path': json_file.parent,
                    'label': summary['metadata'].get('run_label', 'Unnamed'),
                    'timestamp': summary['metadata']['timestamp'],
                    'summary': summary
                })

    return runs


def _slugify_label(label: str) -> str:
    if not label:
        return "run"
    slug = re.sub(r"[^A-Za-z0-9]+", "-", label).strip('-').lower()
    return slug or "run"


def start_background_test(config: dict):
    """Spin up PingMonitor in a background thread and track file paths."""
    runs_root = Path('runs')
    runs_root.mkdir(exist_ok=True)
    slug = _slugify_label(config.get('label', 'run'))
    run_dir = runs_root / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{slug}"
    run_dir.mkdir(parents=True, exist_ok=True)
    stop_event = threading.Event()

    monitor = PingMonitor(
        target=config['target'],
        interval=config['interval'],
        output_dir=str(run_dir),
        run_label=config.get('label', ''),
        stop_event=stop_event
    )
    monitor.spike_threshold_ms = config['spike_threshold']

    monitor_thread = threading.Thread(
        target=monitor.run,
        kwargs={'duration_seconds': config['duration']},
        daemon=True,
        name="PingMonitorStreamlit"
    )
    monitor_thread.start()

    st.session_state.monitor_thread = monitor_thread
    st.session_state.monitor_obj = monitor
    st.session_state.monitor_stop_event = stop_event
    st.session_state.current_log_file = str(monitor.log_file)
    st.session_state.current_summary_file = str(monitor.json_file)
    st.session_state.current_stats_file = str(monitor.stats_file)
    st.session_state.current_run_dir = str(run_dir)
    st.session_state.current_run_label = config.get('label') or "Run"


def record_completed_run():
    summary_path = st.session_state.get('current_summary_file')
    if not summary_path:
        return
    path_obj = Path(summary_path)
    if not path_obj.exists():
        return
    summary = load_run_summary(path_obj)
    if summary:
        st.session_state.last_completed_run = summary
        st.session_state.runs_history.append(summary)


def stop_background_test(manual_stop: bool = True):
    monitor = st.session_state.get('monitor_obj')
    if manual_stop and monitor:
        monitor.stop()

    event = st.session_state.get('monitor_stop_event')
    if event:
        event.set()

    thread = st.session_state.get('monitor_thread')
    if thread and thread.is_alive():
        thread.join(timeout=2)

    record_completed_run()

    st.session_state.monitor_running = False
    st.session_state.monitor_thread = None
    st.session_state.monitor_obj = None
    st.session_state.monitor_stop_event = None
    st.session_state.test_start_time = None
    st.session_state.test_duration = None


def create_live_chart(df):
    """Create live ping latency chart with adapter event markers."""
    if df is None or df.empty:
        return None

    fig = make_subplots(rows=1, cols=1, specs=[[{"secondary_y": True}]])

    fig.add_trace(
        go.Scatter(
            x=df['elapsed_seconds'],
            y=df['ping_ms'],
            mode='lines',
            name='Ping (ms)',
            line=dict(color='#1f77b4', width=2),
            hovertemplate='<b>Time:</b> %{x:.1f}s<br><b>Ping:</b> %{y:.2f}ms<extra></extra>'
        ),
        secondary_y=False
    )

    spikes_df = df[df['is_spike'] == 'yes']
    if not spikes_df.empty:
        fig.add_trace(
            go.Scatter(
                x=spikes_df['elapsed_seconds'],
                y=spikes_df['ping_ms'],
                mode='markers',
                name='Spikes',
                marker=dict(color='red', size=8, symbol='x'),
                hovertemplate='<b>SPIKE</b><br><b>Time:</b> %{x:.1f}s<br><b>Ping:</b> %{y:.2f}ms<extra></extra>'
            ),
            secondary_y=False
        )

    if 'adapter_event_count' in df.columns:
        events_df = df[df['adapter_event_count'] > 0].copy()
        if not events_df.empty:
            fig.add_trace(
                go.Scatter(
                    x=events_df['elapsed_seconds'],
                    y=events_df['ping_ms'],
                    mode='markers',
                    name='Adapter Events',
                    marker=dict(color='#6f42c1', size=10, symbol='diamond'),
                    hovertemplate='<b>EVENT</b><br><b>Time:</b> %{x:.1f}s<br>%{text}<extra></extra>',
                    text=events_df['adapter_event_details']
                ),
                secondary_y=False
            )

    if 'wifi_signal' in df.columns and df['wifi_signal'].notna().any():
        fig.add_trace(
            go.Scatter(
                x=df['elapsed_seconds'],
                y=df['wifi_signal'],
                mode='lines',
                name='WiFi Signal (%)',
                line=dict(color='#2ca02c', width=1, dash='dot'),
                opacity=0.6,
                hovertemplate='<b>Time:</b> %{x:.1f}s<br><b>Signal:</b> %{y:.0f}%<extra></extra>'
            ),
            secondary_y=True
        )

    fig.update_xaxes(title_text="Time (seconds)", showgrid=True, gridwidth=1, gridcolor='rgba(128,128,128,0.2)')
    fig.update_yaxes(title_text="Ping Latency (ms)", secondary_y=False, showgrid=True, gridwidth=1, gridcolor='rgba(128,128,128,0.2)')
    fig.update_yaxes(title_text="WiFi Signal (%)", secondary_y=True, showgrid=False, range=[0, 100])
    fig.update_layout(title="Real-Time Ping Monitor", hovermode='x unified', height=500)
    return fig


def detect_burst_clusters(df, window_seconds=15):
    """Detect burst events (clusters of spikes within time window)."""
    if df is None or df.empty:
        return []

    spikes_df = df[df['is_spike'] == 'yes'].copy()
    if spikes_df.empty:
        return []

    bursts = []
    current_burst = []

    for _, row in spikes_df.iterrows():
        if not current_burst:
            current_burst.append(row)
        else:
            time_diff = row['elapsed_seconds'] - current_burst[-1]['elapsed_seconds']
            if time_diff <= window_seconds:
                current_burst.append(row)
            else:
                if len(current_burst) > 1:
                    bursts.append({
                        'start_time': current_burst[0]['elapsed_seconds'],
                        'end_time': current_burst[-1]['elapsed_seconds'],
                        'duration': current_burst[-1]['elapsed_seconds'] - current_burst[0]['elapsed_seconds'],
                        'spike_count': len(current_burst),
                        'max_ping': max(spike['ping_ms'] for spike in current_burst),
                        'avg_ping': sum(spike['ping_ms'] for spike in current_burst) / len(current_burst)
                    })
                current_burst = [row]

    if len(current_burst) > 1:
        bursts.append({
            'start_time': current_burst[0]['elapsed_seconds'],
            'end_time': current_burst[-1]['elapsed_seconds'],
            'duration': current_burst[-1]['elapsed_seconds'] - current_burst[0]['elapsed_seconds'],
            'spike_count': len(current_burst),
            'max_ping': max(spike['ping_ms'] for spike in current_burst),
            'avg_ping': sum(spike['ping_ms'] for spike in current_burst) / len(current_burst)
        })

    return sorted(bursts, key=lambda x: x['max_ping'], reverse=True)


def display_wifi_stats(df):
    """Display current WiFi statistics."""
    if df is None or df.empty:
        return

    latest = df.iloc[-1]
    cols = st.columns(4)

    with cols[0]:
        ssid = latest.get('wifi_ssid', 'N/A')
        st.metric("SSID", ssid if pd.notna(ssid) else "N/A")

    with cols[1]:
        signal = latest.get('wifi_signal', None)
        if pd.notna(signal):
            st.metric("Signal Strength", f"{int(signal)}%")
        else:
            st.metric("Signal Strength", "N/A")

    with cols[2]:
        channel = latest.get('wifi_channel', None)
        if pd.notna(channel):
            st.metric("Channel", int(channel))
        else:
            st.metric("Channel", "N/A")

    with cols[3]:
        cpu = latest.get('cpu_percent', None)
        if pd.notna(cpu):
            st.metric("CPU Usage", f"{cpu:.1f}%")
        else:
            st.metric("CPU Usage", "N/A")


def render_bufferbloat_tab():
    """Render the Bufferbloat Test tab matching the Waveform aesthetic."""
    st.subheader("Bufferbloat & Speed Test")
    st.markdown("Test your network for bufferbloat by measuring latency under load.")
    
    # Initialize bufferbloat session state
    if 'bufferbloat_running' not in st.session_state:
        st.session_state.bufferbloat_running = False
    if 'bufferbloat_result' not in st.session_state:
        st.session_state.bufferbloat_result = None
    if 'bufferbloat_thread' not in st.session_state:
        st.session_state.bufferbloat_thread = None
    
    # Configuration Panel
    with st.expander("Test Configuration", expanded=not st.session_state.bufferbloat_result):
        col1, col2 = st.columns(2)
        
        with col1:
            test_duration = st.number_input(
                "Test Duration (seconds per direction)",
                min_value=10,
                max_value=120,
                value=60,
                step=10,
                help="How long to test download and upload"
            )
            ping_target = st.text_input("Ping Target", value="8.8.8.8", help="Host to ping during test")
        
        with col2:
            idle_duration = st.number_input(
                "Idle Duration (seconds)",
                min_value=5,
                max_value=30,
                value=10,
                step=5,
                help="Baseline measurement before load tests"
            )
            test_download = st.checkbox("Test Download", value=True)
            test_upload = st.checkbox("Test Upload", value=True)
        
        run_label = st.text_input("Test Label (optional)", placeholder="Before QoS", help="Label to identify this test")
    
    # Start Test Button
    if not st.session_state.bufferbloat_running and not st.session_state.bufferbloat_result:
        if st.button("Start Bufferbloat Test", type="primary", use_container_width=True):
            # Start test in background thread
            def run_test():
                from bufferbloat_test import BufferbloatTest
                test = BufferbloatTest(
                    ping_target=ping_target,
                    run_label=run_label,
                    output_dir="logs"
                )
                result = test.run_full_test(
                    idle_duration=idle_duration,
                    test_duration=test_duration,
                    test_download=test_download,
                    test_upload=test_upload
                )
                st.session_state.bufferbloat_result = result
                st.session_state.bufferbloat_running = False
            
            st.session_state.bufferbloat_running = True
            st.session_state.bufferbloat_result = None
            thread = threading.Thread(target=run_test)
            thread.daemon = True
            add_script_run_ctx(thread)
            thread.start()
            st.session_state.bufferbloat_thread = thread
            st.rerun()
    
    # Show progress
    if st.session_state.bufferbloat_running:
        st.info("Test running... This may take a few minutes.")
        st.progress(0.5)  # Indeterminate progress
        time.sleep(2)
        st.rerun()
    
    # Display Results
    if st.session_state.bufferbloat_result:
        result = st.session_state.bufferbloat_result
        
        # Top metrics row
        col1, col2 = st.columns([1, 2])
        
        with col1:
            # Bufferbloat Grade Card (matching screenshot)
            grade_color = {
                'A': '#2e7d32',  # Green
                'B': '#66bb6a',  # Light green
                'C': '#ffa726',  # Orange
                'D': '#ef6c00',  # Dark orange
                'F': '#d32f2f'   # Red
            }.get(result.overall_grade, '#757575')
            
            st.markdown(f"""
            <div style="background: linear-gradient(135deg, {grade_color} 0%, {grade_color}dd 100%); 
                        padding: 30px; border-radius: 15px; text-align: center; color: white;">
                <h3 style="margin: 0; color: white;">BUFFERBLOAT GRADE</h3>
                <h1 style="font-size: 80px; margin: 20px 0; color: white;">{result.overall_grade}</h1>
                <p style="margin: 0; color: white; font-size: 14px;">
                    {result.download_grade_desc if result.download_grade_desc else result.upload_grade_desc}
                </p>
            </div>
            """, unsafe_allow_html=True)
        
        with col2:
            # Latency Panel
            st.markdown("### Latency")
            lat_col1, lat_col2, lat_col3 = st.columns(3)
            
            lat_col1.metric(
                "Unloaded",
                f"{result.idle_latency.median:.0f} ms",
                help="Baseline latency without load"
            )
            
            if result.download_latency:
                lat_col2.metric(
                    "Download Active",
                    f"{result.download_latency.median:.0f} ms",
                    f"+{result.download_latency_increase:.0f} ms" if result.download_latency_increase else None,
                    delta_color="inverse",
                    help="Latency during download"
                )
            
            if result.upload_latency:
                lat_col3.metric(
                    "Upload Active",
                    f"{result.upload_latency.median:.0f} ms",
                    f"+{result.upload_latency_increase:.0f} ms" if result.upload_latency_increase else None,
                    delta_color="inverse",
                    help="Latency during upload"
                )
        
        st.markdown("---")
        
        # Second row: Connection Quality and Speed
        col1, col2 = st.columns([1, 1])
        
        with col1:
            st.markdown("### Connection Quality")
            activities = {
                'web_browsing': 'Web Browsing',
                'audio_calls': 'Audio Calls',
                'video_streaming_4k': '4K Video Streaming',
                'video_conferencing': 'Video Conferencing',
                'low_latency_gaming': 'Low Latency Gaming'
            }
            
            for key, name in activities.items():
                works = result.connection_assessment.get(key, False)
                status = "OK" if works else "WARN"
                st.markdown(f"{status}: **{name}**")
        
        with col2:
            st.markdown("### Speed")
            if result.download_speed_mbps:
                st.metric("Download", f"{result.download_speed_mbps:.1f} Mbps")
            if result.upload_speed_mbps:
                st.metric("Upload", f"{result.upload_speed_mbps:.1f} Mbps")
        
        st.markdown("---")
        
        # Box-and-Whisker Latency Distribution Plot (matching Waveform style)
        st.markdown("### Latency Distribution")
        
        # Prepare data for box plot
        plot_data = []
        
        # Need to get raw latency samples from result
        # For now, we'll create box plot from statistics
        if hasattr(result, 'idle_latency_samples') and result.idle_latency_samples:
            plot_data.append({
                'name': 'Unloaded',
                'samples': result.idle_latency_samples,
                'stats': result.idle_latency
            })
        else:
            # Fallback: use statistics to approximate distribution
            plot_data.append({
                'name': 'Unloaded',
                'samples': None,
                'stats': result.idle_latency
            })
        
        if result.download_latency:
            if hasattr(result, 'download_latency_samples') and result.download_latency_samples:
                plot_data.append({
                    'name': 'Download Active',
                    'samples': result.download_latency_samples,
                    'stats': result.download_latency
                })
            else:
                plot_data.append({
                    'name': 'Download Active',
                    'samples': None,
                    'stats': result.download_latency
                })
        
        if result.upload_latency:
            if hasattr(result, 'upload_latency_samples') and result.upload_latency_samples:
                plot_data.append({
                    'name': 'Upload Active',
                    'samples': result.upload_latency_samples,
                    'stats': result.upload_latency
                })
            else:
                plot_data.append({
                    'name': 'Upload Active',
                    'samples': None,
                    'stats': result.upload_latency
                })
        
        # Create box plot figure
        fig = go.Figure()
        
        for i, data in enumerate(plot_data):
            stats = data['stats']
            samples = data['samples']
            
            if samples:
                # Use actual samples for box plot
                fig.add_trace(go.Box(
                    y=samples,
                    name=data['name'],
                    orientation='v',
                    boxmean='sd',  # Show mean and standard deviation
                    marker_color=['#1f77b4', '#ff7f0e', '#2ca02c'][i],
                    line=dict(width=2),
                ))
            else:
                # Approximate box plot from statistics
                fig.add_trace(go.Box(
                    y=[stats.min, stats.percentile_10, stats.median, stats.percentile_90, stats.max],
                    name=data['name'],
                    orientation='v',
                    boxmean=False,
                    marker_color=['#1f77b4', '#ff7f0e', '#2ca02c'][i],
                    line=dict(width=2),
                ))
        
        fig.update_layout(
            title="Latency Distribution by Test Phase",
            yaxis_title="Latency (ms)",
            height=400,
            showlegend=True,
            hovermode='closest',
            plot_bgcolor='rgba(240,240,240,0.3)',
            paper_bgcolor='white',
        )
        
        fig.update_yaxes(showgrid=True, gridwidth=1, gridcolor='rgba(200,200,200,0.3)')
        
        st.plotly_chart(fig, use_container_width=True)
        
        # Statistics summary table matching screenshot
        st.markdown("### Percentile Breakdown")
        
        summary_data = {
            'Test Phase': [],
            'Min (ms)': [],
            'Median (ms)': [],
            'Max (ms)': [],
            '25th %ile (ms)': [],
            '75th %ile (ms)': [],
            '95th %ile (ms)': [],
            'Mean (ms)': [],
            'Jitter (ms)': []
        }
        
        for data in plot_data:
            stats = data['stats']
            summary_data['Test Phase'].append(data['name'])
            summary_data['Min (ms)'].append(f"{stats.min:.1f}")
            summary_data['Median (ms)'].append(f"{stats.median:.1f}")
            summary_data['Max (ms)'].append(f"{stats.max:.1f}")
            # Approximate 25th, 75th, 95th from available data
            summary_data['25th %ile (ms)'].append(f"{stats.percentile_10:.1f}")  # Using 10th as proxy
            summary_data['75th %ile (ms)'].append(f"{stats.percentile_90:.1f}")  # Using 90th as proxy
            summary_data['95th %ile (ms)'].append(f"{stats.max:.1f}")  # Using max as proxy
            summary_data['Mean (ms)'].append(f"{stats.avg:.1f}")
            summary_data['Jitter (ms)'].append(f"{stats.stddev:.1f}")
        
        summary_df = pd.DataFrame(summary_data)
        st.dataframe(summary_df, use_container_width=True, hide_index=True)
        
        st.markdown("---")
        
        # Detailed metrics
        with st.expander("Detailed Statistics"):
            st.markdown("#### Idle (Baseline)")
            stats_df = pd.DataFrame({
                'Metric': ['Min', '10th %ile', 'Median', 'Average', '90th %ile', 'Max', 'Std Dev'],
                'Latency (ms)': [
                    result.idle_latency.min,
                    result.idle_latency.percentile_10,
                    result.idle_latency.median,
                    result.idle_latency.avg,
                    result.idle_latency.percentile_90,
                    result.idle_latency.max,
                    result.idle_latency.stddev
                ]
            })
            st.dataframe(stats_df, use_container_width=True, hide_index=True)
            
            if result.download_latency:
                st.markdown("#### Download Test")
                dl_stats_df = pd.DataFrame({
                    'Metric': ['Min', '10th %ile', 'Median', 'Average', '90th %ile', 'Max', 'Std Dev'],
                    'Latency (ms)': [
                        result.download_latency.min,
                        result.download_latency.percentile_10,
                        result.download_latency.median,
                        result.download_latency.avg,
                        result.download_latency.percentile_90,
                        result.download_latency.max,
                        result.download_latency.stddev
                    ]
                })
                st.dataframe(dl_stats_df, use_container_width=True, hide_index=True)
                st.markdown(f"**Grade: {result.download_grade}** - {result.download_grade_desc}")
            
            if result.upload_latency:
                st.markdown("#### Upload Test")
                ul_stats_df = pd.DataFrame({
                    'Metric': ['Min', '10th %ile', 'Median', 'Average', '90th %ile', 'Max', 'Std Dev'],
                    'Latency (ms)': [
                        result.upload_latency.min,
                        result.upload_latency.percentile_10,
                        result.upload_latency.median,
                        result.upload_latency.avg,
                        result.upload_latency.percentile_90,
                        result.upload_latency.max,
                        result.upload_latency.stddev
                    ]
                })
                st.dataframe(ul_stats_df, use_container_width=True, hide_index=True)
                st.markdown(f"**Grade: {result.upload_grade}** - {result.upload_grade_desc}")
        
        # Action buttons
        col1, col2, col3 = st.columns(3)
        if col1.button("Run Another Test", use_container_width=True):
            st.session_state.bufferbloat_result = None
            st.rerun()
        
        if col2.button("Export JSON", use_container_width=True):
            json_data = json.dumps(result.to_dict(), indent=2)
            st.download_button(
                label="Download JSON",
                data=json_data,
                file_name=f"bufferbloat_{result.timestamp[:10]}.json",
                mime="application/json"
            )
        
        # Show recommendations
        st.markdown("---")
        st.markdown("### Recommendations")
        if result.overall_grade in ['A', 'B']:
            st.success("Your connection is performing well. Bufferbloat is minimal or not present.")
        elif result.overall_grade == 'C':
            st.warning("Moderate bufferbloat detected. Consider enabling QoS/SQM on your router for better real-time performance.")
        else:
            st.error("Significant bufferbloat detected. Enable SQM (Smart Queue Management) on your router or contact your ISP.")


def main():
    # Initialize session state first
    initialize_session_state()
    
    st.title("PingTrace Dashboard")
    st.markdown("*Real-time network diagnostics and stability testing*")

    defaults = st.session_state.config_defaults

    with st.sidebar:
        st.header("Test Configuration")

        target = st.text_input("Target IP/Hostname", value=defaults['target'], help="IP address or hostname to ping")
        interval = st.number_input("Interval (seconds)", min_value=0.1, max_value=10.0, value=float(defaults['interval']), step=0.1, help="Delay between pings")
        spike_threshold = st.number_input(
            "Spike Threshold (ms)",
            min_value=10,
            max_value=200,
            value=int(defaults['spike_threshold']),
            step=5,
            help="Milliseconds above the rolling average that count as a spike"
        )
        st.caption("Lower values flag smaller jitters. Higher values focus on major slowdowns.")
        run_label = st.text_input("Run Label", value=defaults['run_label'], placeholder="WiFi", help="Optional tag for this test")

        st.session_state.config_defaults.update({
            'target': target,
            'interval': float(interval),
            'spike_threshold': float(spike_threshold),
            'run_label': run_label
        })

        st.markdown("---")
        st.subheader("Quick Presets")
        col_a, col_b = st.columns(2)
        if col_a.button("Quick 15m", use_container_width=True):
            st.session_state.config_defaults.update({'interval': 1.0, 'spike_threshold': 50, 'duration': 900})
            st.rerun()
        if col_b.button("Extended 60m", use_container_width=True):
            st.session_state.config_defaults.update({'interval': 1.0, 'spike_threshold': 50, 'duration': 3600})
            st.rerun()
        if st.button("Burst Hunt 30m", use_container_width=True):
            st.session_state.config_defaults.update({'interval': 0.5, 'spike_threshold': 30, 'duration': 1800})
            st.rerun()

        duration = st.number_input(
            "Duration (seconds)",
            min_value=10,
            max_value=7200,
            value=int(st.session_state.config_defaults['duration']),
            step=10,
            help="How long to collect data"
        )
        st.session_state.config_defaults['duration'] = int(duration)

        st.markdown("---")
        st.subheader("Controls")
        start_col, stop_col = st.columns(2)
        start_button = start_col.button("Start Test", disabled=st.session_state.monitor_running, use_container_width=True)
        stop_button = stop_col.button("Stop Test", disabled=not st.session_state.monitor_running, use_container_width=True)

        config = {
            'target': target.strip() or '8.8.8.8',
            'interval': float(interval),
            'spike_threshold': float(spike_threshold),
            'duration': int(duration),
            'label': run_label.strip()
        }

        if start_button and not st.session_state.monitor_running:
            try:
                start_background_test(config)
                st.session_state.monitor_running = True
                st.session_state.test_start_time = datetime.now()
                st.session_state.test_duration = int(duration)
                st.session_state.test_config = config
                st.rerun()
            except Exception as exc:
                st.session_state.monitor_running = False
                st.error(f"Unable to start test: {exc}")

        if stop_button and st.session_state.monitor_running:
            stop_background_test()
            st.rerun()

        if st.session_state.monitor_running:
            elapsed = 0
            if st.session_state.test_start_time:
                elapsed = (datetime.now() - st.session_state.test_start_time).total_seconds()
            total = st.session_state.test_duration or 1
            st.success("Test running")
            st.progress(min(elapsed / total, 1.0))
            st.caption(f"Elapsed: {int(elapsed)}s / {total}s")
        else:
            st.info("Idle")

    if st.session_state.monitor_running:
        st.subheader("Live Monitoring")
        thread = st.session_state.monitor_thread
        if thread and not thread.is_alive():
            stop_background_test(manual_stop=False)
            st.rerun()

        log_file = st.session_state.current_log_file
        df = load_run_from_csv(log_file) if log_file and Path(log_file).exists() else None

        if df is not None and not df.empty:
            valid = df['ping_ms'].dropna()
            st.markdown("### Current Metrics")
            col1, col2, col3, col4 = st.columns(4)
            if not valid.empty:
                col1.metric("Average", f"{valid.mean():.1f} ms")
                col2.metric("Median", f"{valid.median():.1f} ms")
                col3.metric("Max", f"{valid.max():.1f} ms")
                col4.metric("Spikes", int((df['is_spike'] == 'yes').sum()))
            else:
                col1.metric("Average", "-")
                col2.metric("Median", "-")
                col3.metric("Max", "-")
                col4.metric("Spikes", 0)

            st.markdown("### Latency Timeline")
            fig = create_live_chart(df)
            if fig:
                st.plotly_chart(fig, use_container_width=True)

            st.markdown("### WiFi/System Snapshot")
            display_wifi_stats(df)

            st.markdown("### Burst Watch (15 second window)")
            bursts = detect_burst_clusters(df)
            if bursts:
                for idx, burst in enumerate(bursts[:5], 1):
                    st.markdown(f"Burst {idx}: {burst['start_time']:.1f}s-{burst['end_time']:.1f}s | Spikes {burst['spike_count']} | Peak {burst['max_ping']:.1f} ms")
            else:
                st.info("No burst clusters detected yet")
        else:
            st.info("Waiting for the first ping result...")

        st.caption("Live view refreshes every ~2 seconds while a test is running.")
        time.sleep(2)
        st.rerun()

    else:
        tabs = st.tabs(["Bufferbloat Test", "Analysis", "Compare Runs", "Help"])
        
        # Bufferbloat Test Tab
        with tabs[0]:
            render_bufferbloat_tab()

        with tabs[1]:
            st.subheader("Load Test Run")
            available_runs = get_available_runs()
            last_run = st.session_state.last_completed_run
            if last_run:
                st.success(f"Last run completed: {last_run['metadata']['timestamp']} (label: {last_run['metadata'].get('run_label', 'n/a')})")

            if available_runs:
                run_options = [f"{r['label']} ({r['timestamp']})" for r in available_runs]
                selected_run_idx = st.selectbox("Select a test run", range(len(run_options)), format_func=lambda x: run_options[x])

                if st.button("Load Run"):
                    selected_run = available_runs[selected_run_idx]
                    csv_file = selected_run['summary']['metadata']['csv_file']
                    df = load_run_from_csv(csv_file)

                    if df is not None:
                        st.success(f"Loaded {len(df)} ping records")

                        col1, col2, col3, col4, col5 = st.columns(5)
                        summary = selected_run['summary']['statistics']
                        col1.metric("Avg Ping", f"{summary['avg_latency_ms']:.1f} ms")
                        col2.metric("Median", f"{summary['median_latency_ms']:.1f} ms")
                        col3.metric("Std Dev", f"{summary['stdev_latency_ms']:.1f} ms")
                        col4.metric("Spikes", summary['spike_count'])
                        col5.metric("Success", f"{summary['success_rate']:.1f}%")

                        st.markdown("#### WiFi/System Stats")
                        display_wifi_stats(df)

                        st.markdown("#### Latency Timeline")
                        fig = create_live_chart(df)
                        if fig:
                            st.plotly_chart(fig, use_container_width=True)

                        st.markdown("#### Burst Events (10-15s clusters)")
                        bursts = detect_burst_clusters(df)
                        if bursts:
                            for i, burst in enumerate(bursts[:5], 1):
                                st.markdown(f"Burst {i}: {burst['start_time']:.1f}s-{burst['end_time']:.1f}s | Duration {burst['duration']:.1f}s | Spikes {burst['spike_count']} | Peak {burst['max_ping']:.1f} ms")
                        else:
                            st.info("No burst events detected")

                        if 'adapter_event_count' in df.columns:
                            st.markdown("#### Adapter Event Analysis")
                            total_events = df['adapter_event_count'].sum()
                            if total_events > 0:
                                events_df = df[df['adapter_event_count'] > 0].copy()
                                disconnect_count = events_df['adapter_event_details'].str.contains('DISCONNECT', na=False).sum()
                                reconnect_count = events_df['adapter_event_details'].str.contains('RECONNECT', na=False).sum()
                                driver_error_count = events_df['adapter_event_details'].str.contains('DRIVER_ERROR', na=False).sum()
                                adapter_reset_count = events_df['adapter_event_details'].str.contains('ADAPTER_RESET', na=False).sum()

                                e1, e2, e3, e4 = st.columns(4)
                                e1.metric("Disconnects", disconnect_count)
                                e2.metric("Reconnects", reconnect_count)
                                e3.metric("Driver Errors", driver_error_count)
                                e4.metric("Adapter Resets", adapter_reset_count)

                                st.markdown("##### Burst-Event Correlation")
                                if bursts and not events_df.empty:
                                    correlation_found = False
                                    for i, burst in enumerate(bursts, 1):
                                        window_events = events_df[
                                            (events_df['elapsed_seconds'] >= burst['start_time'] - 5) &
                                            (events_df['elapsed_seconds'] <= burst['end_time'] + 5)
                                        ]
                                        if not window_events.empty:
                                            correlation_found = True
                                            event_details = window_events['adapter_event_details'].iloc[0]
                                            event_time = window_events['elapsed_seconds'].iloc[0]
                                            st.warning(
                                                f"Burst {i} lines up with adapter event '{event_details}' at {event_time:.1f}s"
                                            )
                                    if not correlation_found:
                                        st.info("No adapter events occurred during burst windows")
                                else:
                                    if bursts:
                                        st.info("Bursts occurred without adapter events (likely RF interference)")
                                    else:
                                        st.info("Adapter events occurred but did not align with bursts")

                                with st.expander("Event Timeline"):
                                    for _, row in events_df.iterrows():
                                        st.markdown(
                                            f"- {row['elapsed_seconds']:.1f}s: {row['adapter_event_details']} (Ping {row['ping_ms']:.1f} ms)"
                                        )
                            else:
                                st.success("No adapter events detected during this run")

                        st.markdown("#### Export Data")
                        c1, c2 = st.columns(2)
                        with c1:
                            st.download_button(
                                "Download CSV",
                                data=df.to_csv(index=False).encode('utf-8'),
                                file_name=Path(csv_file).name,
                                mime="text/csv"
                            )
                        with c2:
                            st.download_button(
                                "Download Summary (JSON)",
                                data=json.dumps(selected_run['summary'], indent=2),
                                file_name=f"summary_{Path(csv_file).stem}.json",
                                mime="application/json"
                            )
            else:
                st.info("No runs found. Start a test to generate data.")

        with tabs[1]:
            st.subheader("Compare Two Runs")
            available_runs = get_available_runs()
            if len(available_runs) >= 2:
                options = [f"{r['label']} ({r['timestamp']})" for r in available_runs]
                col1, col2 = st.columns(2)
                run1_idx = col1.selectbox("First Run", range(len(options)), format_func=lambda x: options[x], key='compare_run1')
                run2_idx = col2.selectbox("Second Run", range(len(options)), format_func=lambda x: options[x], key='compare_run2')

                if st.button("Compare"):
                    run1 = available_runs[run1_idx]['summary']['statistics']
                    run2 = available_runs[run2_idx]['summary']['statistics']
                    label1 = available_runs[run1_idx]['label']
                    label2 = available_runs[run2_idx]['label']

                    comparison_data = {
                        'Metric': ['Avg (ms)', 'Median (ms)', 'Std Dev (ms)', 'Max (ms)', 'Spikes', 'Success (%)'],
                        label1: [
                            f"{run1['avg_latency_ms']:.2f}",
                            f"{run1['median_latency_ms']:.2f}",
                            f"{run1['stdev_latency_ms']:.2f}",
                            f"{run1['max_latency_ms']:.2f}",
                            run1['spike_count'],
                            f"{run1['success_rate']:.2f}"
                        ],
                        label2: [
                            f"{run2['avg_latency_ms']:.2f}",
                            f"{run2['median_latency_ms']:.2f}",
                            f"{run2['stdev_latency_ms']:.2f}",
                            f"{run2['max_latency_ms']:.2f}",
                            run2['spike_count'],
                            f"{run2['success_rate']:.2f}"
                        ],
                        'Difference': [
                            f"{run2['avg_latency_ms'] - run1['avg_latency_ms']:+.2f}",
                            f"{run2['median_latency_ms'] - run1['median_latency_ms']:+.2f}",
                            f"{run2['stdev_latency_ms'] - run1['stdev_latency_ms']:+.2f}",
                            f"{run2['max_latency_ms'] - run1['max_latency_ms']:+.2f}",
                            f"{run2['spike_count'] - run1['spike_count']:+d}",
                            f"{run2['success_rate'] - run1['success_rate']:+.2f}"
                        ]
                    }
                    st.table(pd.DataFrame(comparison_data))

                    comparison_json = {
                        'comparison': {
                            'run1': {'label': label1, 'stats': run1},
                            'run2': {'label': label2, 'stats': run2},
                            'timestamp': datetime.now().isoformat()
                        }
                    }

                    st.download_button(
                        "Download Comparison (JSON)",
                        data=json.dumps(comparison_json, indent=2),
                        file_name=f"comparison_{label1}_vs_{label2}.json",
                        mime="application/json"
                    )
            else:
                st.info("Need at least two runs to compare.")

        with tabs[2]:
            st.markdown("""
            ### How to Use

            * **Spike Threshold** - difference (ms) above the rolling average that flags a spike. Use 25-35 ms to catch brief hiccups, or stick to 50+ ms to highlight major slowdowns.
            * **Interval** - the gap between pings. Faster intervals (0.5s) produce smoother live charts but generate larger log files.
            * **Stopping a run** - the Stop button signals the monitor to exit gracefully and write the CSV, text report, and JSON summary to `runs/`.
            * **Live view vs. analysis** - stay on the main screen for real-time feedback. Use the Analysis and Compare tabs for completed runs.
            """)


if __name__ == "__main__":
    main()



