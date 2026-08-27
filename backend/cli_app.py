import argparse
import json
import os
import sys
import time

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

try:
    from backend.controller_backend import HWController
except ModuleNotFoundError:
    from controller_backend import HWController


def run_sequence(controller, sequence_file):
    if not os.path.exists(sequence_file):
        print(f"[ERROR] Sequence file '{sequence_file}' does not exist.")
        return

    with open(sequence_file, "r", encoding="utf-8") as f:
        seq_data = json.load(f)

    print(f"\n==================================================")
    print(f" Executing Sequence: {seq_data.get('name', 'Unnamed Sequence')}")
    print(f" Description: {seq_data.get('description', '')}")
    print(f" Target IP: {seq_data.get('target_ip', controller.ip)}")
    print(f" Total Steps: {len(seq_data.get('steps', []))}")
    print(f"==================================================\n")

    steps = seq_data.get("steps", [])
    for idx, step_info in enumerate(steps, 1):
        step_num = step_info.get("step", idx)
        action = step_info.get("action")
        params = step_info.get("params", {})
        desc = step_info.get("description", action)

        print(f" Step {step_num}/{len(steps)}: {desc} [{action}]")

        if action == "delay":
            secs = params.get("seconds", 1)
            time.sleep(secs)
            print(f"   |-- Delayed {secs}s")
            continue

        if hasattr(controller, action):
            method = getattr(controller, action)
            try:
                res = method(**params)
                if res.get("success"):
                    val = res.get("data") or res.get("info") or res.get("capabilities") or res.get("status") or res.get("result")
                    print(f"   |-- SUCCESS: {val}")
                else:
                    print(f"   |-- FAILED: {res.get('error')}")
            except Exception as e:
                print(f"   |-- ERROR: {e}")
        else:
            print(f"   |-- UNKNOWN ACTION: {action}")

        time.sleep(0.2)

    print(f"\n==================================================")
    print(f" Sequence Execution Completed.")
    print(f"==================================================\n")


def interactive_shell(controller):
    print("\n==================================================")
    print(" GRL V-DPWR Hardware CLI Interactive Shell")
    print(" Type 'help' for commands, 'exit' to quit.")
    print("==================================================\n")

    while True:
        try:
            cmd_str = input(f"V-DPWR ({controller.ip})> ").strip()
            if not cmd_str:
                continue

            parts = cmd_str.split()
            cmd = parts[0].lower()
            args = parts[1:]

            if cmd in ["exit", "quit"]:
                break
            elif cmd == "help":
                print("\nAvailable Commands:")
                print("  connect [IP]                     - Connect to hardware controller")
                print("  disconnect                       - Disconnect controller")
                print("  info [port]                      - Get system info")
                print("  attach [port]                    - Soft attach port (default 0)")
                print("  detach [port]                    - Detach port (default 0)")
                print("  vbus [port]                      - Get VBUS telemetry")
                print("  set-load <amps> [port]           - Set VBUS load current")
                print("  caps [port]                      - Read DUT Capabilities")
                print("  contract [port]                  - Read PD contract negotiation status")
                print("  loopback-start [port]            - Start loopback test")
                print("  loopback-stop [port]             - Stop loopback test")
                print("  run-seq <json_file>              - Execute JSON sequence")
                print("  exit                             - Exit interactive shell\n")
            elif cmd == "connect":
                ip = args[0] if args else controller.ip
                res = controller.initialize(ip)
                print("Result:", res)
            elif cmd == "disconnect":
                print("Result:", controller.disconnect())
            elif cmd == "info":
                port = int(args[0]) if args else 0
                print("Result:", controller.get_system_info(port))
            elif cmd == "attach":
                port = int(args[0]) if args else 0
                print("Result:", controller.attach(port))
            elif cmd == "detach":
                port = int(args[0]) if args else 0
                print("Result:", controller.detach(port))
            elif cmd == "vbus":
                port = int(args[0]) if args else 0
                print("Result:", controller.get_vbus_data(port))
            elif cmd == "set-load":
                if not args:
                    print("Usage: set-load <amps> [port]")
                    continue
                amps = float(args[0])
                port = int(args[1]) if len(args) > 1 else 0
                print("Result:", controller.set_vbus_current(amps, port=port, eload_on=1 if amps > 0 else 0))
            elif cmd == "caps":
                port = int(args[0]) if args else 0
                print("Result:", controller.get_dut_capabilities(port))
            elif cmd == "contract":
                port = int(args[0]) if args else 0
                print("Result:", controller.get_pd_contract(port))
            elif cmd == "loopback-start":
                port = int(args[0]) if args else 0
                print("Result:", controller.start_loopback(port))
            elif cmd == "loopback-stop":
                port = int(args[0]) if args else 0
                print("Result:", controller.stop_loopback(port))
            elif cmd == "run-seq":
                if not args:
                    print("Usage: run-seq <json_file>")
                    continue
                run_sequence(controller, args[0])
            else:
                print(f"Unknown command '{cmd}'. Type 'help' for available commands.")
        except KeyboardInterrupt:
            print("\nExiting shell...")
            break
        except Exception as e:
            print(f"Error executing command: {e}")


def main():
    parser = argparse.ArgumentParser(description="GRL V-DPWR Hardware CLI Controller")
    parser.add_argument("--ip", default="192.168.101.107", help="Target hardware controller IP address")

    subparsers = parser.add_subparsers(dest="command", help="Command to execute")
    subparsers.add_parser("connect", help="Connect to hardware unit")
    subparsers.add_parser("disconnect", help="Disconnect from hardware unit")

    attach_p = subparsers.add_parser("attach", help="Attach port")
    attach_p.add_argument("--port", type=int, default=0)

    detach_p = subparsers.add_parser("detach", help="Detach port")
    detach_p.add_argument("--port", type=int, default=0)

    vbus_p = subparsers.add_parser("vbus", help="Read VBUS data")
    vbus_p.add_argument("--port", type=int, default=0)

    load_p = subparsers.add_parser("set-load", help="Set VBUS load current")
    load_p.add_argument("--amps", type=float, required=True, help="Current in Amperes")
    load_p.add_argument("--port", type=int, default=0)

    seq_p = subparsers.add_parser("run-sequence", help="Run automated sequence from JSON file")
    seq_p.add_argument("file", help="Path to sequence JSON file")

    subparsers.add_parser("list-sink-tests", help="List all registered Sink TID 1.1 test cases")

    sink_t = subparsers.add_parser("run-sink-test", help="Execute specific Sink TID test case")
    sink_t.add_argument("test_id", help="Test ID to execute (e.g. 'TID 1', 'TID 2')")
    sink_t.add_argument("--cable", type=int, default=1, help="Cable type: 1 = Standard Type-C (default), 0 = GRL Special Cable")
    sink_t.add_argument("--port", type=int, default=1, help="Target port: 1 = Port 1 (default), 2 = Port 2")

    subparsers.add_parser("interactive", help="Start interactive CLI shell")

    api_p = subparsers.add_parser("api-call", help="Execute controller API method via JSON IPC")
    api_p.add_argument("--method", required=True, help="Method name to execute")
    api_p.add_argument("--kwargs", default="{}", help="JSON string of keyword arguments")

    args = parser.parse_args()

    if args.command == "api-call":
        controller = HWController(ip=args.ip)
        method_name = args.method
        try:
            kwargs = json.loads(args.kwargs)
        except Exception:
            kwargs = {}
        if hasattr(controller, method_name):
            method = getattr(controller, method_name)
            try:
                res = method(**kwargs)
                print(f"JSON_RESULT:{json.dumps(res)}")
            except Exception as e:
                print(f"JSON_RESULT:{json.dumps({'success': False, 'error': str(e)})}")
        else:
            print(f"JSON_RESULT:{json.dumps({'success': False, 'error': f'Method {method_name} not found'})}")
        return

    if args.command == "list-sink-tests":
        from test_cases.snk.runner import get_all_tests

        tests = get_all_tests()
        print("\nRegistered VDPWR Sink Test Cases (TID 1 to TID 12):")
        print("=" * 60)
        for t in tests:
            print(f"• [{t['test_id']}] {t['name']}")
            print(f"  Reqs: {t['requirements']}")
            print(f"  Pass: {t['pass_criteria']}\n")
        return

    controller = HWController(ip=args.ip)

    if args.command == "connect":
        print(controller.initialize())
    elif args.command == "disconnect":
        print(controller.disconnect())
    elif args.command == "attach":
        controller.initialize()
        print(controller.attach(args.port))
    elif args.command == "detach":
        controller.initialize()
        print(controller.detach(args.port))
    elif args.command == "vbus":
        controller.initialize()
        print(controller.get_vbus_data(args.port))
    elif args.command == "set-load":
        controller.initialize()
        print(controller.set_vbus_current(args.amps, port=args.port, eload_on=1 if args.amps > 0 else 0))
    elif args.command == "run-sequence":
        controller.initialize()
        run_sequence(controller, args.file)
    elif args.command == "run-sink-test":
        controller.initialize()
        from test_cases.snk.runner import run_test

        print(f"Executing Sink Test {args.test_id} (Cable Type: {args.cable}, Port: {args.port})...")
        res = run_test(args.test_id, controller, log_cb=print, cable_type=args.cable, port=args.port)
        print("\nResult:", res)
    elif args.command == "interactive" or not args.command:
        interactive_shell(controller)


if __name__ == "__main__":
    main()
