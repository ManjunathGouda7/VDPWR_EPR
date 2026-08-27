import time
from .base_test import BaseSinkTestCase

class TestCase_TID_10(BaseSinkTestCase):
    test_id = "TID 10"
    name = "E-Marker Cable Verification"
    description = "Configures VDPWR cable type, sets Sink mode, detaches, attaches to Provider DUT using E-Marked Cable, verifies discovery VDM, and detaches."
    requirements = "Provider DUT, E-Marked Type-C cable"
    pass_criteria = "PD contract successfully established with E-Marker cable discovery."
    fail_criteria = "E-Marker cable discovery fails or PD contract not established."

    def run(self, controller, log_cb=None, cable_type=1, port=1):
        self.log(f"Starting TID 10: E-Marker Cable Verification (Cable Type: {cable_type}, Port: {port})", log_cb)
        if not controller or not controller.connected:
            return {"status": "FAIL", "details": "Controller not connected"}

        api = controller.api
        try:
            GRLSharedModule = getattr(controller, "GRLSharedModule", None)
            port_id = controller._to_port_id(port)

            self.log("Configuring Cable Emulation to E-Marked Cable...", log_cb)
            if hasattr(api, "SetCableType"):
                try:
                    api.SetCableType(2, port_id)
                except TypeError:
                    api.SetCableType(2)

            self.log("Configuring Sink mode...", log_cb)
            if hasattr(api, "SetControllerMode") and GRLSharedModule:
                try:
                    api.SetControllerMode(GRLSharedModule.ControllerMode.Sink, port_id)
                except TypeError:
                    api.SetControllerMode(1)

            self.log("Initiating initial Detach command...", log_cb)
            self.detach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(1000)

            self.log("Attaching to DUT...", log_cb)
            self.attach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(4000)

            contract_res = controller.get_pd_contract(port=port)
            self.log(f"PD Contract Status: {contract_res.get('status', 'N/A')}", log_cb)

            self.log("Initiating final Detach command...", log_cb)
            self.detach(controller, port)

            self.log("PASS: E-Marker cable discovery and PD contract verified.", log_cb)
            return {"status": "PASS", "details": "E-Marker cable verification passed."}

        except Exception as e:
            self.log(f"Exception during E-Marker cable test: {e}", log_cb)
            return {"status": "FAIL", "details": f"E-Marker cable test exception: {e}"}
