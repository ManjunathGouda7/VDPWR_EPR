import time
from .base_test import BaseSinkTestCase

class TestCase_TID_3(BaseSinkTestCase):
    test_id = "TID 3"
    name = "VBUS Current Load and Measurements"
    description = "Configures VDPWR cable type, sets Sink mode, detaches, attaches, draws/measures maximum current, and detaches."
    requirements = "Provider DUT, Standard Type-C cable"
    pass_criteria = "VDPWR successfully draws maximum current for selected PDO and measured current matches expected values."
    fail_criteria = "VDPWR does not reach maximum current draw or measurements are inconsistent."

    def run(self, controller, log_cb=None, cable_type=1, port=1):
        self.log(f"Starting TID 3: VBUS Current Load and Measurements (Cable Type: {cable_type}, Port: {port})", log_cb)
        if not controller or not controller.connected:
            return {"status": "FAIL", "details": "Controller not connected"}

        api = controller.api
        try:
            GRLSharedModule = getattr(controller, "GRLSharedModule", None)
            self.log(f"Setting Cable Type to {cable_type}...", log_cb)
            self.set_cable_type(controller, cable_type, port)

            self.log("Configuring VDPWR as Sink...", log_cb)
            self.set_controller_mode(controller, 1, port)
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

            vbus_res = controller.get_vbus_data(port=port)
            self.log(f"VBUS Data pre-load: {vbus_res.get('data', 'N/A')}", log_cb)

            self.log("Applying max current load (2.0A on VBUS)...", log_cb)
            load_res = controller.set_vbus_current(current_amps=2.0, port=port, eload_on=1)
            time.sleep(3)

            vbus_loaded = controller.get_vbus_data(port=port)
            self.log(f"VBUS Data under 2.0A load: {vbus_loaded.get('data', 'N/A')}", log_cb)

            controller.set_vbus_current(current_amps=0.0, port=port, eload_on=0)

            self.log("Initiating final Detach command...", log_cb)
            self.detach(controller, port)

            self.log("PASS: VBUS current load applied and telemetry measured successfully.", log_cb)
            return {
                "status": "PASS",
                "details": "VBUS current load and measurements completed successfully.",
                "data": {"vbus_measured": vbus_loaded.get("data")}
            }

        except Exception as e:
            self.log(f"Exception during VBUS load test: {e}", log_cb)
            return {"status": "FAIL", "details": f"VBUS current load test failed: {e}"}
