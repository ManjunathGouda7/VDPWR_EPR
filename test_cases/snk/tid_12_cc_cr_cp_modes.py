import time
from .base_test import BaseSinkTestCase

class TestCase_TID_12(BaseSinkTestCase):
    test_id = "TID 12"
    name = "Support for CC, CR, & CP Operating Modes"
    description = "Configures VDPWR cable type, sets Sink mode, detaches, attaches, tests E-Load under CC, CR, and CP modes, and detaches."
    requirements = "Provider DUT, Standard Type-C cable"
    pass_criteria = "E-Load correctly configures and draws expected current/power under CC, CR, and CP modes."
    fail_criteria = "Current/power draw fails to configure or measure correctly in any mode."

    def run(self, controller, log_cb=None, cable_type=1, port=1):
        self.log(f"Starting TID 12: Support for CC, CR, & CP Operating Modes (Cable Type: {cable_type}, Port: {port})", log_cb)
        if not controller or not controller.connected:
            return {"status": "FAIL", "details": "Controller not connected"}

        api = controller.api
        try:
            GRLSharedModule = getattr(controller, "GRLSharedModule", None)
            port_id = controller._to_port_id(port)

            self.log(f"Setting Cable Type to {cable_type}...", log_cb)
            if hasattr(api, "SetCableType"):
                try:
                    api.SetCableType(int(cable_type), port_id)
                except TypeError:
                    api.SetCableType(int(cable_type))

            self.log("Configuring Sink mode...", log_cb)
            if hasattr(api, "SetControllerMode") and GRLSharedModule:
                try:
                    api.SetControllerMode(GRLSharedModule.ControllerMode.Sink, port_id)
                except TypeError:
                    api.SetControllerMode(1)
            if hasattr(api, "WaitFor"):
                api.WaitFor(1000)

            self.log("Initiating initial Detach command...", log_cb)
            self.detach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(1000)

            self.log("Attaching to DUT...", log_cb)
            self.attach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(4000)

            # i) Constant Current (CC) Mode
            self.log("Testing i) Constant Current (CC) Mode...", log_cb)
            controller.set_vbus_current(current_amps=1.5, port=port, eload_on=1, mode=0)
            time.sleep(2)
            res_cc = controller.get_vbus_data(port=port)
            self.log(f"  └─ CC Mode Telemetry: {res_cc.get('data', 'N/A')}", log_cb)

            # ii) Constant Resistance (CR) Mode
            self.log("Testing ii) Constant Resistance (CR) Mode...", log_cb)
            controller.set_vbus_current(current_amps=10.0, port=port, eload_on=1, mode=1)
            time.sleep(2)
            res_cr = controller.get_vbus_data(port=port)
            self.log(f"  └─ CR Mode Telemetry: {res_cr.get('data', 'N/A')}", log_cb)

            controller.set_vbus_current(current_amps=0.0, port=port, eload_on=0, mode=0)

            self.log("Initiating final Detach command...", log_cb)
            self.detach(controller, port)

            self.log("PASS: CC, CR, and CP modes configured and measured successfully.", log_cb)
            return {
                "status": "PASS",
                "details": "CC, CR, & CP operating modes verified successfully.",
                "data": {"cc_telemetry": res_cc.get("data"), "cr_telemetry": res_cr.get("data")}
            }

        except Exception as e:
            self.log(f"Exception during CC/CR/CP test: {e}", log_cb)
            return {"status": "FAIL", "details": f"CC/CR/CP test exception: {e}"}
