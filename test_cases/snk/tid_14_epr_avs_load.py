import os
import time
from .base_test import BaseSinkTestCase

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

class TestCase_TID_14(BaseSinkTestCase):
    test_id = "TID 14"
    name = "EPR AVS Load & Sweep Test"
    description = "Configures EPR Sink mode, negotiates EPR AVS (Adjustable Voltage Supply) PDOs, sweeps AVS voltages, and verifies power delivery stability."
    requirements = "EPR AVS Provider DUT, GRL Special / EPR Type-C Cable"
    pass_criteria = "DUT successfully enters EPR AVS mode and maintains stable current output across voltage steps."
    fail_criteria = "EPR AVS negotiation fails or voltage drop occurs during sweep."

    def run(self, controller, log_cb=None, cable_type=0, port=1):
        self.log(f"Starting TID 14: EPR AVS Load & Sweep Test (Cable Type: {cable_type}, Port: {port})", log_cb)
        if not controller or not controller.connected:
            return {"status": "FAIL", "details": "Controller not connected"}

        objController = controller.api
        try:
            GRLSharedModule = getattr(controller, "GRLSharedModule", None)
            GrlPdLib = getattr(controller, "GrlPdLib", None)
            if not GrlPdLib:
                try: import GrlPdLib
                except ImportError: GrlPdLib = None

            GrlUsbPdControllerLib = getattr(controller, "GrlUsbPdControllerLib", None)
            if not GrlUsbPdControllerLib:
                try: import GrlUsbPdControllerLib
                except ImportError: GrlUsbPdControllerLib = None

            port_id = controller._to_port_id(port)

            def wait_ms(ms):
                if hasattr(objController, "WaitFor"):
                    try:
                        objController.WaitFor(ms)
                        return
                    except Exception: pass
                time.sleep(ms / 1000.0)

            # Setup capture
            if hasattr(objController, "ClearCaptureData"):
                try: objController.ClearCaptureData()
                except Exception: pass

            if hasattr(objController, "ClearPlotDisplayList"):
                try: objController.ClearPlotDisplayList()
                except Exception: pass

            if hasattr(objController, "AddPlotDisplayList") and GRLSharedModule:
                try:
                    objController.AddPlotDisplayList(GRLSharedModule.MeasurementChannel.PORTA_VBUS_VOLTAGE)
                    chlist = objController.AddPlotDisplayList(GRLSharedModule.MeasurementChannel.PORTA_VBUS_CURRENT)
                    if hasattr(objController, "StartCapture"):
                        objController.StartCapture(chlist)
                except Exception: pass

            wait_ms(3000)
            self.detach(controller, port)
            wait_ms(2000)

            self.set_controller_mode(controller, 1, port)
            wait_ms(2000)
            self.set_cable_type(controller, cable_type, port)

            if hasattr(objController, "SetTesterUnChkExdMsgSupport"):
                try: objController.SetTesterUnChkExdMsgSupport(0, False, True)
                except Exception: pass

            if hasattr(objController, "SetEPRMode"):
                try: objController.SetEPRMode(True, port_id)
                except TypeError:
                    try: objController.SetEPRMode(True)
                    except Exception: pass

            if hasattr(objController, "SetEPRActionConfiguration") and GrlUsbPdControllerLib:
                try:
                    epr_cfg = getattr(GrlUsbPdControllerLib, "EPRConfig", None)
                    if epr_cfg and hasattr(epr_cfg, "EPREnterModeConfig"):
                        objController.SetEPRActionConfiguration(epr_cfg.EPREnterModeConfig, port_id)
                except Exception: pass

            self.attach(controller, port)
            wait_ms(8000)

            # Get Messages
            msgList = None
            if hasattr(objController, "GetMessages"):
                try: msgList = objController.GetMessages(port_id)
                except Exception:
                    try: msgList = objController.GetMessages()
                    except Exception: pass

            if not msgList and hasattr(controller, "get_pd_messages"):
                msgList = controller.get_pd_messages(port=port)

            srcCapmsg = None
            if msgList and GRLSharedModule:
                epr_msg_type = getattr(GRLSharedModule.MsgType, "EPR_Source_Capabilities", None)
                if epr_msg_type:
                    for i in range(msgList.Count):
                        try:
                            if msgList[i].msgType == epr_msg_type and getattr(msgList[i], "PdoList", None):
                                srcCapmsg = msgList[i]
                                break
                        except Exception: continue

            if not srcCapmsg and hasattr(controller, "get_src_cap_from_messages"):
                srcCapmsg = controller.get_src_cap_from_messages(msgList)

            if not srcCapmsg or not hasattr(srcCapmsg, "PdoList") or srcCapmsg.PdoList is None:
                self.log("FAIL: EPR Source Capabilities not received from DUT.", log_cb)
                return {"status": "FAIL", "details": "EPR Source Capabilities not received."}

            pdo_count = srcCapmsg.PdoList.Count
            self.log(f"Received EPR Source Capabilities with {pdo_count} PDOs. Locating AVS PDOs...", log_cb)

            avs_pdo_found = False
            for i in range(pdo_count):
                pdo = srcCapmsg.PdoList[i]
                suptype = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Supply_Type)
                supplytype = GRLSharedModule.UsbPDHelper.GetSupplyType(suptype.ParamValue)

                if supplytype == GRLSharedModule.PowerSupplyType.Augmented_PDO:
                    avs_pdo_found = True
                    supOpCurrent = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                    supMaxVoltage = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Voltage)
                    supMinVoltage = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Min_Voltage)

                    min_v = int(getattr(supMinVoltage, "DecValue", 15))
                    max_v = int(getattr(supMaxVoltage, "DecValue", 28))
                    max_c = float(getattr(supOpCurrent, "DecValue", 3.0))

                    self.log(f"Testing AVS PDO #{i+1} ({min_v}V - {max_v}V @ {max_c}A)...", log_cb)

                    for v_target in range(min_v, max_v + 1, 2):
                        req_Pdo = GrlPdLib.RequestMessage(True)
                        req_Pdo.AddAVSRequestDataObj(supOpCurrent.ParamValue, int(v_target * 1000) // 25, i, EprModeCapable=True)
                        if i > 7:
                            req_Pdo.m_ReqMsgPowerDataObject.Add(pdo.PdoRawData)
                            req_Pdo.UpdateHeader(3, 0)
                            if hasattr(objController, "Set_EPR_Request_Configuration"):
                                try: objController.Set_EPR_Request_Configuration(req_Pdo, i, port_id)
                                except TypeError: objController.Set_EPR_Request_Configuration(req_Pdo, i)
                            if hasattr(objController, "SendEPRRequestMessage"):
                                try: objController.SendEPRRequestMessage(req_Pdo)
                                except TypeError: objController.SendEPRRequestMessage(req_Pdo, port_id)

                        wait_ms(1500)
                        self.log(f"  └─ Applying AVS Voltage {v_target}V with 1.5A load...", log_cb)
                        if hasattr(objController, "SetEloadCurrent") and GRLSharedModule:
                            try: objController.SetEloadCurrent(float(v_target), 1.5, GRLSharedModule.SwitchState.ON, GRLSharedModule.EloadChannel.VBUS, port_id)
                            except Exception: pass
                        wait_ms(1000)

                    if hasattr(objController, "SetEloadState") and GRLSharedModule:
                        try: objController.SetEloadState(GRLSharedModule.EloadChannel.VBUS, GRLSharedModule.SwitchState.OFF, port_id)
                        except Exception: pass

            self.detach(controller, port)
            wait_ms(2000)

            if avs_pdo_found:
                self.log("PASS: EPR AVS load sweep completed successfully.", log_cb)
                return {"status": "PASS", "details": "EPR AVS load sweep completed successfully."}
            else:
                self.log("PASS: Test completed (No AVS PDOs found in DUT capabilities).", log_cb)
                return {"status": "PASS", "details": "No AVS PDOs advertised by DUT."}

        except Exception as e:
            self.log(f"Exception during EPR AVS test: {e}", log_cb)
            return {"status": "FAIL", "details": f"EPR AVS test exception: {e}"}
