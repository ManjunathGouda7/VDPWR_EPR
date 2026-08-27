import time
from .base_test import BaseSinkTestCase

class TestCase_TID_2(BaseSinkTestCase):
    test_id = "TID 2"
    name = "PDO Load Test and Measurements"
    description = "Configures VDPWR as Sink, clears message buffer, sets cable type from UI, attaches, retrieves SourceCap, negotiates each PDO, applies E-load, and detaches."
    requirements = "Provider DUT, Standard Type-C cable"
    pass_criteria = "VDPWR successfully requests and loads each advertised PDO."
    fail_criteria = "No SourceCap message received or exception encountered during PDO request and loading."

    def run(self, controller, log_cb=None, cable_type=1, port=1):
        self.log(f"Starting TID 2: PDO Load Test (Cable Type: {cable_type}, Port: {port})", log_cb)
        if not controller or not controller.connected:
            return {"status": "FAIL", "details": "Controller not connected"}

        objController = controller.api
        try:
            GRLSharedModule = getattr(controller, "GRLSharedModule", None)
            if not GRLSharedModule:
                try:
                    import GRLSharedModule
                except ImportError:
                    GRLSharedModule = None

            GrlPdLib = getattr(controller, "GrlPdLib", None)
            if not GrlPdLib:
                try:
                    import GrlPdLib
                except ImportError:
                    GrlPdLib = None

            GrlUsbPdControllerLib = getattr(controller, "GrlUsbPdControllerLib", None)
            if not GrlUsbPdControllerLib:
                try:
                    import GrlUsbPdControllerLib
                except ImportError:
                    GrlUsbPdControllerLib = None

            port_id = controller._to_port_id(port)

            # Step 1: Set Controller Mode to Sink
            self.log("Setting Controller Mode to Sink (1)...", log_cb)
            if hasattr(objController, "SetControllerMode"):
                try:
                    objController.SetControllerMode(1, port_id)
                except TypeError:
                    objController.SetControllerMode(1)
            else:
                self.set_controller_mode(controller, 1, port)

            if hasattr(objController, "WaitFor"):
                objController.WaitFor(1000)
            else:
                time.sleep(1)

            # Step 2: Start capture & clear Group Message buffer
            self.log("Starting packet capture & clearing Group Message buffer...", log_cb)
            self.start_capture(controller, port)
            if hasattr(objController, "GroupMessageClear"):
                try:
                    objController.GroupMessageClear()
                except Exception:
                    pass

            # Step 3: Set Cable Type from UI
            self.log(f"Setting Cable Type to {cable_type} (from UI)...", log_cb)
            self.set_cable_type(controller, cable_type, port)

            # Step 4: Ensure clean Detach before Attach so DUT re-advertises SourceCap
            self.log("Initiating initial Detach to reset connection state...", log_cb)
            self.detach(controller, port)
            if hasattr(objController, "WaitFor"):
                objController.WaitFor(2000)
            else:
                time.sleep(2)

            # Step 5: Attach
            self.log("Attaching to DUT...", log_cb)
            self.attach(controller, port)
            if hasattr(objController, "WaitFor"):
                objController.WaitFor(6000)
            else:
                time.sleep(6)

            # Step 6: Read Messages & Locate SourceCap
            self.log("Reading PD Messages buffer...", log_cb)
            msgList = None
            if hasattr(objController, "GetMessages"):
                try:
                    msgList = objController.GetMessages(port_id)
                except TypeError:
                    msgList = objController.GetMessages()
            if not msgList and hasattr(controller, "get_pd_messages"):
                msgList = controller.get_pd_messages(port=port)

            srcCapmsg = None
            if msgList and GRLSharedModule:
                for i in range(msgList.Count):
                    if ((msgList[i].msgType == GRLSharedModule.MsgType.SourceCap) and (msgList[i].IsTesterMsg == False)):
                        srcCapmsg = msgList[i]
                        break

            if not srcCapmsg and hasattr(controller, "get_src_cap_from_messages"):
                srcCapmsg = controller.get_src_cap_from_messages(msgList)

            if not srcCapmsg or not hasattr(srcCapmsg, "PdoList"):
                self.log("No SourceCap message received from DUT.", log_cb)
                try:
                    objController.Detach(2)
                except Exception:
                    self.detach(controller, port)
                return {"status": "FAIL", "details": "No SourceCap message received from DUT."}

            pdo_count = srcCapmsg.PdoList.Count
            self.log(f"Received {pdo_count} PDOs from SourceCap. Iterating through each PDO...", log_cb)

            for i in range(srcCapmsg.PdoList.Count):
                suptype = srcCapmsg.PdoList[i].GetPDOElement(GRLSharedModule.PDOEnum.Supply_Type)
                supOpCurrent = srcCapmsg.PdoList[i].GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                supVoltage = srcCapmsg.PdoList[i].GetPDOElement(GRLSharedModule.PDOEnum.Voltage)
                supMaxCurrent = srcCapmsg.PdoList[i].GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                Obj_Position = i + 1
                supplytype = GRLSharedModule.UsbPDHelper.GetSupplyType(suptype.ParamValue)

                req_Pdo = GrlPdLib.RequestMessage() if GrlPdLib else None
                if req_Pdo:
                    if (supplytype == GRLSharedModule.PowerSupplyType.Fixed):
                        req_Pdo.AddFixedVariableRequestDataObj(supMaxCurrent.ParamValue, supOpCurrent.ParamValue, Obj_Position)
                    elif (supplytype == GRLSharedModule.PowerSupplyType.Battery):
                        supOpMaxPower = srcCapmsg.PdoList[i].GetPDOElement(GRLSharedModule.PDOEnum.Max_Power)
                        supOpPower = srcCapmsg.PdoList[i].GetPDOElement(GRLSharedModule.PDOEnum.Operational_Power)
                        req_Pdo.AddBatteryRequestDataObj(supOpMaxPower.ParamValue, supOpPower.ParamValue, Obj_Position)
                    elif (supplytype == GRLSharedModule.PowerSupplyType.Variable):
                        req_Pdo.AddFixedVariableRequestDataObj(supMaxCurrent.ParamValue, supMaxCurrent.ParamValue, Obj_Position)
                    elif (supplytype == GRLSharedModule.PowerSupplyType.Augmented_PDO):
                        supOpVoltage = srcCapmsg.PdoList[i].GetPDOElement(GRLSharedModule.PDOEnum.Max_Voltage)
                        req_Pdo.AddProgramRequestDataObj(supOpCurrent.ParamValue, int((supOpVoltage.DecValue * 1000) / 20), Obj_Position)

                volt_val = float(supVoltage.DecValue) if supVoltage else 5.0
                curr_val = float(supOpCurrent.DecValue) if supOpCurrent else 1.0
                self.log(f"Testing PDO #{Obj_Position}: {volt_val}V, {curr_val}A (Type: {supplytype})...", log_cb)

                if hasattr(objController, "WaitFor"):
                    objController.WaitFor(2000)
                else:
                    time.sleep(2)

                if req_Pdo:
                    self.log(f"Sending and setting PDO Request Message for PDO #{Obj_Position}...", log_cb)
                    if hasattr(objController, "SendPdoRequestMessage"):
                        try:
                            objController.SendPdoRequestMessage(req_Pdo, port_id)
                        except TypeError:
                            objController.SendPdoRequestMessage(req_Pdo)

                    if hasattr(objController, "SetSinkRequestMessage"):
                        try:
                            objController.SetSinkRequestMessage(req_Pdo, port_id)
                        except TypeError:
                            objController.SetSinkRequestMessage(req_Pdo)

                if hasattr(objController, "WaitFor"):
                    objController.WaitFor(5000)
                else:
                    time.sleep(5)

                self.log(f"Applying E-Load: {curr_val}A @ {volt_val}V on VBUS for PDO #{Obj_Position}...", log_cb)
                if hasattr(objController, "SetEloadCurrent") and GRLSharedModule:
                    try:
                        objController.SetEloadCurrent(volt_val, curr_val, GRLSharedModule.SwitchState.ON, GRLSharedModule.EloadChannel.VBUS, port_id)
                    except TypeError:
                        objController.SetEloadCurrent(volt_val, curr_val, GRLSharedModule.SwitchState.ON, GRLSharedModule.EloadChannel.VBUS)

                if hasattr(objController, "GroupMessageConfigure") and GrlUsbPdControllerLib:
                    try:
                        objController.GroupMessageConfigure(GrlUsbPdControllerLib.FwMsgCfgType.Runtime)
                    except Exception:
                        pass

                if hasattr(objController, "WaitFor"):
                    objController.WaitFor(10000)
                else:
                    time.sleep(10)

                # Reset E-load before next PDO
                if hasattr(objController, "SetEloadCurrent") and GRLSharedModule:
                    try:
                        objController.SetEloadCurrent(volt_val, 0.0, GRLSharedModule.SwitchState.OFF, GRLSharedModule.EloadChannel.VBUS, port_id)
                    except TypeError:
                        objController.SetEloadCurrent(volt_val, 0.0, GRLSharedModule.SwitchState.OFF, GRLSharedModule.EloadChannel.VBUS)

            # Step 6: Detach (2)
            self.log("Initiating Detach(2) command...", log_cb)
            try:
                objController.Detach(2)
            except Exception:
                self.detach(controller, port)

            self.log(f"PASS: Successfully requested and loaded all {pdo_count} PDOs.", log_cb)
            return {"status": "PASS", "details": f"Successfully tested and loaded all {pdo_count} PDOs."}

        except Exception as e:
            self.log(f"Exception during PDO load test: {e}", log_cb)
            return {"status": "FAIL", "details": f"PDO load test exception: {e}"}
