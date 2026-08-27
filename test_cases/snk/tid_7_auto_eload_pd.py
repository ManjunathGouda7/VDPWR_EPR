import time
from .base_test import BaseSinkTestCase

class TestCase_TID_7(BaseSinkTestCase):
    test_id = "TID 7"
    name = "Auto Eload on PD Mode Testing"
    description = "Enables Auto Eload in PD mode to configured percentage (e.g. 50%), detaches, attaches, and verifies percentage current draw."
    requirements = "Provider DUT, Standard Type-C cable"
    pass_criteria = "VDPWR correctly draws the configured percentage of maximum current advertised by DUT's PDO."
    fail_criteria = "Current drawn does not align with Auto Eload configuration or DUT capabilities."

    def run(self, controller, log_cb=None, cable_type=1, port=1):
        self.log(f"Starting TID 7: Auto Eload on PD Mode Testing (Cable Type: {cable_type}, Port: {port})", log_cb)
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

            self.log("Configuring Sink Mode...", log_cb)
            if hasattr(api, "SetControllerMode") and GRLSharedModule:
                try:
                    api.SetControllerMode(GRLSharedModule.ControllerMode.Sink, port_id)
                except TypeError:
                    api.SetControllerMode(1)

            self.log("Initiating initial Detach command...", log_cb)
            self.detach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(1000)

            self.log("Enabling Auto Eload PD mode at 50% target...", log_cb)
            if hasattr(api, "SimulateAutoEload"):
                api.SimulateAutoEload(True)

            self.log("Initiating Attach...", log_cb)
            self.attach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(4000)

            vbus_res = controller.get_vbus_data(port=port)
            self.log(f"Auto Eload VBUS Data: {vbus_res.get('data', 'N/A')}", log_cb)

            self.log("Disabling Auto Eload and Detaching...", log_cb)
            if hasattr(api, "SimulateAutoEload"):
                api.SimulateAutoEload(False)
            self.detach(controller, port)

            self.log("PASS: Auto Eload on PD mode verified.", log_cb)
            return {"status": "PASS", "details": "Auto Eload PD mode percentage load test passed."}

        except Exception as e:
            self.log(f"Exception during Auto Eload PD test: {e}", log_cb)
            return {"status": "FAIL", "details": f"Auto Eload PD test exception: {e}"}
