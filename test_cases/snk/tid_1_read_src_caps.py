import os
import time
from .base_test import BaseSinkTestCase

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


class TestCase_TID_1(BaseSinkTestCase):
    test_id = "TID 1"
    name = "Read Source Capabilities"
    description = "Configures VDPWR as sink, sets cable type, detaches, attaches, reads Source Capabilities from DUT, and detaches."
    requirements = "Provider DUT, Standard Type-C cable"
    pass_criteria = "DUT successfully advertises its Source Capabilities."
    fail_criteria = "Source Capabilities are not received from DUT."

    def run(self, controller, log_cb=None, cable_type=1, port=1):
        self.log(f"Starting TID 1: Read Source Capabilities (Cable Type: {cable_type}, Port: {port})", log_cb)
        if not controller or not controller.connected:
            return {"status": "FAIL", "details": "Controller not connected"}

        api = controller.api
        try:
            GRLSharedModule = getattr(controller, "GRLSharedModule", None)
            port_id = controller._to_port_id(port)

            # Step 1: Set Cable Type
            self.log(f"Setting Cable Type to {cable_type} (1=Standard Type-C, 0=GRL Special)...", log_cb)
            self.set_cable_type(controller, cable_type, port)

            # Step 2: Set Sink Mode
            self.log("Configuring VDPWR as Sink Mode...", log_cb)
            self.set_controller_mode(controller, 1, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(10000)

            # Step 3: Clear message buffer & start capture before attach
            self.log("Starting hardware capture & clearing PD message buffer...", log_cb)
            self.start_capture(controller, port)
            if hasattr(api, "GroupMessageClear"):
                api.GroupMessageClear()

            # Step 4: Initial Detach (clean state)
            self.log("Initiating initial Detach command...", log_cb)
            self.detach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(2000)

            # Step 5: Attach — DUT will send SourceCap within 100-200ms of connection
            self.log("Initiating Attach command...", log_cb)
            self.attach(controller, port)
            # Wait long enough to capture SourceCap advertisement (min 5s)
            if hasattr(api, "WaitFor"):
                api.WaitFor(8000)

            # Step 6: Read PD messages from buffer
            self.log("Reading PD message buffer...", log_cb)
            msg_list = controller.get_pd_messages(port=port)
            msg_count = msg_list.Count if msg_list is not None else 0
            self.log(f"Total PD messages captured: {msg_count}", log_cb)

            # Scan message list for DUT SourceCap message
            srcCapMsg = controller.get_src_cap_from_messages(msg_list)

            # Also try the dedicated GetDutSourceCapability method
            caps_res = controller.get_dut_capabilities(port=port)

            # Step 7: Final Detach
            self.log("Initiating final Detach command...", log_cb)
            self.detach(controller, port)
            if hasattr(api, "WaitFor"):
                api.WaitFor(1000)

            # Step 8: Evaluate result
            is_valid = (
                srcCapMsg is not None or
                (caps_res.get("success") and caps_res.get("pdo_count", 0) > 0)
            )

            if is_valid:
                parsed_pdos = caps_res.get("source_capabilities", [])
                if srcCapMsg:
                    formatted_caps_str = controller.format_source_caps_summary(srcCapMsg)
                    pdo_count = srcCapMsg.PdoList.Count if hasattr(srcCapMsg, "PdoList") else len(parsed_pdos)
                else:
                    formatted_caps_str = caps_res.get("summary_text", caps_res.get("capabilities", "Source Capabilities Received"))
                    pdo_count = caps_res.get("pdo_count", len(parsed_pdos))

                self.log(f"PASS: {formatted_caps_str}", log_cb)

                result = {
                    "status": "PASS",
                    "details": formatted_caps_str,
                    "data": {
                        "capabilities": formatted_caps_str,
                        "source_capabilities": parsed_pdos,
                        "pdo_count": pdo_count
                    }
                }
            else:
                self.log("FAIL: Source Capabilities not received from DUT", log_cb)
                result = {
                    "status": "FAIL",
                    "details": "Source Capabilities were not received from DUT."
                }

            # Step 9: Generate full report (CSV + HTML + trace + JSON) in timestamped folder
            self.log("Saving test artifacts (CSV, HTML, trace, JSON)...", log_cb)
            artifacts = controller.generate_test_report(
                test_id=self.test_id,
                test_name=self.name,
                section="snk",
                msg_list=msg_list,
                result={**result, "actions": self.actions},
                cable_type=cable_type,
                port=port,
                project_root=PROJECT_ROOT,
                log_cb=log_cb
            )
            result["artifacts"] = artifacts
            self.log(f"Reports saved to: {artifacts['report_dir']}", log_cb)

            return result

        except Exception as e:
            self.log(f"Exception during test: {e}", log_cb)
            return {"status": "FAIL", "details": f"Exception encountered: {e}"}
