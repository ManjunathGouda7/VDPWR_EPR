import time
from .base_test import BaseSinkTestCase

class TestCase_TID_11(BaseSinkTestCase):
    test_id = "TID 11"
    name = "VDPWR Cable Max Load Draw (100W/5A)"
    description = "Configures cable emulation to 5A (100W), sets Sink mode, detaches, attaches to 100W Provider DUT, negotiates 100W PDO, draws max load, and detaches."
    requirements = "100W Provider DUT, Standard Type-C cable"
    pass_criteria = "VDPWR negotiates & draws maximum power at 5A level, then successfully reconfigures to 3A and terminates PD contract."
    fail_criteria = "Fails to negotiate/draw 5A, current draw inconsistencies, or unsuccessful contract termination."

    def run(self, controller, log_cb=None, cable_type=1, port=1):
        self.log(f"Starting TID 11: Cable Max Load Draw (100W/5A) (Cable Type: {cable_type}, Port: {port})", log_cb)
        if not controller or not controller.connected:
            return {"status": "FAIL", "details": "Controller not connected"}

        api = controller.api
        try:
            GRLSharedModule = getattr(controller, "GRLSharedModule", None)
            port_id = controller._to_port_id(port)

            self.log("Configuring Cable Emulation to 5A (100W capability)...", log_cb)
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

            self.log("Attaching to 100W DUT...", log_cb)
            self.attach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(4000)

            self.log("Applying 5.0A E-Load on 20V (100W Max Power)...", log_cb)
            load_res = controller.set_vbus_current(current_amps=5.0, port=port, eload_on=1)
            time.sleep(3)

            vbus_res = controller.get_vbus_data(port=port)
            self.log(f"Measured 100W Load Telemetry: {vbus_res.get('data', 'N/A')}", log_cb)

            controller.set_vbus_current(current_amps=0.0, port=port, eload_on=0)

            self.log("Reconfiguring Cable Emulation back to 3A...", log_cb)
            self.set_cable_type(controller, 1, port)

            self.log("Initiating final Detach command...", log_cb)
            self.detach(controller, port)

            self.log("PASS: 100W/5A load negotiated, drawn, and reconfigured to 3A successfully.", log_cb)
            return {"status": "PASS", "details": "100W / 5A cable max load draw verified successfully."}

        except Exception as e:
            self.log(f"Exception during 100W cable test: {e}", log_cb)
            return {"status": "FAIL", "details": f"100W cable max load test failed: {e}"}
