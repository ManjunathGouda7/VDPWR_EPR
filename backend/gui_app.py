import json
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

try:
    from backend.controller_backend import PRIMARY_API_DIR, HWController
except ModuleNotFoundError:
    from controller_backend import PRIMARY_API_DIR, HWController


class HardwareGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("GRL V-DPWR-EPR Hardware Sequence Controller")
        self.geometry("960x720")
        self.minsize(850, 600)

        self.colors = {
            "bg": "#1E1E2E",
            "card_bg": "#252538",
            "accent": "#89B4FA",
            "success": "#A6E3A1",
            "danger": "#F38BA8",
            "warning": "#F9E2AF",
            "text": "#CDD6F4",
            "subtext": "#BAC2DE",
            "entry_bg": "#313244",
        }

        self.configure(bg=self.colors["bg"])
        self.controller = None
        self.is_connected = False
        self.running_sequence = False
        self.sequence_data = None

        self._apply_styles()
        self._create_widgets()
        self.check_dll_status()

    def _apply_styles(self):
        self.style = ttk.Style()
        self.style.theme_use("clam")
        self.style.configure("TFrame", background=self.colors["bg"])
        self.style.configure("Card.TFrame", background=self.colors["card_bg"], relief="flat")
        self.style.configure("TLabel", background=self.colors["bg"], foreground=self.colors["text"], font=("Segoe UI", 10))
        self.style.configure("Card.TLabel", background=self.colors["card_bg"], foreground=self.colors["text"], font=("Segoe UI", 10))
        self.style.configure("Header.TLabel", background=self.colors["card_bg"], foreground=self.colors["accent"], font=("Segoe UI", 14, "bold"))
        self.style.configure("SubHeader.TLabel", background=self.colors["card_bg"], foreground=self.colors["subtext"], font=("Segoe UI", 10))
        self.style.configure("TButton", font=("Segoe UI", 9, "bold"), padding=6, background=self.colors["card_bg"], foreground=self.colors["text"])
        self.style.configure("Accent.TButton", background=self.colors["accent"], foreground="#11111B", font=("Segoe UI", 9, "bold"), padding=6)
        self.style.map("Accent.TButton", background=[("active", "#74C7EC")])
        self.style.configure("Success.TButton", background=self.colors["success"], foreground="#11111B", font=("Segoe UI", 9, "bold"), padding=6)
        self.style.configure("Danger.TButton", background=self.colors["danger"], foreground="#11111B", font=("Segoe UI", 9, "bold"), padding=6)
        self.style.configure("TProgressbar", thickness=15, troughcolor=self.colors["card_bg"], background=self.colors["accent"])
        self.style.configure("Treeview", background=self.colors["card_bg"], foreground=self.colors["text"], fieldbackground=self.colors["card_bg"], font=("Segoe UI", 9), rowheight=24)
        self.style.configure("Treeview.Heading", background=self.colors["entry_bg"], foreground=self.colors["accent"], font=("Segoe UI", 9, "bold"))

    def _create_widgets(self):
        main_container = ttk.Frame(self, padding=12)
        main_container.pack(fill=tk.BOTH, expand=True)

        header_card = ttk.Frame(main_container, style="Card.TFrame", padding=12)
        header_card.pack(fill=tk.X, pady=(0, 10))
        ttl = ttk.Label(header_card, text="⚡ GRL V-DPWR Hardware Sequence Controller", style="Header.TLabel")
        ttl.pack(side=tk.LEFT)
        self.dll_status_lbl = ttk.Label(header_card, text="Checking DLL...", style="SubHeader.TLabel")
        self.dll_status_lbl.pack(side=tk.RIGHT)

        conn_card = ttk.Frame(main_container, style="Card.TFrame", padding=10)
        conn_card.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(conn_card, text="Controller IP:", style="Card.TLabel").pack(side=tk.LEFT, padx=(0, 5))
        self.ip_entry = tk.Entry(conn_card, bg=self.colors["entry_bg"], fg=self.colors["text"], insertbackground=self.colors["text"], font=("Segoe UI", 10), width=16, relief="flat")
        self.ip_entry.insert(0, "192.168.101.107")
        self.ip_entry.pack(side=tk.LEFT, padx=(0, 10))
        self.btn_connect = ttk.Button(conn_card, text="Connect", style="Accent.TButton", command=self.on_connect)
        self.btn_connect.pack(side=tk.LEFT, padx=(0, 5))
        self.btn_disconnect = ttk.Button(conn_card, text="Disconnect", command=self.on_disconnect, state=tk.DISABLED)
        self.btn_disconnect.pack(side=tk.LEFT, padx=(0, 10))
        self.status_dot = tk.Canvas(conn_card, width=14, height=14, bg=self.colors["card_bg"], highlightthickness=0)
        self.status_dot_id = self.status_dot.create_oval(2, 2, 12, 12, fill=self.colors["danger"])
        self.status_dot.pack(side=tk.LEFT, padx=(0, 5))
        self.lbl_conn_state = ttk.Label(conn_card, text="Disconnected", style="Card.TLabel")
        self.lbl_conn_state.pack(side=tk.LEFT)

        middle_paned = ttk.Frame(main_container)
        middle_paned.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        manual_card = ttk.Frame(middle_paned, style="Card.TFrame", padding=12)
        manual_card.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        ttk.Label(manual_card, text="Manual Control", style="Header.TLabel").pack(anchor=tk.W, pady=(0, 8))
        ttk.Button(manual_card, text="Soft Attach (Port 0)", command=lambda: self.async_action("attach", port=0)).pack(fill=tk.X, pady=3)
        ttk.Button(manual_card, text="Detach (Port 0)", command=lambda: self.async_action("detach", port=0)).pack(fill=tk.X, pady=3)
        ttk.Button(manual_card, text="Get System Info", command=lambda: self.async_action("get_system_info", port=0)).pack(fill=tk.X, pady=3)
        ttk.Button(manual_card, text="Read DUT Caps", command=lambda: self.async_action("get_dut_capabilities", port=0)).pack(fill=tk.X, pady=3)
        ttk.Button(manual_card, text="Read VBUS Data", command=lambda: self.async_action("get_vbus_data", port=0)).pack(fill=tk.X, pady=3)
        ttk.Separator(manual_card, orient="horizontal").pack(fill=tk.X, pady=8)
        ttk.Label(manual_card, text="VBUS Load Current (A):", style="Card.TLabel").pack(anchor=tk.W)
        self.load_entry = tk.Entry(manual_card, bg=self.colors["entry_bg"], fg=self.colors["text"], insertbackground=self.colors["text"], font=("Segoe UI", 10), width=10, relief="flat")
        self.load_entry.insert(0, "1.5")
        self.load_entry.pack(anchor=tk.W, pady=(2, 6))
        ttk.Button(manual_card, text="Apply Load", style="Success.TButton", command=self.on_apply_load).pack(fill=tk.X, pady=2)
        ttk.Button(manual_card, text="Stop Load", style="Danger.TButton", command=self.on_stop_load).pack(fill=tk.X, pady=2)
        ttk.Separator(manual_card, orient="horizontal").pack(fill=tk.X, pady=8)
        ttk.Button(manual_card, text="Start Loopback", command=lambda: self.async_action("start_loopback", port=0)).pack(fill=tk.X, pady=2)
        ttk.Button(manual_card, text="Stop Loopback", command=lambda: self.async_action("stop_loopback", port=0)).pack(fill=tk.X, pady=2)

        seq_card = ttk.Frame(middle_paned, style="Card.TFrame", padding=12)
        seq_card.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        seq_top = ttk.Frame(seq_card, style="Card.TFrame")
        seq_top.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(seq_top, text="Automated Sequence Runner", style="Header.TLabel").pack(side=tk.LEFT)
        self.btn_load_seq = ttk.Button(seq_top, text="📁 Load JSON", command=self.on_load_sequence)
        self.btn_load_seq.pack(side=tk.RIGHT, padx=3)
        self.btn_run_seq = ttk.Button(seq_top, text="▶ Run Sequence", style="Accent.TButton", command=self.on_run_sequence, state=tk.DISABLED)
        self.btn_run_seq.pack(side=tk.RIGHT, padx=3)

        columns = ("step", "action", "description", "status")
        self.tree = ttk.Treeview(seq_card, columns=columns, show="headings", height=8)
        self.tree.heading("step", text="Step #")
        self.tree.heading("action", text="Action")
        self.tree.heading("description", text="Description")
        self.tree.heading("status", text="Status")
        self.tree.column("step", width=60, anchor=tk.CENTER)
        self.tree.column("action", width=130, anchor=tk.W)
        self.tree.column("description", width=320, anchor=tk.W)
        self.tree.column("status", width=100, anchor=tk.CENTER)
        self.tree.pack(fill=tk.BOTH, expand=True, pady=(0, 6))
        self.progress = ttk.Progressbar(seq_card, mode="determinate")
        self.progress.pack(fill=tk.X)

        console_card = ttk.Frame(main_container, style="Card.TFrame", padding=8)
        console_card.pack(fill=tk.BOTH, expand=True)
        console_top = ttk.Frame(console_card, style="Card.TFrame")
        console_top.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(console_top, text="Execution Console Log", style="Card.TLabel").pack(side=tk.LEFT)
        ttk.Button(console_top, text="Clear Log", command=self.clear_console).pack(side=tk.RIGHT)
        self.console = tk.Text(console_card, bg=self.colors["entry_bg"], fg=self.colors["text"], font=("Consolas", 9), height=6, relief="flat", wrap="word")
        self.console.pack(fill=tk.BOTH, expand=True)

    def check_dll_status(self):
        target_path = PRIMARY_API_DIR
        if os.path.exists(target_path):
            self.dll_status_lbl.config(text="GRL EPR API Loaded", foreground=self.colors["success"])
            self.log(f"GRL EPR API Libraries located at: {target_path}")
        else:
            self.dll_status_lbl.config(text="API Libraries Not Found!", foreground=self.colors["danger"])
            self.log(f"ERROR: GRL API Libraries not found at {target_path}.")

    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.console.insert(tk.END, f"[{timestamp}] {message}\n")
        self.console.see(tk.END)

    def clear_console(self):
        self.console.delete(1.0, tk.END)

    def on_connect(self):
        ip = self.ip_entry.get().strip()
        if not ip:
            messagebox.showerror("Error", "Please enter a valid Controller IP address.")
            return

        self.log(f"Connecting to hardware controller at {ip}...")
        self.btn_connect.config(state=tk.DISABLED)

        def connect_thread():
            try:
                self.controller = HWController(ip=ip)
                res = self.controller.initialize()
                self.after(0, lambda: self._handle_connect_result(res))
            except Exception as e:
                self.after(0, lambda: self._handle_connect_result({"success": False, "error": str(e)}))

        threading.Thread(target=connect_thread, daemon=True).start()

    def _handle_connect_result(self, res):
        if res.get("success"):
            self.is_connected = True
            self.lbl_conn_state.config(text="Connected", foreground=self.colors["success"])
            self.status_dot.itemconfig(self.status_dot_id, fill=self.colors["success"])
            self.btn_disconnect.config(state=tk.NORMAL)
            if self.sequence_data:
                self.btn_run_seq.config(state=tk.NORMAL)
            self.log(f"SUCCESS: Connected to controller! ({res.get('result')})")
        else:
            self.is_connected = False
            self.btn_connect.config(state=tk.NORMAL)
            self.lbl_conn_state.config(text="Connection Failed", foreground=self.colors["danger"])
            self.status_dot.itemconfig(self.status_dot_id, fill=self.colors["danger"])
            self.log(f"ERROR: Failed to connect: {res.get('error')}")

    def on_disconnect(self):
        if self.controller:
            res = self.controller.disconnect()
            self.log(f"Disconnected: {res}")
        self.is_connected = False
        self.btn_connect.config(state=tk.NORMAL)
        self.btn_disconnect.config(state=tk.DISABLED)
        self.btn_run_seq.config(state=tk.DISABLED)
        self.lbl_conn_state.config(text="Disconnected", foreground=self.colors["danger"])
        self.status_dot.itemconfig(self.status_dot_id, fill=self.colors["danger"])

    def async_action(self, action_name, **kwargs):
        if not self.is_connected or not self.controller:
            messagebox.showwarning("Warning", "Please connect to the controller first.")
            return

        self.log(f"Running action: '{action_name}' with params {kwargs}...")

        def worker():
            if hasattr(self.controller, action_name):
                method = getattr(self.controller, action_name)
                res = method(**kwargs)
                val = res.get("data") or res.get("info") or res.get("capabilities") or res.get("status") or res.get("result") or res.get("error")
                self.after(0, lambda: self.log(f"[{action_name}] -> {'SUCCESS' if res.get('success') else 'FAIL'}: {val}"))
            else:
                self.after(0, lambda: self.log(f"ERROR: Unknown method '{action_name}'"))

        threading.Thread(target=worker, daemon=True).start()

    def on_apply_load(self):
        try:
            amps = float(self.load_entry.get().strip())
            self.async_action("set_vbus_current", current_amps=amps, port=0, eload_on=1)
        except ValueError:
            messagebox.showerror("Error", "Please enter a valid numeric current value in Amperes.")

    def on_stop_load(self):
        self.async_action("set_vbus_current", current_amps=0.0, port=0, eload_on=0)

    def on_load_sequence(self):
        filepath = filedialog.askopenfilename(title="Select Sequence JSON File", filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")])
        if not filepath:
            return

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                self.sequence_data = json.load(f)

            for item in self.tree.get_children():
                self.tree.delete(item)

            steps = self.sequence_data.get("steps", [])
            for step in steps:
                self.tree.insert("", tk.END, values=(step.get("step"), step.get("action"), step.get("description"), "Pending"))

            self.log(f"Loaded sequence '{self.sequence_data.get('name')}' with {len(steps)} steps.")
            if self.is_connected:
                self.btn_run_seq.config(state=tk.NORMAL)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load sequence file: {e}")

    def on_run_sequence(self):
        if not self.sequence_data or self.running_sequence:
            return

        if not self.is_connected:
            messagebox.showwarning("Warning", "Please connect to the controller first.")
            return

        self.running_sequence = True
        self.btn_run_seq.config(state=tk.DISABLED)
        self.btn_load_seq.config(state=tk.DISABLED)
        steps = self.sequence_data.get("steps", [])
        self.progress["maximum"] = len(steps)
        self.progress["value"] = 0

        for item in self.tree.get_children():
            self.tree.set(item, "status", "Pending")

        def seq_worker():
            tree_items = self.tree.get_children()
            for idx, step in enumerate(steps):
                item_id = tree_items[idx]
                self.after(0, lambda i=item_id: self.tree.set(i, "status", "Running..."))
                action = step.get("action")
                params = step.get("params", {})
                desc = step.get("description", action)
                self.after(0, lambda d=desc, a=action: self.log(f"▶ Step {idx+1}: {d} [{a}]"))

                if action == "delay":
                    secs = params.get("seconds", 1)
                    time.sleep(secs)
                    success = True
                elif hasattr(self.controller, action):
                    method = getattr(self.controller, action)
                    res = method(**params)
                    success = res.get("success", False)
                    val = res.get("data") or res.get("info") or res.get("capabilities") or res.get("result") or res.get("error")
                    self.after(0, lambda v=val, s=success: self.log(f"   └─ {'OK' if s else 'FAIL'}: {v}"))
                else:
                    success = False
                    self.after(0, lambda a=action: self.log(f"   └─ Unknown action '{a}'"))

                status_str = "PASSED" if success else "FAILED"
                self.after(0, lambda i=item_id, s=status_str: self.tree.set(i, "status", s))
                self.after(0, lambda val=idx + 1: self.progress.configure(value=val))
                time.sleep(0.3)

            self.after(0, self._finish_sequence)

        threading.Thread(target=seq_worker, daemon=True).start()

    def _finish_sequence(self):
        self.running_sequence = False
        self.btn_run_seq.config(state=tk.NORMAL)
        self.btn_load_seq.config(state=tk.NORMAL)
        self.log("==========================================")
        self.log("Sequence Execution Finished.")
        self.log("==========================================")


def main():
    app = HardwareGUI()
    app.mainloop()


if __name__ == "__main__":
    main()
