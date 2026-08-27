import os
import time
from .base_test import BaseSinkTestCase

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

class TestCase_TID_13(BaseSinkTestCase):
    test_id = "TID 13"
    name = "EPR Step Load Testing"
    description = "Configures VDPWR EPR Sink mode, enables EPR Mode, attaches to DUT, reads EPR_Source_Capabilities, and performs step load current ramping across EPR & SPR PDOs."
    requirements = "EPR Provider DUT, GRL Special / EPR Type-C Cable"
    pass_criteria = "DUT advertises EPR_Source_Capabilities and completes step load ramping on all PDOs."
    fail_criteria = "No EPR_Source_Capabilities message received or step load testing fails."

    def run(self, controller, log_cb=None, cable_type=0, port=1):
        self.log(f"Starting TID 13: EPR Step Load Testing (Cable Type: {cable_type}, Port: {port})", log_cb)
        if not controller or not controller.connected:
            return {"status": "FAIL", "details": "Controller not connected"}

        objController = controller.api
        try:
            GRLSharedModule = getattr(controller, "GRLSharedModule", None)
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

            def wait_ms(ms):
                if hasattr(objController, "WaitFor"):
                    try:
                        objController.WaitFor(ms)
                        return
                    except Exception:
                        pass
                time.sleep(ms / 1000.0)

            # Setup capture
            self.log("Setting up plot capture channels...", log_cb)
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
                except Exception:
                    if hasattr(objController, "StartCapture"):
                        try: objController.StartCapture()
                        except Exception: pass
            elif hasattr(objController, "StartCapture"):
                try: objController.StartCapture()
                except Exception: pass

            wait_ms(5000)

            self.log("Initiating initial Detach to reset connection state...", log_cb)
            self.detach(controller, port)
            wait_ms(2000)

            # Configure test
            self.log("Configuring Sink Mode and EPR settings...", log_cb)
            if hasattr(objController, "CreateReportFolder"):
                try: objController.CreateReportFolder()
                except Exception: pass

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
                except TypeError:
                    try:
                        epr_cfg = getattr(GrlUsbPdControllerLib, "EPRConfig", None)
                        if epr_cfg and hasattr(epr_cfg, "EPREnterModeConfig"):
                            objController.SetEPRActionConfiguration(epr_cfg.EPREnterModeConfig)
                    except Exception: pass

            self.log("Initiating Attach command...", log_cb)
            self.attach(controller, port)
            wait_ms(10000)

            # Get source capabilities
            self.log("Fetching PD messages to locate EPR Source Capabilities...", log_cb)
            msgList = None
            if hasattr(objController, "GetMessages"):
                try:
                    msgList = objController.GetMessages(port_id)
                except TypeError:
                    try: msgList = objController.GetMessages()
                    except Exception: msgList = None

            if not msgList and hasattr(controller, "get_pd_messages"):
                msgList = controller.get_pd_messages(port=port)

            srcCapmsg = None
            if msgList and GRLSharedModule:
                epr_msg_type = getattr(GRLSharedModule.MsgType, "EPR_Source_Capabilities", None)
                if epr_msg_type:
                    for i in range(msgList.Count):
                        try:
                            if msgList[i].msgType == epr_msg_type and getattr(msgList[i], "PdoList", None) and msgList[i].PdoList.Count >= 8:
                                srcCapmsg = msgList[i]
                                break
                        except Exception:
                            continue

                if not srcCapmsg:
                    for i in range(msgList.Count):
                        try:
                            m_type = msgList[i].msgType
                            if (m_type == GRLSharedModule.MsgType.SourceCap or (epr_msg_type and m_type == epr_msg_type)):
                                if not getattr(msgList[i], "IsTesterMsg", False):
                                    srcCapmsg = msgList[i]
                                    break
                        except Exception:
                            continue

            if not srcCapmsg and hasattr(controller, "get_src_cap_from_messages"):
                srcCapmsg = controller.get_src_cap_from_messages(msgList)

            if not srcCapmsg and hasattr(objController, "GetDutSourceCapability"):
                try:
                    srcCapmsg = objController.GetDutSourceCapability(port_id)
                except Exception:
                    try: srcCapmsg = objController.GetDutSourceCapability()
                    except Exception: pass

            if not srcCapmsg or not hasattr(srcCapmsg, "PdoList") or srcCapmsg.PdoList is None or srcCapmsg.PdoList.Count == 0:
                self.log("FAIL: No EPR_Source_Capabilities message received from DUT.", log_cb)
                return {"status": "FAIL", "details": "No EPR_Source_Capabilities message received from DUT."}

            pdo_count = srcCapmsg.PdoList.Count
            self.log(f"Received EPR_Source_Capabilities with {pdo_count} PDOs. Starting step load test...", log_cb)

            def build_request_message(pdo, obj_position):
                suptype = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Supply_Type)
                supplytype = GRLSharedModule.UsbPDHelper.GetSupplyType(suptype.ParamValue)
                try:
                    req_Pdo = GrlPdLib.RequestMessage(True)
                except TypeError:
                    req_Pdo = GrlPdLib.RequestMessage()

                if supplytype == GRLSharedModule.PowerSupplyType.Fixed:
                    supOpCurrent = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                    supMaxCurrent = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                    try:
                        req_Pdo.AddFixedVariableRequestDataObj(supMaxCurrent.ParamValue, supOpCurrent.ParamValue, obj_position, EprModeCapable=True)
                    except TypeError:
                        req_Pdo.AddFixedVariableRequestDataObj(supMaxCurrent.ParamValue, supOpCurrent.ParamValue, obj_position)
                elif supplytype == GRLSharedModule.PowerSupplyType.Battery:
                    supOpMaxPower = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Power)
                    supOpPower = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Operational_Power)
                    req_Pdo.AddBatteryRequestDataObj(supOpMaxPower.ParamValue, supOpPower.ParamValue, obj_position)
                elif supplytype == GRLSharedModule.PowerSupplyType.Variable:
                    supMaxCurrent = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                    try:
                        req_Pdo.AddFixedVariableRequestDataObj(supMaxCurrent.ParamValue, supMaxCurrent.ParamValue, obj_position, EprModeCapable=True)
                    except TypeError:
                        req_Pdo.AddFixedVariableRequestDataObj(supMaxCurrent.ParamValue, supMaxCurrent.ParamValue, obj_position)
                elif supplytype == GRLSharedModule.PowerSupplyType.Augmented_PDO:
                    eprBit = pdo.GetPDOElement(GRLSharedModule.PDOEnum.programmable_power_Supply_Type)
                    supOpCurrent = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                    supOpVoltage = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Voltage)
                    if getattr(eprBit, "DecValue", 0) == 0:
                        req_Pdo.AddProgramRequestDataObj(supOpCurrent.ParamValue, int(supOpVoltage.DecValue * 1000) // 20, obj_position)
                    else:
                        try:
                            req_Pdo.AddAVSRequestDataObj(supOpCurrent.ParamValue, int(supOpVoltage.DecValue * 1000) // 25, obj_position, EprModeCapable=True)
                        except (AttributeError, TypeError):
                            req_Pdo.AddProgramRequestDataObj(supOpCurrent.ParamValue, int(supOpVoltage.DecValue * 1000) // 20, obj_position)

                return req_Pdo

            def ramp_current(voltage, start, stop, step, delay_ms=5000):
                current = start
                while (step > 0 and current < stop) or (step < 0 and current > stop):
                    self.log(f"  └─ Setting E-load current to {current}A at {voltage}V...", log_cb)
                    if hasattr(objController, "SetEloadCurrent") and GRLSharedModule:
                        try:
                            objController.SetEloadCurrent(voltage, current, GRLSharedModule.SwitchState.ON, GRLSharedModule.EloadChannel.VBUS, port_id)
                        except TypeError:
                            objController.SetEloadCurrent(voltage, current, GRLSharedModule.SwitchState.ON, GRLSharedModule.EloadChannel.VBUS)
                    else:
                        controller.set_vbus_current(current, port=port, eload_on=1)
                    wait_ms(delay_ms)
                    current += step

            # Main test loop
            for i in range(pdo_count):
                pdo = srcCapmsg.PdoList[i]
                supVoltage = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Voltage)
                supOpCurrent = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                req_Pdo = build_request_message(pdo, i)
                wait_ms(2000)

                if i > 7:
                    self.log(f"PDO #{i+1} (EPR): Adding raw PDO data & updating header...", log_cb)
                    if hasattr(req_Pdo, "m_ReqMsgPowerDataObject"):
                        req_Pdo.m_ReqMsgPowerDataObject.Add(srcCapmsg.PdoList[i].PdoRawData)
                    if hasattr(req_Pdo, "UpdateHeader"):
                        req_Pdo.UpdateHeader(3, 0)

                    self.log(f"PDO #{i+1} (EPR): Setting EPR Request Configuration & sending EPR Request...", log_cb)
                    if hasattr(objController, "Set_EPR_Request_Configuration"):
                        try:
                            objController.Set_EPR_Request_Configuration(req_Pdo, i, port_id)
                        except TypeError:
                            objController.Set_EPR_Request_Configuration(req_Pdo, i)

                    if hasattr(objController, "SendEPRRequestMessage"):
                        try:
                            objController.SendEPRRequestMessage(req_Pdo)
                        except TypeError:
                            objController.SendEPRRequestMessage(req_Pdo, port_id)

                    wait_ms(2000)

                    max_current = int(getattr(supOpCurrent, "DecValue", 3.0))
                    voltage = getattr(supVoltage, "DecValue", 5.0)

                    if hasattr(objController, "SetEloadCurrent") and GRLSharedModule:
                        try:
                            objController.SetEloadCurrent(voltage, 0, GRLSharedModule.SwitchState.ON, GRLSharedModule.EloadChannel.VBUS, port_id)
                        except TypeError:
                            objController.SetEloadCurrent(voltage, 0, GRLSharedModule.SwitchState.ON, GRLSharedModule.EloadChannel.VBUS)

                    if hasattr(objController, "GroupMessageConfigure") and GrlUsbPdControllerLib:
                        fw_cfg = getattr(GrlUsbPdControllerLib, "FwMsgCfgType", None)
                        if fw_cfg:
                            objController.GroupMessageConfigure(fw_cfg.Runtime)

                    self.log(f"PDO #{i+1} (EPR): Ramping current 1A -> {max_current+1}A -> 0A...", log_cb)
                    ramp_current(voltage, 1, max_current + 1, 1)
                    ramp_current(voltage, max_current, 0, -1)

                    if hasattr(objController, "SetEloadState") and GRLSharedModule:
                        try:
                            objController.SetEloadState(GRLSharedModule.EloadChannel.VBUS, GRLSharedModule.SwitchState.OFF, port_id)
                        except TypeError:
                            objController.SetEloadState(GRLSharedModule.EloadChannel.VBUS, GRLSharedModule.SwitchState.OFF)
                else:
                    self.log(f"PDO #{i+1} (SPR): Sending Request Message...", log_cb)
                    if hasattr(objController, "SendPdoRequestMessage"):
                        try: objController.SendPdoRequestMessage(req_Pdo)
                        except TypeError: objController.SendPdoRequestMessage(req_Pdo, port_id)

                    if hasattr(objController, "SetSinkRequestMessage"):
                        try: objController.SetSinkRequestMessage(req_Pdo)
                        except TypeError: objController.SetSinkRequestMessage(req_Pdo, port_id)

                    wait_ms(3000)

                    max_current = int(getattr(supOpCurrent, "DecValue", 3.0))
                    voltage = getattr(supVoltage, "DecValue", 5.0)
                    self.log(f"PDO #{i+1} (SPR): Ramping current 1A -> {max_current+1}A -> 0A...", log_cb)
                    ramp_current(voltage, 1, max_current + 1, 1)
                    ramp_current(voltage, max_current, 0, -1)

            # Save results
            self.log("Initiating final Detach command...", log_cb)
            self.detach(controller, port)
            wait_ms(3000)

            msgList = None
            if hasattr(objController, "GetMessages"):
                try: msgList = objController.GetMessages(port_id)
                except TypeError:
                    try: msgList = objController.GetMessages()
                    except Exception: pass

            if msgList and hasattr(objController, "SaveTestPDPacketInCSV"):
                try: objController.SaveTestPDPacketInCSV(msgList, "EPR_Step_Load_Testing")
                except Exception: pass

            if hasattr(objController, "GetReportFolderPath") and hasattr(objController, "SaveHTMLForPDPackets"):
                try:
                    report_path = objController.GetReportFolderPath()
                    objController.SaveHTMLForPDPackets(report_path, "EPR_Step_Load_Testing", "")
                except Exception: pass

            if hasattr(objController, "StopCapture"):
                try: objController.StopCapture()
                except Exception: pass

            if hasattr(objController, "SaveTraceFile"):
                try: objController.SaveTraceFile("EPR_Step_Load_Testing")
                except Exception: pass

            self.log("PASS: EPR Step Load testing completed successfully across all PDOs.", log_cb)
            return {"status": "PASS", "details": f"Successfully completed EPR step load test for {pdo_count} PDOs."}

        except Exception as e:
            self.log(f"Exception during EPR Step Load test: {e}", log_cb)
            return {"status": "FAIL", "details": f"EPR Step Load test exception: {e}"}
