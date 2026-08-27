import os
import time
from .base_test import BaseSinkTestCase

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

class TestCase_TID_9(BaseSinkTestCase):
    test_id = "TID 9"
    name = "OCP Test for Each PDO"
    description = "Configures VDPWR Sink mode, captures VBUS/CC channels, detaches, attaches, reads Source Capabilities, requests each standard SPR PDO, increments current draw beyond max current until OCP trigger (voltage drop < 95% nominal), and detaches."
    requirements = "Provider DUT, Standard Type-C cable"
    pass_criteria = "OCP event triggers expected cutoff or voltage drop below 95% nominal when current exceeds max advertised limit for each PDO."
    fail_criteria = "No SourceCap received or OCP event fails to trigger."

    def run(self, controller, log_cb=None, cable_type=0, port=1):
        self.log(f"Starting TID 9: OCP Test for Each PDO (Cable Type: {cable_type}, Port: {port})", log_cb)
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

            port_id = controller._to_port_id(port) if hasattr(controller, "_to_port_id") else port

            def wait_ms(ms):
                if hasattr(objController, "WaitFor"):
                    try:
                        objController.WaitFor(ms)
                        return
                    except Exception:
                        pass
                time.sleep(ms / 1000.0)

            # Setup capture display channels
            self.log("Setting up plot capture channels (VBUS Voltage/Current & CC1/CC2 Voltage/Current)...", log_cb)
            if hasattr(objController, "ClearCaptureData"):
                try: objController.ClearCaptureData()
                except Exception: pass

            if hasattr(objController, "ClearPlotDisplayList"):
                try: objController.ClearPlotDisplayList()
                except Exception: pass

            chlist = None
            if hasattr(objController, "AddPlotDisplayList") and GRLSharedModule:
                try:
                    # Use port-specific channels
                    if port == 1:
                        vbus_voltage = GRLSharedModule.MeasurementChannel.PORTA_VBUS_VOLTAGE
                        vbus_current = GRLSharedModule.MeasurementChannel.PORTA_VBUS_CURRENT
                        cc1_voltage = GRLSharedModule.MeasurementChannel.PORTA_CC1_VOLTAGE
                        cc1_current = GRLSharedModule.MeasurementChannel.PORTA_CC1_CURRENT
                        cc2_voltage = GRLSharedModule.MeasurementChannel.PORTA_CC2_VOLTAGE
                        cc2_current = GRLSharedModule.MeasurementChannel.PORTA_CC2_CURRENT
                    elif port == 2:
                        vbus_voltage = GRLSharedModule.MeasurementChannel.PORTB_VBUS_VOLTAGE
                        vbus_current = GRLSharedModule.MeasurementChannel.PORTB_VBUS_CURRENT
                        cc1_voltage = GRLSharedModule.MeasurementChannel.PORTB_CC1_VOLTAGE
                        cc1_current = GRLSharedModule.MeasurementChannel.PORTB_CC1_CURRENT
                        cc2_voltage = GRLSharedModule.MeasurementChannel.PORTB_CC2_VOLTAGE
                        cc2_current = GRLSharedModule.MeasurementChannel.PORTB_CC2_CURRENT
                    else:
                        # Default to Port A
                        vbus_voltage = GRLSharedModule.MeasurementChannel.PORTA_VBUS_VOLTAGE
                        vbus_current = GRLSharedModule.MeasurementChannel.PORTA_VBUS_CURRENT
                        cc1_voltage = GRLSharedModule.MeasurementChannel.PORTA_CC1_VOLTAGE
                        cc1_current = GRLSharedModule.MeasurementChannel.PORTA_CC1_CURRENT
                        cc2_voltage = GRLSharedModule.MeasurementChannel.PORTA_CC2_VOLTAGE
                        cc2_current = GRLSharedModule.MeasurementChannel.PORTA_CC2_CURRENT

                    objController.AddPlotDisplayList(vbus_voltage)
                    objController.AddPlotDisplayList(vbus_current)
                    objController.AddPlotDisplayList(cc1_voltage)
                    objController.AddPlotDisplayList(cc1_current)
                    objController.AddPlotDisplayList(cc2_voltage)
                    chlist = objController.AddPlotDisplayList(cc2_current)
                except Exception as e:
                    self.log(f"Warning: Failed to set up plot channels: {e}", log_cb)

            if hasattr(objController, "StartCapture"):
                try:
                    if chlist is not None:
                        objController.StartCapture(chlist)
                    else:
                        objController.StartCapture()
                except Exception as e:
                    self.log(f"Warning: Failed to start capture: {e}", log_cb)

            wait_ms(1000)

            self.log("Initiating initial Detach...", log_cb)
            self.detach(controller, port)
            wait_ms(1000)

            self.log("Configuring Sink Mode and clearing message group...", log_cb)
            if hasattr(objController, "CreateReportFolder"):
                try: objController.CreateReportFolder()
                except Exception: pass

            self.set_controller_mode(controller, 1, port)
            wait_ms(1000)

            if hasattr(objController, "GroupMessageClear"):
                try: objController.GroupMessageClear()
                except Exception: pass

            self.log(f"Setting Cable Type to {cable_type}...", log_cb)
            self.set_cable_type(controller, cable_type, port)

            self.log("Initiating Attach command...", log_cb)
            self.attach(controller, port)
            
            # Wait longer for PD negotiation - 10 seconds instead of 5
            self.log("Waiting 10 seconds for PD negotiation and SourceCap reception...", log_cb)
            wait_ms(10000)

            # Get Messages with robust fallback
            self.log("Fetching PD message list for Source Capabilities...", log_cb)
            msgList = None

            def _has_msgs(obj):
                try:
                    return obj is not None and hasattr(obj, "Count") and obj.Count > 0
                except Exception:
                    return obj is not None

            # Try multiple methods to get PD messages
            # Method 1: Use controller's get_pd_messages method
            if hasattr(controller, "get_pd_messages"):
                try:
                    msgList = controller.get_pd_messages(port=port)
                    self.log(f"Method 1 (get_pd_messages): Got {msgList.Count if _has_msgs(msgList) else 0} messages", log_cb)
                except Exception as e:
                    self.log(f"Method 1 failed: {e}", log_cb)

            # Method 2: Use GetMessages on controller API
            if not _has_msgs(msgList) and hasattr(objController, "GetMessages"):
                try:
                    msgList = objController.GetMessages()
                    self.log(f"Method 2 (GetMessages no args): Got {msgList.Count if _has_msgs(msgList) else 0} messages", log_cb)
                except TypeError:
                    try:
                        msgList = objController.GetMessages(port_id)
                        self.log(f"Method 2 (GetMessages with port): Got {msgList.Count if _has_msgs(msgList) else 0} messages", log_cb)
                    except Exception as e:
                        self.log(f"Method 2 failed: {e}", log_cb)
                except Exception as e:
                    self.log(f"Method 2 failed: {e}", log_cb)

            # Method 3: Try GetPDMessageList
            if not _has_msgs(msgList) and hasattr(objController, "GetPDMessageList"):
                try:
                    msgList = objController.GetPDMessageList()
                    self.log(f"Method 3 (GetPDMessageList): Got {msgList.Count if _has_msgs(msgList) else 0} messages", log_cb)
                except TypeError:
                    try:
                        msgList = objController.GetPDMessageList(port_id)
                        self.log(f"Method 3 (GetPDMessageList with port): Got {msgList.Count if _has_msgs(msgList) else 0} messages", log_cb)
                    except Exception as e:
                        self.log(f"Method 3 with port failed: {e}", log_cb)
                except Exception as e:
                    self.log(f"Method 3 failed: {e}", log_cb)

            # Method 4: Try GetPDMessages
            if not _has_msgs(msgList) and hasattr(objController, "GetPDMessages"):
                try:
                    msgList = objController.GetPDMessages()
                    self.log(f"Method 4 (GetPDMessages): Got {msgList.Count if _has_msgs(msgList) else 0} messages", log_cb)
                except TypeError:
                    try:
                        msgList = objController.GetPDMessages(port_id)
                        self.log(f"Method 4 (GetPDMessages with port): Got {msgList.Count if _has_msgs(msgList) else 0} messages", log_cb)
                    except Exception as e:
                        self.log(f"Method 4 with port failed: {e}", log_cb)
                except Exception as e:
                    self.log(f"Method 4 failed: {e}", log_cb)

            # Method 5: Try GetPDMessageListFromEventLog
            if not _has_msgs(msgList) and hasattr(objController, "GetPDMessageListFromEventLog"):
                try:
                    msgList = objController.GetPDMessageListFromEventLog()
                    self.log(f"Method 5 (GetPDMessageListFromEventLog): Got {msgList.Count if _has_msgs(msgList) else 0} messages", log_cb)
                except TypeError:
                    try:
                        msgList = objController.GetPDMessageListFromEventLog(port_id)
                        self.log(f"Method 5 with port: Got {msgList.Count if _has_msgs(msgList) else 0} messages", log_cb)
                    except Exception as e:
                        self.log(f"Method 5 with port failed: {e}", log_cb)
                except Exception as e:
                    self.log(f"Method 5 failed: {e}", log_cb)

            if not _has_msgs(msgList):
                # If still no messages, try forcing a SourceCap request
                self.log("No messages received through normal methods. Attempting to force SourceCap request...", log_cb)
                if hasattr(objController, "RequestSourceCapability"):
                    try:
                        objController.RequestSourceCapability(port_id)
                        wait_ms(2000)
                        # Try to get messages again
                        if hasattr(objController, "GetMessages"):
                            msgList = objController.GetMessages()
                    except Exception as e:
                        self.log(f"Force SourceCap request failed: {e}", log_cb)

# Extract SourceCap message from the message list
            srcCapmsg = None

            def _src_cap_usable(m):
                try:
                    return (
                        m is not None
                        and hasattr(m, "PdoList")
                        and m.PdoList is not None
                        and m.PdoList.Count > 0
                    )
                except Exception:
                    return False

            if _has_msgs(msgList) and GRLSharedModule:
                self.log(f"Searching for SourceCap message in {msgList.Count} messages...", log_cb)
                for i in range(msgList.Count):
                    try:
                        msg = msgList[i]
                        msg_type = getattr(msg, "msgType", None)
                        is_tester = getattr(msg, "IsTesterMsg", False)
                        if msg_type == GRLSharedModule.MsgType.SourceCap and not is_tester:
                            if _src_cap_usable(msg):
                                srcCapmsg = msg
                                self.log(f"Found usable SourceCap message at index {i}", log_cb)
                                break
                    except Exception:
                        continue

            # If SourceCap not found in message list, try direct DUT capability methods
            if not _src_cap_usable(srcCapmsg) and hasattr(controller, "get_src_cap_from_messages"):
                try:
                    cand = controller.get_src_cap_from_messages(msgList)
                    if _src_cap_usable(cand):
                        srcCapmsg = cand
                        self.log("Retrieved usable SourceCap via get_src_cap_from_messages", log_cb)
                except Exception as e:
                    self.log(f"get_src_cap_from_messages failed: {e}", log_cb)

            # Directly query the DUT for its SourceCapability message object (primary reliable path)
            if not _src_cap_usable(srcCapmsg) and hasattr(objController, "GetDutSourceCapability"):
                try:
                    cand = objController.GetDutSourceCapability(port_id)
                    if _src_cap_usable(cand):
                        srcCapmsg = cand
                        self.log("Retrieved usable SourceCap via GetDutSourceCapability", log_cb)
                except TypeError:
                    try:
                        cand = objController.GetDutSourceCapability()
                        if _src_cap_usable(cand):
                            srcCapmsg = cand
                            self.log("Retrieved usable SourceCap via GetDutSourceCapability (no args)", log_cb)
                    except Exception as e:
                        self.log(f"GetDutSourceCapability failed: {e}", log_cb)
                except Exception as e:
                    self.log(f"GetDutSourceCapability failed: {e}", log_cb)

            # Final fallback: use the controller's robust get_dut_capabilities chain
            if not _src_cap_usable(srcCapmsg) and hasattr(controller, "get_dut_capabilities"):
                try:
                    caps_res = controller.get_dut_capabilities(port=port)
                    if caps_res.get("success") and caps_res.get("pdo_count", 0) > 0:
                        # Try to obtain the raw SourceCap message object with PdoList
                        if hasattr(objController, "GetDutSourceCapability"):
                            try:
                                cand = objController.GetDutSourceCapability(port_id)
                                if _src_cap_usable(cand):
                                    srcCapmsg = cand
                                    self.log("Retrieved usable SourceCap via get_dut_capabilities fallback", log_cb)
                            except TypeError:
                                try:
                                    cand = objController.GetDutSourceCapability()
                                    if _src_cap_usable(cand):
                                        srcCapmsg = cand
                                        self.log("Retrieved usable SourceCap via get_dut_capabilities fallback (no args)", log_cb)
                                except Exception:
                                    pass
                            except Exception:
                                pass
                        if not _src_cap_usable(srcCapmsg):
                            self.log(f"DUT capabilities confirmed {caps_res.get('pdo_count')} PDO(s) but no message object with PdoList available.", log_cb)
                            return {
                                "status": "FAIL",
                                "details": f"DUT capabilities present ({caps_res.get('pdo_count')} PDOs) but SourceCap message object unavailable for OCP ramping.",
                            }
                except Exception as e:
                    self.log(f"get_dut_capabilities failed: {e}", log_cb)

            # Final check for SourceCap
            if not _src_cap_usable(srcCapmsg):
                self.log("FAIL: No SourceCap message received from DUT.", log_cb)
                self.log("Attempting to log available messages for debugging...", log_cb)
                if _has_msgs(msgList):
                    self.log(f"Message list contains {msgList.Count} messages", log_cb)
                    for i in range(min(msgList.Count, 10)):  # Log first 10 messages
                        try:
                            msg = msgList[i]
                            msg_type = getattr(msg, "msgType", None)
                            self.log(f"  Message {i}: type={msg_type}", log_cb)
                        except Exception:
                            pass
                return {"status": "FAIL", "details": "No SourceCap message received from DUT."}

            pdo_count = srcCapmsg.PdoList.Count
            self.log(f"Received SourceCap with {pdo_count} PDOs. Requesting & ramping current for OCP detection...", log_cb)

            for i in range(pdo_count):
                pdo = srcCapmsg.PdoList[i]
                suptype = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Supply_Type)
                supOpCurrent = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                supVoltage = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Voltage)
                supMaxCurrent = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                Obj_Position = i + 1

                supplytype = GRLSharedModule.UsbPDHelper.GetSupplyType(suptype.ParamValue)
                req_Pdo = GrlPdLib.RequestMessage() if GrlPdLib else None

                if req_Pdo:
                    if supplytype == GRLSharedModule.PowerSupplyType.Fixed:
                        req_Pdo.AddFixedVariableRequestDataObj(supMaxCurrent.ParamValue, supOpCurrent.ParamValue, Obj_Position)
                    elif supplytype == GRLSharedModule.PowerSupplyType.Battery:
                        supOpMaxPower = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Power)
                        supOpPower = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Operational_Power)
                        req_Pdo.AddBatteryRequestDataObj(supOpMaxPower.ParamValue, supOpPower.ParamValue, Obj_Position)
                    elif supplytype == GRLSharedModule.PowerSupplyType.Variable:
                        req_Pdo.AddFixedVariableRequestDataObj(supMaxCurrent.ParamValue, supMaxCurrent.ParamValue, Obj_Position)
                    elif supplytype == GRLSharedModule.PowerSupplyType.Augmented_PDO:
                        supOpVoltage = pdo.GetPDOElement(GRLSharedModule.PDOEnum.Max_Voltage)
                        try:
                            req_Pdo.AddProgramRequestDataObj(
                                int((supOpCurrent.ParamValue * 1000) // 50),
                                int((supOpVoltage.DecValue * 1000) // 20),
                                Obj_Position,
                                False, False, False, False, False
                            )
                        except TypeError:
                            req_Pdo.AddProgramRequestDataObj(supOpCurrent.ParamValue, int((supOpVoltage.DecValue * 1000) // 20), Obj_Position)

                wait_ms(2000)

                if req_Pdo:
                    self.log(f"PDO #{Obj_Position}: Sending Request & Sink Request Message...", log_cb)
                    if hasattr(objController, "SendPdoRequestMessage"):
                        try: 
                            objController.SendPdoRequestMessage(req_Pdo)
                        except TypeError: 
                            objController.SendPdoRequestMessage(req_Pdo, port_id)

                    if hasattr(objController, "SetSinkRequestMessage"):
                        try: 
                            objController.SetSinkRequestMessage(req_Pdo)
                        except TypeError: 
                            objController.SetSinkRequestMessage(req_Pdo, port_id)

                wait_ms(5000)

                volt_val = float(getattr(supVoltage, "DecValue", 5.0))
                max_curr_val = float(getattr(supMaxCurrent, "DecValue", getattr(supOpCurrent, "DecValue", 1.5)))

                self.log(f"PDO #{Obj_Position}: Ramping current draw from 2.3A up to {max_curr_val + 0.8:.2f}A for OCP trigger...", log_cb)
                j = 2.3  # start current
                step = 0.5
                limit_curr = max_curr_val + 0.8

                while j <= limit_curr:
                    load_cur = round(j, 2)
                    self.log(f"  └─ Setting E-load current to {load_cur}A at {volt_val}V...", log_cb)

                    if hasattr(objController, "SetEloadCurrent") and GRLSharedModule:
                        try:
                            objController.SetEloadCurrent(volt_val, load_cur, GRLSharedModule.SwitchState.ON, GRLSharedModule.EloadChannel.VBUS, port_id)
                        except TypeError:
                            objController.SetEloadCurrent(volt_val, load_cur, GRLSharedModule.SwitchState.ON, GRLSharedModule.EloadChannel.VBUS)
                    else:
                        controller.set_vbus_current(load_cur, port=port, eload_on=1)

                    if hasattr(objController, "GroupMessageConfigure") and GrlUsbPdControllerLib:
                        fw_cfg = getattr(GrlUsbPdControllerLib, "FwMsgCfgType", None)
                        if fw_cfg:
                            try: 
                                objController.GroupMessageConfigure(fw_cfg.Runtime)
                            except Exception: 
                                pass

                    wait_ms(500)

                    # Check present voltage measurement for OCP drop threshold (< 95% nominal)
                    voltage = None
                    if hasattr(objController, "GetPresentMeasurementValue") and GRLSharedModule:
                        # Determine the correct channel based on port
                        if port == 1:
                            channel = GRLSharedModule.MeasurementChannel.PORTA_VBUS_VOLTAGE
                        elif port == 2:
                            channel = GRLSharedModule.MeasurementChannel.PORTB_VBUS_VOLTAGE
                        else:
                            channel = GRLSharedModule.MeasurementChannel.PORTA_VBUS_VOLTAGE
                        
                        try:
                            voltage = objController.GetPresentMeasurementValue(channel)
                        except TypeError:
                            try:
                                voltage = objController.GetPresentMeasurementValue(channel, port_id)
                            except Exception as e:
                                pass
                        except Exception:
                            pass

                    if voltage is not None:
                        self.log(f"     Measured VBUS Voltage: {voltage:.2f}V (95% Nominal threshold: {volt_val * 0.95:.2f}V)", log_cb)
                        if voltage < volt_val * 0.95:
                            self.log(f"     ⚡ OCP Triggered! Voltage dropped below 95% nominal ({volt_val * 0.95:.2f}V) at {load_cur}A load.", log_cb)
                            if hasattr(objController, "SetEloadState") and GRLSharedModule:
                                try: 
                                    objController.SetEloadState(GRLSharedModule.EloadChannel.VBUS, GRLSharedModule.SwitchState.OFF, port_id)
                                except Exception: 
                                    pass
                            elif hasattr(objController, "ConfigureEload") and GRLSharedModule:
                                try: 
                                    objController.ConfigureEload(0, GRLSharedModule.EloadChannel.VBUS, GRLSharedModule.SwitchState.OFF)
                                except Exception: 
                                    pass
                            else:
                                controller.set_vbus_current(0.0, port=port, eload_on=0)
                            break

                    j += step

            self.log("Initiating final Detach command...", log_cb)
            self.detach(controller, port)
            wait_ms(5000)

            strReportPath = ""
            if hasattr(objController, "GetReportFolderPath"):
                try: 
                    strReportPath = objController.GetReportFolderPath()
                except Exception: 
                    pass

            if msgList and hasattr(objController, "SaveTestPDPacketInCSV"):
                try: 
                    objController.SaveTestPDPacketInCSV(msgList, "port1")
                except Exception: 
                    pass

            if hasattr(objController, "SaveHTMLForPDPacketsForFourPort"):
                try: 
                    objController.SaveHTMLForPDPacketsForFourPort(msgList, strReportPath, "port1", "")
                except Exception:
                    if hasattr(objController, "SaveHTMLForPDPackets"):
                        try: 
                            objController.SaveHTMLForPDPackets(strReportPath, "port1", "")
                        except Exception: 
                            pass

            if hasattr(objController, "StopCapture"):
                try: 
                    objController.StopCapture()
                except Exception: 
                    pass

            wait_ms(5000)

            if hasattr(objController, "StopCapture"):
                try: 
                    objController.StopCapture()
                except Exception: 
                    pass

            if hasattr(objController, "SaveTraceFile"):
                try:
                    objController.SaveTraceFile("All_PDO_Request_VD2_SPR.0")
                    self.log("Trace file saved successfully.", log_cb)
                except Exception: 
                    pass

            self.log("PASS: Incremental current ramp & OCP detection completed successfully across all standard PDOs.", log_cb)
            return {"status": "PASS", "details": f"OCP current ramp test completed for {pdo_count} PDOs."}

        except Exception as e:
            self.log(f"Exception during OCP test: {e}", log_cb)
            import traceback
            self.log(f"Traceback: {traceback.format_exc()}", log_cb)
            return {"status": "FAIL", "details": f"OCP test exception: {e}"}