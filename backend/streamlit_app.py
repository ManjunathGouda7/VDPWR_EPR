import json
import os
import sys
import time

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import streamlit as st

# Streamlit compatibility shims for Streamlit <= 0.84
if not hasattr(st, "columns") and hasattr(st, "beta_columns"):
    st.columns = st.beta_columns
if not hasattr(st, "container") and hasattr(st, "beta_container"):
    st.container = st.beta_container
if not hasattr(st, "expander") and hasattr(st, "beta_expander"):
    st.expander = st.beta_expander
if not hasattr(st, "rerun"):
    if hasattr(st, "experimental_rerun"):
        st.rerun = st.experimental_rerun
    else:
        st.rerun = lambda: None
if not hasattr(st, "metric"):
    def _safe_metric(label, value, delta=None, **kwargs):
        st.write(f"**{label}**: `{value}`" + (f" ({delta})" if delta else ""))
    st.metric = _safe_metric

if not hasattr(st, "_safe_button_installed"):
    _orig_button = st.button
    def _safe_button(label, *args, **kwargs):
        kwargs.pop("width", None)
        kwargs.pop("type", None)
        disabled = kwargs.pop("disabled", False)
        if disabled:
            return False
        return _orig_button(label, *args, **kwargs)
    st.button = _safe_button
    st._safe_button_installed = True

if not hasattr(st, "_safe_df_installed"):
    _orig_dataframe = st.dataframe
    def _safe_dataframe(*args, **kwargs):
        kwargs.pop("width", None)
        kwargs.pop("use_container_width", None)
        return _orig_dataframe(*args, **kwargs)
    st.dataframe = _safe_dataframe
    st._safe_df_installed = True

if not hasattr(st, "tabs"):
    class _DummyTab:
        def __init__(self, title):
            self.title = title
        def __enter__(self):
            st.markdown(f"### {self.title}")
            return self
        def __exit__(self, *args):
            st.markdown("---")

    def _safe_tabs(tab_list):
        return [_DummyTab(t) for t in tab_list]
    st.tabs = _safe_tabs


def get_project_root():
    return PROJECT_ROOT


def get_app_root():
    return get_project_root()


def get_reports_dir(section="snk"):
    return os.path.join(get_app_root(), "reports", section)


def add_log(msg):
    if not isinstance(msg, str):
        msg = str(msg)
    timestamp = time.strftime("%H:%M:%S")
    st.session_state.logs.append(f"[{timestamp}] {msg}")
    st.session_state.logs = st.session_state.logs[-200:]


def get_hw_controller(ip):
    try:
        try:
            from backend.controller_backend import HWController
        except ModuleNotFoundError:
            from controller_backend import HWController

        return HWController(ip=ip), None
    except Exception as e:
        err_msg = str(e)
        return None, err_msg


def main():
    st.set_page_config(
        page_title="GRL V-DPWR Hardware Controller",
        page_icon="⚡",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.markdown(
        """
        <style>
            .stApp {
                background-color: #0E1117;
                font-family: 'Segoe UI', Inter, sans-serif;
            }
            .header-card {
                background: linear-gradient(135deg, #1E2640 0%, #0F172A 100%);
                padding: 24px;
                border-radius: 12px;
                border: 1px solid #1E293B;
                margin-bottom: 24px;
                box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
            }
            .header-title {
                color: #38BDF8;
                font-size: 28px;
                font-weight: 700;
                margin: 0;
            }
            .header-subtitle {
                color: #94A3B8;
                font-size: 14px;
                margin-top: 4px;
            }
            .metric-card {
                background-color: #1E293B;
                padding: 16px;
                border-radius: 10px;
                border-left: 4px solid #38BDF8;
                margin-bottom: 12px;
            }
            .metric-title {
                color: #94A3B8;
                font-size: 12px;
                text-transform: uppercase;
                letter-spacing: 0.05em;
            }
            .metric-value {
                color: #F8FAFC;
                font-size: 24px;
                font-weight: 700;
            }
            .status-connected {
                background-color: #065F46;
                color: #34D399;
                padding: 4px 12px;
                border-radius: 20px;
                font-weight: 600;
                font-size: 13px;
                display: inline-block;
            }
            .status-disconnected {
                background-color: #7F1D1D;
                color: #FCA5A5;
                padding: 4px 12px;
                border-radius: 20px;
                font-weight: 600;
                font-size: 13px;
                display: inline-block;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )

    if "controller" not in st.session_state:
        st.session_state.controller = None
    if "is_connected" not in st.session_state:
        st.session_state.is_connected = False
    if "logs" not in st.session_state:
        st.session_state.logs = []
    if "last_vbus" not in st.session_state:
        st.session_state.last_vbus = "N/A"
    if "last_caps" not in st.session_state:
        st.session_state.last_caps = "N/A"

    with st.sidebar:
        st.image("https://img.icons8.com/color/96/usb-connector.png", width=64)
        st.title("V-DPWR Hardware")
        st.caption("GRL V-DPWR EPR API Controller")
        st.markdown("---")

        target_ip = st.text_input("Target IP Address", value="192.168.101.107")

        col_conn1, col_conn2 = st.columns(2)
        with col_conn1:
            if st.button("🔌 Connect", width="stretch", type="primary", disabled=st.session_state.is_connected):
                with st.spinner("Connecting to Hardware..."):
                    ctrl, err = get_hw_controller(target_ip)
                    if ctrl:
                        res = ctrl.initialize()
                        if res.get("success"):
                            st.session_state.controller = ctrl
                            st.session_state.is_connected = True
                            add_log(f"Successfully connected to hardware at {target_ip}!")
                            st.rerun()
                        else:
                            error_detail = res.get("error")
                            st.error(f"Connection Failed: {error_detail}")
                            add_log(f"Failed to connect: {error_detail}")
                    else:
                        st.error(f"DLL Load Error: {err}")
                        add_log(f"Failed to load HWController DLL: {err}")

        with col_conn2:
            if st.button("❌ Disconnect", width="stretch", disabled=not st.session_state.is_connected):
                if st.session_state.controller:
                    st.session_state.controller.disconnect()
                st.session_state.controller = None
                st.session_state.is_connected = False
                add_log("Disconnected from hardware controller.")
                st.rerun()

        st.markdown("### Connection Status")
        if st.session_state.is_connected:
            st.markdown('<span class="status-connected">● Connected</span>', unsafe_allow_html=True)
        else:
            st.markdown('<span class="status-disconnected">● Disconnected</span>', unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("### GRL API Location")
        try:
            from backend.controller_backend import PRIMARY_API_DIR
        except ModuleNotFoundError:
            from controller_backend import PRIMARY_API_DIR

        if os.path.exists(PRIMARY_API_DIR):
            st.success(f"GRL API Libraries: `{PRIMARY_API_DIR}`")
        else:
            st.error(f"API Libraries Not Found at `{PRIMARY_API_DIR}`!")

    st.markdown(
        """
        <div class="header-card">
            <div class="header-title">⚡ GRL V-DPWR Hardware Automation Studio</div>
            <div class="header-subtitle">Streamlit Web Interface for Interactive Hardware Control & Automated Test Sequence Runner</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_m1, col_m2, col_m3, col_m4 = st.columns(4)
    with col_m1:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">Controller IP</div>
                <div class="metric-value">{target_ip}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_m2:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">Status</div>
                <div class="metric-value">{'ONLINE' if st.session_state.is_connected else 'OFFLINE'}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_m3:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">VBUS Telemetry</div>
                <div class="metric-value">{st.session_state.last_vbus}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_m4:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-title">DUT Caps</div>
                <div class="metric-value">{st.session_state.last_caps[:15] if len(st.session_state.last_caps) > 15 else st.session_state.last_caps}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    tab_manual, tab_snk, tab_seq, tab_log = st.tabs([
        "🎛️ Manual Controls",
        "🧪 Sink Test Suite (TID 1 to TID 15)",
        "▶️ Automated Sequence Runner",
        "📜 Execution Console Log",
    ])

    with tab_manual:
        st.subheader("Hardware Quick Actions (Port 0)")
        col_a1, col_a2, col_a3, col_a4 = st.columns(4)

        with col_a1:
            if st.button("🟢 Soft Attach", width="stretch", disabled=not st.session_state.is_connected):
                res = st.session_state.controller.attach(port=0)
                add_log(f"Soft Attach Result: {res}")
                st.toast("Port 0 Attached!")

        with col_a2:
            if st.button("🔴 Detach", width="stretch", disabled=not st.session_state.is_connected):
                res = st.session_state.controller.detach(port=0)
                add_log(f"Detach Result: {res}")
                st.toast("Port 0 Detached!")

        with col_a3:
            if st.button("📊 Read VBUS Data", width="stretch", disabled=not st.session_state.is_connected):
                res = st.session_state.controller.get_vbus_data(port=0)
                val = res.get("data", res.get("error"))
                st.session_state.last_vbus = str(val)
                add_log(f"VBUS Data: {val}")
                st.rerun()

        with col_a4:
            if st.button("⚡ Query DUT Caps", width="stretch", disabled=not st.session_state.is_connected):
                res = st.session_state.controller.get_dut_capabilities(port=0)
                val = res.get("capabilities", res.get("error"))
                st.session_state.last_caps = str(val)
                add_log(f"DUT Caps: {val}")
                st.rerun()

        st.markdown("---")
        st.subheader("⚡ VBUS Current Load Control")
        col_l1, col_l2, col_l3 = st.columns([2, 1, 1])

        with col_l1:
            load_amps = st.slider("Target Load Current (Amperes)", min_value=0.0, max_value=5.0, value=1.5, step=0.1)

        with col_l2:
            st.write("")
            st.write("")
            if st.button("🔥 Apply Load", type="primary", width="stretch", disabled=not st.session_state.is_connected):
                res = st.session_state.controller.set_vbus_current(load_amps, port=0, eload_on=1)
                add_log(f"Applied {load_amps}A VBUS Load: {res}")
                st.success(f"Load {load_amps}A Applied")

        with col_l3:
            st.write("")
            st.write("")
            if st.button("🛑 Stop Load", width="stretch", disabled=not st.session_state.is_connected):
                res = st.session_state.controller.set_vbus_current(0.0, port=0, eload_on=0)
                add_log(f"Stopped VBUS Load: {res}")
                st.info("VBUS Load Stopped")

        st.markdown("---")
        st.subheader("🔄 Loopback Mode Controls")
        col_lb1, col_lb2, col_lb3 = st.columns(3)
        with col_lb1:
            if st.button("Start Loopback", width="stretch", disabled=not st.session_state.is_connected):
                res = st.session_state.controller.start_loopback(port=0)
                add_log(f"Start Loopback: {res}")
        with col_lb2:
            if st.button("Stop Loopback", width="stretch", disabled=not st.session_state.is_connected):
                res = st.session_state.controller.stop_loopback(port=0)
                add_log(f"Stop Loopback: {res}")
        with col_lb3:
            if st.button("Get Loopback Info", width="stretch", disabled=not st.session_state.is_connected):
                res = st.session_state.controller.get_loopback_info(port=0)
                add_log(f"Loopback Info: {res}")

    with tab_snk:
        st.subheader("🧪 VDPWR Sink Operations Test Suite (TID 1 to TID 12)")
        st.caption("Select connected cable, target port, and specific Sink test cases to execute.")

        from test_cases.snk.runner import get_all_tests, run_test, save_test_report

        all_tests = get_all_tests()
        test_options = {f"{t['test_id']} - {t['name']}": t["test_id"] for t in all_tests}

        col_cfg1, col_cfg2 = st.columns(2)
        with col_cfg1:
            cable_opt = st.selectbox(
                "🔌 Connected Cable Type:",
                options=["1 - Standard Type-C Cable", "0 - GRL Special Test Cable"],
                index=0,
            )
            selected_cable_type = 1 if "1 - " in cable_opt else 0
        with col_cfg2:
            port_opt = st.selectbox(
                "🎯 Target Controller Port:",
                options=["Port 1 (ONE)", "Port 2 (TWO)"],
                index=0,
            )
            selected_port = 1 if "Port 1" in port_opt else 2

        st.markdown("---")
        col_sel1, col_sel2 = st.columns([3, 1])
        with col_sel1:
            selected_labels = st.multiselect(
                "Select Test Cases to Execute:",
                options=list(test_options.keys()),
                default=list(test_options.keys())[:3],
            )
        with col_sel2:
            st.write("")
            st.write("")
            if st.button("Select All Tests"):
                selected_labels = list(test_options.keys())

        if selected_labels:
            st.markdown("### 📋 Selected Test Cases Details")
            for label in selected_labels:
                tid = test_options[label]
                t_meta = next(t for t in all_tests if t["test_id"] == tid)
                with st.expander(f"🔹 {t_meta['test_id']}: {t_meta['name']}"):
                    st.write(f"**Description**: {t_meta['description']}")
                    st.write(f"**Requirements**: `{t_meta['requirements']}`")
                    st.write(f"**Pass Criteria**: {t_meta['pass_criteria']}")
                    st.write(f"**Fail Criteria**: {t_meta['fail_criteria']}")

            if st.button("🚀 Run Selected Sink Test(s)", type="primary", disabled=not st.session_state.is_connected):
                st.session_state["sink_test_results"] = []
                progress_bar = st.progress(0)
                status_text = st.empty()

                for idx, label in enumerate(selected_labels):
                    tid = test_options[label]
                    t_meta = next(t for t in all_tests if t["test_id"] == tid)

                    status_text.markdown(f"⏳ **Running Test {idx+1}/{len(selected_labels)}**: `{t_meta['test_id']} - {t_meta['name']}`")
                    add_log(f"▶ Starting Test Case {t_meta['test_id']}: {t_meta['name']} (Cable: {selected_cable_type}, Port: {selected_port})")

                    result = run_test(
                        tid,
                        st.session_state.controller,
                        log_cb=add_log,
                        cable_type=selected_cable_type,
                        port=selected_port,
                    )
                    st.session_state["sink_test_results"].append(result)
                    progress_bar.progress((idx + 1) / len(selected_labels))
                    time.sleep(0.3)

                status_text.markdown("✅ **Sink Test Execution Completed!**")

        if "sink_test_results" in st.session_state and st.session_state["sink_test_results"]:
            st.markdown("---")
            st.markdown("### 📊 Test Execution Results & Actions Log")
            for res in st.session_state["sink_test_results"]:
                status_color = "green" if res.get("status") == "PASS" else "red"
                st.markdown(f"<div style='color:{status_color}; margin-bottom:6px;'>• {res.get('test_id', 'N/A')} — {res.get('status', 'UNKNOWN')}</div>", unsafe_allow_html=True)

    with tab_seq:
        st.subheader("JSON Test Sequence Execution")
        seq_file = st.file_uploader("Upload Test Sequence JSON", type=["json"])
        default_seq_path = os.path.join(get_project_root(), "sample_sequence.json")
        seq_data = None

        if seq_file:
            seq_data = json.load(seq_file)
        elif os.path.exists(default_seq_path):
            with open(default_seq_path, "r", encoding="utf-8") as f:
                seq_data = json.load(f)
            st.info("Loaded default sequence: `sample_sequence.json`")

        if seq_data:
            st.markdown(f"**Sequence Name**: `{seq_data.get('name')}`")
            st.markdown(f"**Description**: {seq_data.get('description')}")
            steps = seq_data.get("steps", [])
            st.dataframe(steps, width="stretch")

            if st.button("🚀 Execute Sequence", type="primary", disabled=not st.session_state.is_connected):
                with st.spinner("Executing sequence..."):
                    try:
                        from backend.cli_app import run_sequence
                    except ModuleNotFoundError:
                        from cli_app import run_sequence

                    run_sequence(st.session_state.controller, default_seq_path if not seq_file else "")

        st.markdown("---")
        st.subheader("⚡ Automated USB PD SourceCap & E-Load Sweep")
        st.caption("Automatically negotiates each PDO reported in SourceCap and applies E-Load current.")

        if st.button("🔥 Launch USB PD Capability & E-Load Sweep", type="primary", disabled=not st.session_state.is_connected):
            with st.spinner("Executing Automated USB PD & E-Load Sweep..."):
                res = st.session_state.controller.run_pd_pdo_sweep(port=1, log_callback=add_log)
                add_log(res)

    with tab_log:
        st.subheader("Real-time Console Output")
        col_c1, col_c2 = st.columns([4, 1])
        with col_c2:
            if st.button("Clear Logs"):
                st.session_state.logs = []
                st.rerun()

        log_str = "\n".join(st.session_state.logs[-100:])
        st.text_area("Log Console", value=log_str, height=350)


if __name__ == "__main__":
    main()
