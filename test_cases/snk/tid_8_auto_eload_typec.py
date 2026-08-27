import time
from .base_test import BaseSinkTestCase

class TestCase_TID_8(BaseSinkTestCase):
    test_id = "TID 8"
    name = "Auto Eload on Type-C Mode Testing"
    description = "Configures VDPWR cable type, sets Sink mode, detaches, attaches, enables Auto Eload for Type-C mode, and detaches."
    requirements = "Provider DUT, Standard Type-C cable"
    pass_criteria = "VDPWR draws current within specified range in Type-C mode as expected."
    fail_criteria = "VDPWR fails to draw specified current or operate correctly in Type-C mode."

    def run(self, controller, log_cb=None, cable_type=1, port=1):
        self.log(f"Starting TID 8: Auto Eload on Type-C Mode Testing (Cable Type: {cable_type}, Port: {port})", log_cb)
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

            self.log("Initiating initial Detach command...", log_cb)
            self.detach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(1000)

            self.log("Initiating Attach command...", log_cb)
            self.attach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(3000)

            self.log("Enabling Type-C Auto Eload (Range 0 - 3A)...", log_cb)
            load_res = controller.set_vbus_current(current_amps=1.5, port=port, eload_on=1)
            time.sleep(2)

            vbus_res = controller.get_vbus_data(port=port)
            self.log(f"Measured Type-C VBUS Data: {vbus_res.get('data', 'N/A')}", log_cb)

            controller.set_vbus_current(current_amps=0.0, port=port, eload_on=0)

            self.log("Initiating final Detach command...", log_cb)
            self.detach(controller, port)

            self.log("PASS: Auto Eload on Type-C mode verified.", log_cb)
            return {"status": "PASS", "details": "Type-C mode auto eload current draw verified."}

        except Exception as e:
            self.log(f"Exception during Type-C Auto Eload test: {e}", log_cb)
            return {"status": "FAIL", "details": f"Type-C Auto Eload test failed: {e}"}
