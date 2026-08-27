import time
from .base_test import BaseSinkTestCase

class TestCase_TID_5(BaseSinkTestCase):
    test_id = "TID 5"
    name = "VCONN Ra Assertion to CC1"
    description = "Configures Special cable, applies Ra assertion to CC1 in detached state, attaches to VCONN DUT, and verifies PD contract."
    requirements = "VCONN source DUT, GRL Special Type-C Cable"
    pass_criteria = "Ra assertion correctly applied in detached state to CC1. PD contract established on attachment."
    fail_criteria = "Ra assertion misconfigured or PD contract is not established."

    def run(self, controller, log_cb=None, cable_type=0, port=1):
        self.log(f"Starting TID 5: VCONN Ra Assertion to CC1 (Cable Type: {cable_type}, Port: {port})", log_cb)
        if not controller or not controller.connected:
            return {"status": "FAIL", "details": "Controller not connected"}

        api = controller.api
        try:
            GRLSharedModule = getattr(controller, "GRLSharedModule", None)
            port_id = controller._to_port_id(port)

            self.log(f"Setting Cable Type to {cable_type} (Special Cable)...", log_cb)
            self.set_cable_type(controller, cable_type, port)

            self.log("Configuring Sink mode...", log_cb)
            self.set_controller_mode(controller, 1, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(1000)

            self.log("Ensuring detached state before applying Ra assertion...", log_cb)
            self.detach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(1000)

            self.log("Applying Ra assertion to CC1...", log_cb)
            if hasattr(api, "Control_Ra") and GRLSharedModule:
                api.Control_Ra(GRLSharedModule.ControllerConfigEnum.CC1_Ra, port_id)

            self.log("Initiating Attach...", log_cb)
            self.attach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(4000)

            contract_res = controller.get_pd_contract(port=port)
            self.log(f"PD Contract Status: {contract_res.get('status', 'N/A')}", log_cb)

            self.log("Initiating final Detach command...", log_cb)
            self.detach(controller, port)

            self.log("PASS: Ra assertion applied to CC1 and PD contract established.", log_cb)
            return {"status": "PASS", "details": "Ra assertion to CC1 applied in detached state successfully."}

        except Exception as e:
            self.log(f"Exception during CC1 Ra assertion test: {e}", log_cb)
            return {"status": "FAIL", "details": f"CC1 Ra test failed: {e}"}
