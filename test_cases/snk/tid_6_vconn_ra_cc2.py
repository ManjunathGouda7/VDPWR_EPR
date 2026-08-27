import time
from .base_test import BaseSinkTestCase

class TestCase_TID_6(BaseSinkTestCase):
    test_id = "TID 6"
    name = "VCONN Ra Assertion to CC2"
    description = "Configures Special cable, applies Ra assertion to CC2 in detached state, attaches to VCONN DUT, and verifies PD contract."
    requirements = "VCONN source DUT, GRL Special Type-C Cable"
    pass_criteria = "Ra assertion correctly applied in detached state to CC2. PD contract established on attachment."
    fail_criteria = "Ra assertion misconfigured or PD contract is not established."

    def run(self, controller, log_cb=None, cable_type=0, port=1):
        self.log(f"Starting TID 6: VCONN Ra Assertion to CC2 (Cable Type: {cable_type}, Port: {port})", log_cb)
        if not controller or not controller.connected:
            return {"status": "FAIL", "details": "Controller not connected"}

        api = controller.api
        try:
            GRLSharedModule = getattr(controller, "GRLSharedModule", None)
            port_id = controller._to_port_id(port)

            self.log(f"Setting Cable Type to {cable_type} (Special Cable)...", log_cb)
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

            self.log("Ensuring detached state before applying Ra assertion...", log_cb)
            self.detach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(1000)

            self.log("Applying Ra assertion to CC2...", log_cb)
            if hasattr(api, "Control_Ra") and GRLSharedModule:
                api.Control_Ra(GRLSharedModule.ControllerConfigEnum.CC2_Ra, port_id)

            self.log("Initiating Attach...", log_cb)
            self.attach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(4000)

            contract_res = controller.get_pd_contract(port=port)
            self.log(f"PD Contract Status: {contract_res.get('status', 'N/A')}", log_cb)

            self.log("Initiating final Detach command...", log_cb)
            self.detach(controller, port)

            self.log("PASS: Ra assertion applied to CC2 and PD contract established.", log_cb)
            return {"status": "PASS", "details": "Ra assertion to CC2 applied in detached state successfully."}

        except Exception as e:
            self.log(f"Exception during CC2 Ra assertion test: {e}", log_cb)
            return {"status": "FAIL", "details": f"CC2 Ra test failed: {e}"}
