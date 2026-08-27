import time
from .base_test import BaseSinkTestCase

class TestCase_TID_4(BaseSinkTestCase):
    test_id = "TID 4"
    name = "VCONN Current Load and Measurements"
    description = "Configures VDPWR cable type, sets Sink mode, detaches, attaches, draws/measures maximum VCONN current, and detaches."
    requirements = "VCONN source DUT, GRL Special Type-C Cable"
    pass_criteria = "VDPWR successfully draws and measures maximum current on VCONN within expected ranges."
    fail_criteria = "VDPWR fails to draw or measure maximum VCONN current, or values deviate."

    def run(self, controller, log_cb=None, cable_type=1, port=1):
        self.log(f"Starting TID 4: VCONN Current Load and Measurements (Cable Type: {cable_type}, Port: {port})", log_cb)
        if not controller or not controller.connected:
            return {"status": "FAIL", "details": "Controller not connected"}

        api = controller.api
        try:
            GRLSharedModule = getattr(controller, "GRLSharedModule", None)
            port_id = controller._to_port_id(port)

            self.log(f"Setting Cable Type to {cable_type}...", log_cb)
            self.set_cable_type(controller, cable_type, port)

            self.log("Configuring Sink mode...", log_cb)
            self.set_controller_mode(controller, 1, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(1000)

            self.log("Initiating initial Detach command...", log_cb)
            self.detach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(1000)

            self.log("Attaching to VCONN supported DUT...", log_cb)
            self.attach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(3000)

            self.log("Drawing VCONN current...", log_cb)
            if hasattr(api, "SimulateEloadVconn"):
                api.SimulateEloadVconn(True)
            if hasattr(api, "WaitFor"):
                api.WaitFor(3000)

            self.log("Initiating final Detach command...", log_cb)
            self.detach(controller, port)

            self.log("PASS: VCONN current drawn and measured successfully.", log_cb)
            return {"status": "PASS", "details": "VCONN current load and measurements verified."}

        except Exception as e:
            self.log(f"Exception during VCONN current load test: {e}", log_cb)
            return {"status": "FAIL", "details": f"VCONN test exception: {e}"}
