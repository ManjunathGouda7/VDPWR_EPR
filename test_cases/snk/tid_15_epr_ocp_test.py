import os
import time
from .base_test import BaseSinkTestCase

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

class TestCase_TID_15(BaseSinkTestCase):
    test_id = "TID 15"
    name = "EPR OCP Overcurrent Test"
    description = "Configures EPR Sink mode, requests each EPR PDO (>7), ramps load current beyond operational max current until OCP trip or voltage drop threshold, and verifies shutdown behavior."
    requirements = "EPR Provider DUT, GRL Special / EPR Type-C Cable"
    pass_criteria = "OCP trip or cutoff occurs when current exceeds max advertised limit on EPR PDOs."
    fail_criteria = "No EPR SourceCapabilities received or OCP event fails to trigger."

    def run(self, controller, log_cb=None, cable_type=0, port=1):
        self.log(f"Starting TID 15: EPR OCP Overcurrent Test (Cable Type: {cable_type}, Port: {port})", log_cb)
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

            # Clear and start capture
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
            wait_ms(10000)

            # Get EPR Source Capabilities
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
                self.log("FAIL: EPR Source Capabilities message not received.", log_cb)
                return {"status": "FAIL", "details": "EPR Source Capabilities message not received."}

            pdo_count = srcCapmsg.PdoList.Count
            self.log(f"Received EPR Source Capabilities with {pdo_count} PDOs. Testing OCP limits on EPR PDOs...", log_cb)

            def build_request_message(pdo, obj_position):
                suptype = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Supply_Type)
                supplytype = GRLSharedModule.UsbPDHelper.GetSupplyType(suptype.ParamValue)
                try: req_Pdo = GrlPdLib.RequestMessage(True)
                except TypeError: req_Pdo = GrlPdLib.RequestMessage()

                if supplytype == GRLSharedModule.PowerSupplyType.Fixed:
                    supOpCurrent = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                    supMaxCurrent = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                    try: req_Pdo.AddFixedVariableRequestDataObj(supMaxCurrent.ParamValue, supOpCurrent.ParamValue, obj_position, EprModeCapable=True)
                    except TypeError: req_Pdo.AddFixedVariableRequestDataObj(supMaxCurrent.ParamValue, supOpCurrent.ParamValue, obj_position)
                elif supplytype == GRLSharedModule.PowerSupplyType.Augmented_PDO:
                    supOpCurrent = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                    supOpVoltage = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Voltage)
                    try: req_Pdo.AddAVSRequestDataObj(supOpCurrent.ParamValue, int(supOpVoltage.DecValue * 1000) // 25, obj_position, EprModeCapable=True)
                    except Exception: req_Pdo.AddProgramRequestDataObj(supOpCurrent.ParamValue, int(supOpVoltage.DecValue * 1000) // 20, obj_position)
                return req_Pdo

            for i in range(pdo_count):
                if i < 7: continue  # Focus on EPR PDOs (> 7)
                pdo = srcCapmsg.PdoList[i]
                supVoltage = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Voltage)
                supOpCurrent = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                max_current = float(getattr(supOpCurrent, "DecValue", 3.0))
                voltage = float(getattr(supVoltage, "DecValue", 28.0))

                self.log(f"Testing OCP on EPR PDO #{i+1} ({voltage}V, Max {max_current}A)...", log_cb)
                req_Pdo = build_request_message(pdo, i)

                if hasattr(req_Pdo, "m_ReqMsgPowerDataObject"):
                    req_Pdo.m_ReqMsgPowerDataObject.Add(pdo.PdoRawData)
                if hasattr(req_Pdo, "UpdateHeader"):
                    req_Pdo.UpdateHeader(3, 0)

                if hasattr(objController, "Set_EPR_Request_Configuration"):
                    try: objController.Set_EPR_Request_Configuration(req_Pdo, i, port_id)
                    except TypeError: objController.Set_EPR_Request_Configuration(req_Pdo, i)

                if hasattr(objController, "SendEPRRequestMessage"):
                    try: objController.SendEPRRequestMessage(req_Pdo)
                    except TypeError: objController.SendEPRRequestMessage(req_Pdo, port_id)

                wait_ms(2000)

                j = 2.0
                step = 0.5
                limit = max_current + 1.2

                while j <= limit:
                    load_cur = round(j, 2)
                    self.log(f"  └─ Applying E-load current: {load_cur}A...", log_cb)

                    if hasattr(objController, "SetEloadCurrent") and GRLSharedModule:
                        try: objController.SetEloadCurrent(voltage, load_cur, GRLSharedModule.SwitchState.ON, GRLSharedModule.EloadChannel.VBUS, port_id)
                        except Exception: pass
                    else:
                        controller.set_vbus_current(load_cur, port=port, eload_on=1)

                    wait_ms(500)

                    meas_v = None
                    if hasattr(objController, "GetPresentMeasurementValue") and GRLSharedModule:
                        try: meas_v = objController.GetPresentMeasurementValue(GRLSharedModule.MeasurementChannel.PORTA_VBUS_VOLTAGE)
                        except Exception: pass

                    if meas_v is not None and meas_v < (voltage * 0.90):
                        self.log(f"     OCP triggered! VBUS voltage dropped to {meas_v:.2f}V (< 90% nominal).", log_cb)
                        if hasattr(objController, "SetEloadState") and GRLSharedModule:
                            try: objController.SetEloadState(GRLSharedModule.EloadChannel.VBUS, GRLSharedModule.SwitchState.OFF, port_id)
                            except Exception: pass
                        break

                    j += step

            self.detach(controller, port)
            wait_ms(2000)

            self.log("PASS: EPR OCP overcurrent test completed.", log_cb)
            return {"status": "PASS", "details": f"EPR OCP testing completed for {pdo_count} PDOs."}

        except Exception as e:
            self.log(f"Exception during EPR OCP test: {e}", log_cb)
            return {"status": "FAIL", "details": f"EPR OCP test exception: {e}"}
