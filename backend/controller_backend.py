import os
import sys
import logging
import json
import subprocess

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("HWController")

IS_64BIT = sys.maxsize > 2**32
PYTHON_32_EXE = r"C:\Users\GRL\AppData\Local\Programs\Python\Python37-32\python.exe"
PRIMARY_API_DIR = r"C:\GRL\GRL-V-DPWR-EPR\API\Libraries"
PRIMARY_DLL_PATH = PRIMARY_API_DIR
FALLBACK_DLL_PATH = PRIMARY_API_DIR


def _load_grl_modules(api_dir=None):
    """
    Loads the GRL EPR API modules (GRLSharedModule, GrlPdLib, GrlUsbPdControllerLib,
    GrlC2ApiLib) from C:\\GRL\\GRL-V-DPWR-EPR\\API\\Libraries.
    Returns a dict of loaded modules, or None if any required module fails to load.
    """
    import clr

    if api_dir is None:
        api_dir = PRIMARY_API_DIR

    if not os.path.exists(api_dir):
        logger.warning(f"GRL API Libraries directory not found: {api_dir}")
        return None

    old_cwd = os.getcwd()
    try:
        os.chdir(api_dir)
        if api_dir not in sys.path:
            sys.path.insert(0, api_dir)
        clr.AddReference(os.path.join(api_dir, "GRLSharedModule.dll"))
        clr.AddReference(os.path.join(api_dir, "GrlPdLib.dll"))
        clr.AddReference(os.path.join(api_dir, "GrlUsbPdControllerLibC2.dll"))
        clr.AddReference(os.path.join(api_dir, "GrlC2ApiLib.dll"))
        if os.path.exists(os.path.join(api_dir, "TestCaseHelper.dll")):
            clr.AddReference(os.path.join(api_dir, "TestCaseHelper.dll"))
        import GrlPdLib
        import GrlC2ApiLib
        import GRLSharedModule
        import GrlUsbPdControllerLib
        return {
            "type": "GrlC2Api",
            "api_dir": api_dir,
            "GrlPdLib": GrlPdLib,
            "GrlC2ApiLib": GrlC2ApiLib,
            "GRLSharedModule": GRLSharedModule,
            "GrlUsbPdControllerLib": GrlUsbPdControllerLib,
        }
    except Exception as e:
        logger.warning(f"Failed to load GRL API modules from {api_dir}: {e}.")
        return None
    finally:
        os.chdir(old_cwd)


def load_dll():
    import clr

    if os.path.exists(PRIMARY_API_DIR):
        logger.info(f"Loading GRL EPR API DLLs from ({'64-bit' if IS_64BIT else '32-bit'}): {PRIMARY_API_DIR}")
        modules = _load_grl_modules(PRIMARY_API_DIR)
        if modules:
            return modules

    if os.path.exists(PYTHON_32_EXE):
        logger.info(f"Using 32-bit Subprocess Bridge ({PYTHON_32_EXE}) for GRL EPR API at {PRIMARY_API_DIR}.")
        return {"type": "32bit_bridge", "py32_path": PYTHON_32_EXE, "api_dir": PRIMARY_API_DIR}

    raise FileNotFoundError(f"GRL API DLLs not found at '{PRIMARY_API_DIR}'")


class HWController:
    """Wrapper class for GRL V-DPWR Hardware Unit Control using GRL EPR API Libraries."""

    def __init__(self, ip="192.168.100.143"):
        self.ip = ip
        self.connected = False
        self.dll_info = load_dll()

        if self.dll_info.get("type") == "32bit_bridge":
            self.api = None
            self.enums = {}
        else:
            self.GrlC2ApiLib = self.dll_info.get("GrlC2ApiLib")
            self.GrlPdLib = self.dll_info.get("GrlPdLib")
            self.GRLSharedModule = self.dll_info.get("GRLSharedModule")
            self.GrlUsbPdControllerLib = self.dll_info.get("GrlUsbPdControllerLib")

            try:
                self.api = self.GrlC2ApiLib.GrlC2Controller(False)
            except Exception:
                try:
                    import System
                    ctrl_cls = self.GrlC2ApiLib.GrlC2Controller
                    self.api = System.Activator.CreateInstance(ctrl_cls, System.Array[System.Object]([False]))
                except Exception:
                    self.api = None

            self.enums = {
                "ControllerMode": getattr(self.GRLSharedModule, "ControllerMode", None),
                "PDOIndex": getattr(self.GRLSharedModule, "PDOEnum", None),
                "CableType": getattr(self.GRLSharedModule, "CableSelectionType", None),
                "PortID": getattr(self.GRLSharedModule, "ControllerPort", None),
                "ControllerPort": getattr(self.GRLSharedModule, "ControllerPort", None),
            }

    def _call_bridge(self, method_name, **kwargs):
        py32 = self.dll_info.get("py32_path", PYTHON_32_EXE)
        cli_script = os.path.join(os.path.dirname(__file__), "cli_app.py")
        cmd = [py32, cli_script, "--ip", str(self.ip), "api-call", "--method", method_name, "--kwargs", json.dumps(kwargs)]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            for line in res.stdout.splitlines():
                if line.startswith("JSON_RESULT:"):
                    return json.loads(line[12:])
            return {"success": False, "error": f"Bridge output error: {res.stderr or res.stdout}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _to_port_id(self, port=1):
        if self.dll_info.get("type") == "Vseries" and self.enums.get("PortID"):
            PortID = self.enums.get("PortID")
            if isinstance(port, PortID):
                return port
            if port == 2 or str(port) in ["2", "TWO", "Port2"]:
                return getattr(PortID, "Port2", getattr(PortID, "Port1"))
            return getattr(PortID, "Port1")

        if hasattr(self, "GRLSharedModule") and self.GRLSharedModule and hasattr(self.GRLSharedModule, "ControllerPort"):
            ControllerPort = self.GRLSharedModule.ControllerPort
            if isinstance(port, ControllerPort):
                return port
            if port == 2 or str(port) in ["2", "TWO", "Port2"]:
                return ControllerPort.TWO
            return ControllerPort.ONE

        PortID = self.enums.get("PortID")
        if PortID:
            if isinstance(port, PortID):
                return port
            if port == 2 or str(port) in ["2", "TWO", "Port2"]:
                return getattr(PortID, "Port2", getattr(PortID, "Port1"))
            return getattr(PortID, "Port1")

        return port

    def initialize(self, ip=None):
        if ip:
            self.ip = ip
        if self.dll_info.get("type") == "32bit_bridge":
            res = self._call_bridge("initialize", ip=self.ip)
            if res.get("success"):
                self.connected = True
            return res
        logger.info(f"Initializing controller at IP: {self.ip}")
        try:
            if hasattr(self.api, "Initialize"):
                try:
                    result = self.api.Initialize(self.ip)
                except TypeError:
                    result = self.api.Initialize(self.ip, 0, False)
            elif hasattr(self.api, "InitilizeController"):
                result = self.api.InitilizeController(self.ip)
            else:
                result = True
            self.connected = True
            logger.info(f"Initialize result: {result}")
            return {"success": True, "result": str(result)}
        except Exception as e:
            logger.error(f"Initialization failed: {e}")
            self.connected = False
            return {"success": False, "error": str(e)}

    def disconnect(self):
        if self.dll_info.get("type") == "32bit_bridge":
            res = self._call_bridge("disconnect")
            self.connected = False
            return res
        logger.info("Disconnecting controller...")
        try:
            result = self.api.DisconnectController(self.ip)
            self.connected = False
            return {"success": True, "result": str(result)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_system_info(self, port=0):
        if self.dll_info.get("type") == "32bit_bridge":
            return self._call_bridge("get_system_info", port=port)
        try:
            p_id = self._to_port_id(port)
            info = self.api.GetSystemInfo(p_id, self.ip)
            return {"success": True, "info": str(info)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def attach(self, port=1):
        if self.dll_info.get("type") == "32bit_bridge":
            return self._call_bridge("attach", port=port)
        try:
            p_id = self._to_port_id(port)
            try:
                res = self.api.Attach(p_id)
            except TypeError:
                res = self.api.Attach(p_id, self.ip)
            return {"success": True, "result": str(res)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def detach(self, port=1):
        if self.dll_info.get("type") == "32bit_bridge":
            return self._call_bridge("detach", port=port)
        try:
            p_id = self._to_port_id(port)
            try:
                res = self.api.Detach(p_id)
            except TypeError:
                res = self.api.Detach(p_id, self.ip)
            return {"success": True, "result": str(res)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def set_cable_type(self, cable_type=1, port=1):
        if self.dll_info.get("type") == "32bit_bridge":
            return self._call_bridge("set_cable_type", cable_type=cable_type, port=port)
        try:
            p_id = self._to_port_id(port)
            if hasattr(self.api, "SetCableType"):
                try:
                    res = self.api.SetCableType(int(cable_type), p_id)
                except TypeError:
                    res = self.api.SetCableType(int(cable_type))
            elif hasattr(self.api, "CableSelection"):
                cable_enum = self.enums.get("CableType")
                if cable_enum:
                    if str(cable_type) in ["0", "Special", "Special_Cable"] or cable_type == 0:
                        c_val = getattr(cable_enum, "Special_Cable", getattr(cable_enum, "Special", cable_enum.Special_Cable))
                    else:
                        c_val = getattr(cable_enum, "TypeC_Cable", getattr(cable_enum, "TypeC", cable_enum.TypeC_Cable))
                else:
                    c_val = int(cable_type)
                res = self.api.CableSelection(p_id, c_val, self.ip)
            else:
                res = True
            return {"success": True, "result": str(res)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def set_controller_mode(self, mode=1, port=1):
        """
        mode: 1 = Sink, 0 = Source
        """
        if self.dll_info.get("type") == "32bit_bridge":
            return self._call_bridge("set_controller_mode", mode=mode, port=port)
        try:
            p_id = self._to_port_id(port)
            if hasattr(self.api, "SetControllerMode"):
                GRLSharedModule = getattr(self, "GRLSharedModule", None)
                if GRLSharedModule and hasattr(GRLSharedModule, "ControllerMode"):
                    mode_val = GRLSharedModule.ControllerMode.Sink if str(mode) in ["1", "Sink", "SINK"] or mode == 1 else GRLSharedModule.ControllerMode.Source
                else:
                    mode_val = int(mode)
                try:
                    res = self.api.SetControllerMode(mode_val, p_id)
                except TypeError:
                    res = self.api.SetControllerMode(mode_val)
            elif hasattr(self.api, "Set_Controller_Mode"):
                mode_enum = self.enums.get("ControllerMode")
                if mode_enum:
                    if str(mode) in ["1", "Sink", "SINK"] or mode == 1:
                        mode_val = getattr(mode_enum, "Sink")
                    elif str(mode) in ["0", "Source", "SOURCE"] or mode == 0:
                        mode_val = getattr(mode_enum, "Source")
                    else:
                        mode_val = getattr(mode_enum, "DRP", getattr(mode_enum, "Sink"))
                else:
                    mode_val = int(mode)
                res = self.api.Set_Controller_Mode(mode_val, self.ip)
            else:
                res = True
            return {"success": True, "result": str(res)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def start_capture(self, port=1):
        if self.dll_info.get("type") == "32bit_bridge":
            return self._call_bridge("start_capture", port=port)
        try:
            if hasattr(self.api, "ClearPlotDisplayList") and hasattr(self, "GRLSharedModule"):
                try:
                    self.api.ClearPlotDisplayList()
                    self.api.AddPlotDisplayList(self.GRLSharedModule.MeasurementChannel.PORTA_VBUS_VOLTAGE)
                    self.api.AddPlotDisplayList(self.GRLSharedModule.MeasurementChannel.PORTA_VBUS_CURRENT)
                except Exception:
                    pass
            if hasattr(self.api, "StartCapture"):
                self.api.StartCapture()
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def stop_capture(self, port=1):
        if self.dll_info.get("type") == "32bit_bridge":
            return self._call_bridge("stop_capture", port=port)
        try:
            if hasattr(self.api, "StopCapture"):
                self.api.StopCapture()
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_vbus_data(self, port=0):
        if self.dll_info.get("type") == "32bit_bridge":
            return self._call_bridge("get_vbus_data", port=port)
        try:
            p_id = self._to_port_id(port)
            data = self.api.GetVBUSData(p_id, self.ip)
            return {"success": True, "data": str(data)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def set_vbus_current(self, current_amps, port=0, eload_on=1, mode=0):
        """
        eload_on: 0 = Off, 1 = On
        mode: 0 = CC (Constant Current), 1 = CR (Constant Resistance)
        """
        if self.dll_info.get("type") == "32bit_bridge":
            return self._call_bridge("set_vbus_current", current_amps=current_amps, port=port, eload_on=eload_on, mode=mode)
        try:
            p_id = self._to_port_id(port)
            eload_enum = self.enums["VbusEload"](eload_on) if self.enums["VbusEload"] else eload_on
            mode_enum = self.enums["VBUSModeConfig"](mode) if self.enums["VBUSModeConfig"] else mode
            res = self.api.SetVbusCurrent(float(current_amps), p_id, eload_enum, mode_enum, self.ip)
            return {"success": True, "result": str(res)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def parse_source_capabilities(self, src_cap_obj_or_msg):
        pdo_list = []
        try:
            if hasattr(src_cap_obj_or_msg, "PDO") and src_cap_obj_or_msg.PDO:
                for item in src_cap_obj_or_msg.PDO:
                    pdo_dict = {}
                    for kvp in item:
                        pdo_dict[str(kvp.Key)] = str(kvp.Value)
                    if pdo_dict:
                        pdo_list.append(pdo_dict)
            elif hasattr(src_cap_obj_or_msg, "PdoList") and src_cap_obj_or_msg.PdoList:
                GRLSharedModule = getattr(self, "GRLSharedModule", None)
                for i in range(src_cap_obj_or_msg.PdoList.Count):
                    pdo_elem = src_cap_obj_or_msg.PdoList[i]
                    pdo_dict = {
                        "PDO_Index": i + 1,
                        "Voltage": str(getattr(pdo_elem.GetPDOElement(GRLSharedModule.PDOEnum.Voltage), 'DecValue', 'N/A')) if GRLSharedModule else 'N/A',
                        "Max_Current": str(getattr(pdo_elem.GetPDOElement(GRLSharedModule.PDOEnum.Max_Current), 'DecValue', 'N/A')) if GRLSharedModule else 'N/A',
                    }
                    pdo_list.append(pdo_dict)
        except Exception as e:
            logger.debug(f"Error parsing source capabilities: {e}")
        return pdo_list

    def format_source_caps_summary(self, src_cap_obj_or_msg):
        """
        Formats Source Capabilities into standard string representation.
        """
        pdos_formatted = []
        GRLSharedModule = getattr(self, "GRLSharedModule", None)

        try:
            if hasattr(src_cap_obj_or_msg, "PDO") and src_cap_obj_or_msg.PDO:
                for idx, item in enumerate(src_cap_obj_or_msg.PDO, 1):
                    pdo_dict = {}
                    for kvp in item:
                        pdo_dict[str(kvp.Key)] = str(kvp.Value)

                    supply_type = pdo_dict.get("Supply Type", pdo_dict.get("Supply_Type", "Fixed Supply"))
                    voltage = pdo_dict.get("Voltage", pdo_dict.get("Max Voltage", ""))
                    current = pdo_dict.get("Max Current", pdo_dict.get("Current", pdo_dict.get("Operational Current", "")))
                    power = pdo_dict.get("Max Power", pdo_dict.get("Power", ""))
                    min_volt = pdo_dict.get("Min Voltage", "")

                    parts = [f"{idx}. {supply_type}"]
                    if voltage:
                        parts.append(f"{voltage}V" if not str(voltage).endswith("V") else str(voltage))
                    if min_volt:
                        parts.append(f"Min Volt:{min_volt}V" if not str(min_volt).endswith("V") else f"Min Volt:{min_volt}")
                    if current:
                        parts.append(f"{current}A" if not str(current).endswith("A") else str(current))
                    elif power:
                        parts.append(f"{power}W" if not str(power).endswith("W") else str(power))

                    pdos_formatted.append(", ".join(parts))

            elif hasattr(src_cap_obj_or_msg, "PdoList") and src_cap_obj_or_msg.PdoList:
                for i in range(src_cap_obj_or_msg.PdoList.Count):
                    idx = i + 1
                    pdo_elem = src_cap_obj_or_msg.PdoList[i]
                    suptype_elem = pdo_elem.GetPDOElement(GRLSharedModule.PDOEnum.Supply_Type) if GRLSharedModule else None
                    volt_elem = pdo_elem.GetPDOElement(GRLSharedModule.PDOEnum.Voltage) if GRLSharedModule else None
                    curr_elem = pdo_elem.GetPDOElement(GRLSharedModule.PDOEnum.Max_Current) if GRLSharedModule else None
                    min_volt_elem = pdo_elem.GetPDOElement(GRLSharedModule.PDOEnum.Min_Voltage) if GRLSharedModule else None
                    power_elem = pdo_elem.GetPDOElement(GRLSharedModule.PDOEnum.Max_Power) if GRLSharedModule else None

                    st_val = GRLSharedModule.UsbPDHelper.GetSupplyType(suptype_elem.ParamValue) if (GRLSharedModule and suptype_elem) else "Fixed Supply"
                    v_val = str(getattr(volt_elem, 'DecValue', '')) if volt_elem else ''
                    c_val = str(getattr(curr_elem, 'DecValue', '')) if curr_elem else ''
                    mv_val = str(getattr(min_volt_elem, 'DecValue', '')) if min_volt_elem else ''
                    p_val = str(getattr(power_elem, 'DecValue', '')) if power_elem else ''

                    if "Fixed" in str(st_val):
                        st_str = "Fixed Supply"
                    elif "Augmented" in str(st_val) or "PPS" in str(st_val) or "AVS" in str(st_val):
                        st_str = "Augmented"
                    else:
                        st_str = str(st_val)

                    parts = [f"{idx}. {st_str}"]
                    if v_val:
                        parts.append(f"{v_val}V" if not v_val.endswith("V") else v_val)
                    if mv_val:
                        parts.append(f"Min Volt:{mv_val}V" if not mv_val.endswith("V") else f"Min Volt:{mv_val}")
                    if c_val:
                        parts.append(f"{c_val}A" if not c_val.endswith("A") else c_val)
                    elif p_val:
                        parts.append(f"{p_val}W" if not p_val.endswith("W") else p_val)

                    pdos_formatted.append(", ".join(parts))
        except Exception as e:
            logger.debug(f"Error formatting source caps summary: {e}")

        if pdos_formatted:
            return f"Source Capabilities ({len(pdos_formatted)}): " + ", ".join(pdos_formatted)
        return "Source Capabilities (0): None"

    def get_dut_capabilities(self, port=1):
        if self.dll_info.get("type") == "32bit_bridge":
            return self._call_bridge("get_dut_capabilities", port=port)
        try:
            p_id = self._to_port_id(port)

            if hasattr(self.api, "GetDutSourceCapability"):
                try:
                    res = self.api.GetDutSourceCapability(p_id)
                    if res is not None:
                        parsed_pdos = self.parse_source_capabilities(res)
                        summary_str = self.format_source_caps_summary(res)
                        pdo_cnt = 0
                        if hasattr(res, "GetPDOCount"):
                            pdo_cnt = res.GetPDOCount()
                        elif hasattr(res, "PdoList") and res.PdoList:
                            pdo_cnt = res.PdoList.Count
                        elif parsed_pdos:
                            pdo_cnt = len(parsed_pdos)
                        if pdo_cnt > 0:
                            return {
                                "success": True,
                                "capabilities": summary_str,
                                "summary_text": summary_str,
                                "pdo_count": pdo_cnt,
                                "source_capabilities": parsed_pdos,
                            }
                except Exception as e:
                    logger.debug(f"GetDutSourceCapability failed: {e}")

            if hasattr(self.api, "GetSourceCapPDO"):
                try:
                    try:
                        res = self.api.GetSourceCapPDO(p_id, self.ip)
                    except TypeError:
                        res = self.api.GetSourceCapPDO(p_id)
                    raw_str = str(res).strip() if res is not None else ""
                    logger.info(f"GetSourceCapPDO raw output: '{raw_str}'")
                    if raw_str and raw_str not in ("Source Cap PDO : ", "Source Cap PDO :", ""):
                        return {
                            "success": True,
                            "capabilities": raw_str,
                            "summary_text": raw_str,
                            "source_capabilities": raw_str,
                            "pdo_count": max(1, raw_str.count("Fixed") + raw_str.count("Augmented") + raw_str.count("Variable") + raw_str.count("Battery")),
                        }
                except Exception as e:
                    logger.debug(f"GetSourceCapPDO failed: {e}")

            if hasattr(self.api, "GetDutCapabilities"):
                try:
                    res = self.api.GetDutCapabilities(p_id, self.ip)
                    if res and str(res).strip():
                        return {"success": True, "capabilities": str(res), "source_capabilities": str(res)}
                except Exception as e:
                    logger.debug(f"GetDutCapabilities failed: {e}")

            return {"success": False, "error": "No capability data received from DUT"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_pd_contract(self, port=0):
        if self.dll_info.get("type") == "32bit_bridge":
            return self._call_bridge("get_pd_contract", port=port)
        try:
            p_id = self._to_port_id(port)
            status = self.api.GetPDContractNegotationStatus(p_id, self.ip)
            return {"success": True, "status": str(status)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def start_loopback(self, port=0):
        if self.dll_info.get("type") == "32bit_bridge":
            return self._call_bridge("start_loopback", port=port)
        try:
            p_id = self._to_port_id(port)
            res = self.api.Start_LoopBack(p_id, self.ip)
            return {"success": True, "result": str(res)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def stop_loopback(self, port=0):
        if self.dll_info.get("type") == "32bit_bridge":
            return self._call_bridge("stop_loopback", port=port)
        try:
            p_id = self._to_port_id(port)
            res = self.api.Stop_LoopBack(p_id, self.ip)
            return {"success": True, "result": str(res)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_loopback_info(self, port=0):
        if self.dll_info.get("type") == "32bit_bridge":
            return self._call_bridge("get_loopback_info", port=port)
        try:
            p_id = self._to_port_id(port)
            info = self.api.GetLoopBackInfo(p_id, self.ip)
            return {"success": True, "info": str(info)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def run_pd_pdo_sweep(self, port=1, log_callback=None):
        def log(msg):
            logger.info(msg)
            if log_callback:
                log_callback(msg)

        if self.dll_info.get("type") != "GrlC2Api":
            return {"success": False, "error": "GrlC2Api DLLs not loaded"}

        try:
            GRLSharedModule = self.GRLSharedModule
            GrlPdLib = self.GrlPdLib
            GrlUsbPdControllerLib = self.GrlUsbPdControllerLib
            objController = self.api

            log("Setting controller mode to 1...")
            if hasattr(objController, "SetControllerMode"):
                objController.SetControllerMode(1)
            if hasattr(objController, "WaitFor"):
                objController.WaitFor(1000)

            log("Clearing group messages...")
            if hasattr(objController, "GroupMessageClear"):
                objController.GroupMessageClear()

            log("Setting cable type to 1...")
            if hasattr(objController, "SetCableType"):
                objController.SetCableType(1)

            log("Attaching controller...")
            if hasattr(objController, "Attach"):
                try:
                    objController.Attach()
                except TypeError:
                    objController.Attach(port)
            if hasattr(objController, "WaitFor"):
                objController.WaitFor(5000)

            log("Fetching PD messages from hardware...")
            msgList = objController.GetMessages() if hasattr(objController, "GetMessages") else None
            srcCapmsg = None

            if msgList:
                for i in range(msgList.Count):
                    if (msgList[i].msgType == GRLSharedModule.MsgType.SourceCap) and (not msgList[i].IsTesterMsg):
                        srcCapmsg = msgList[i]

            if not srcCapmsg:
                log("No SourceCap message received from DUT!")
                return {"success": False, "error": "No SourceCap message received"}

            log(f"Found SourceCap with {srcCapmsg.PdoList.Count} PDOs.")
            pdo_results = []

            for i in range(srcCapmsg.PdoList.Count):
                suptype = srcCapmsg.PdoList[i].GetPDOElement(GRLSharedModule.PDOEnum.Supply_Type)
                supOpCurrent = srcCapmsg.PdoList[i].GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                supVoltage = srcCapmsg.PdoList[i].GetPDOElement(GRLSharedModule.PDOEnum.Voltage)
                supMaxCurrent = srcCapmsg.PdoList[i].GetPDOElement(GRLSharedModule.PDOEnum.Max_Current)
                Obj_Position = i + 1

                supplytype = GRLSharedModule.UsbPDHelper.GetSupplyType(suptype.ParamValue)
                req_Pdo = GrlPdLib.RequestMessage()

                if supplytype == GRLSharedModule.PowerSupplyType.Fixed:
                    req_Pdo.AddFixedVariableRequestDataObj(supMaxCurrent.ParamValue, supOpCurrent.ParamValue, Obj_Position)
                elif supplytype == GRLSharedModule.PowerSupplyType.Battery:
                    supOpMaxPower = srcCapmsg.PdoList[i].GetPDOElement(GRLSharedModule.PDOEnum.Max_Power)
                    supOpPower = srcCapmsg.PdoList[i].GetPDOElement(GRLSharedModule.PDOEnum.Operational_Power)
                    req_Pdo.AddBatteryRequestDataObj(supOpMaxPower.ParamValue, supOpPower.ParamValue, Obj_Position)
                elif supplytype == GRLSharedModule.PowerSupplyType.Variable:
                    req_Pdo.AddFixedVariableRequestDataObj(supMaxCurrent.ParamValue, supMaxCurrent.ParamValue, Obj_Position)
                elif supplytype == GRLSharedModule.PowerSupplyType.Augmented_PDO:
                    supOpVoltage = srcCapmsg.PdoList[i].GetPDOElement(GRLSharedModule.PDOEnum.Max_Voltage)
                    req_Pdo.AddProgramRequestDataObj(supOpCurrent.ParamValue, int((supOpVoltage.DecValue * 1000) / 20), Obj_Position)

                if hasattr(objController, "WaitFor"):
                    objController.WaitFor(2000)

                log(f"PDO #{Obj_Position}: Requesting {getattr(supVoltage, 'DecValue', 'N/A')}V, {getattr(supOpCurrent, 'DecValue', 'N/A')}A...")
                if hasattr(objController, "SendPdoRequestMessage"):
                    objController.SendPdoRequestMessage(req_Pdo, port)
                if hasattr(objController, "SetSinkRequestMessage"):
                    objController.SetSinkRequestMessage(req_Pdo, port)

                if hasattr(objController, "WaitFor"):
                    objController.WaitFor(5000)

                log(f"PDO #{Obj_Position}: Applying E-Load Current...")
                if hasattr(objController, "SetEloadCurrent"):
                    objController.SetEloadCurrent(
                        supVoltage.DecValue,
                        supOpCurrent.DecValue,
                        GRLSharedModule.SwitchState.ON,
                        GRLSharedModule.EloadChannel.VBUS,
                        port,
                    )

                if hasattr(objController, "GroupMessageConfigure"):
                    objController.GroupMessageConfigure(GrlUsbPdControllerLib.FwMsgCfgType.Runtime)

                if hasattr(objController, "WaitFor"):
                    objController.WaitFor(10000)

                pdo_results.append({
                    "pdo": Obj_Position,
                    "voltage": str(getattr(supVoltage, 'DecValue', 'N/A')),
                    "current": str(getattr(supOpCurrent, 'DecValue', 'N/A')),
                    "supply_type": str(supplytype),
                })

            log("Detaching controller...")
            if hasattr(objController, "Detach"):
                try:
                    objController.Detach(port)
                except TypeError:
                    objController.Detach()

            return {"success": True, "results": pdo_results}

        except Exception as e:
            logger.error(f"PD Sweep sequence failed: {e}")
            return {"success": False, "error": str(e)}

    def get_pd_messages(self, port=1):
        api = self.api
        port_id = self._to_port_id(port)
        best = None

        def _try(fn, *args):
            try:
                r = fn(*args)
                if r is not None:
                    try:
                        cnt = r.Count
                        if cnt > 0:
                            return r
                        return r
                    except Exception:
                        return r
            except Exception:
                pass
            return None

        if hasattr(api, "GetPDMessage"):
            r = _try(api.GetPDMessage, port_id, self.ip)
            if r is not None:
                try:
                    if hasattr(r, "Count") and r.Count > 0:
                        return r
                    best = r
                except Exception:
                    best = r

            r = _try(api.GetPDMessage, port_id)
            if r is not None:
                try:
                    if hasattr(r, "Count") and r.Count > 0:
                        return r
                    if best is None:
                        best = r
                except Exception:
                    if best is None:
                        best = r

        if hasattr(api, "GetPDMessages"):
            r = _try(api.GetPDMessages, port_id, True)
            if r is not None:
                try:
                    if r.Count > 0:
                        return r
                    best = r
                except Exception:
                    best = r

            r = _try(api.GetPDMessages, port_id)
            if r is not None:
                try:
                    if r.Count > 0:
                        return r
                    if best is None:
                        best = r
                except Exception:
                    if best is None:
                        best = r

            r = _try(api.GetPDMessages)
            if r is not None:
                try:
                    if r.Count > 0:
                        return r
                    if best is None:
                        best = r
                except Exception:
                    if best is None:
                        best = r

        if hasattr(api, "GetMessages"):
            r = _try(api.GetMessages, port_id)
            if r is not None:
                try:
                    if r.Count > 0:
                        return r
                    if best is None:
                        best = r
                except Exception:
                    if best is None:
                        best = r

            r = _try(api.GetMessages)
            if r is not None:
                try:
                    if r.Count > 0:
                        return r
                    if best is None:
                        best = r
                except Exception:
                    if best is None:
                        best = r

        return best

    def get_src_cap_from_messages(self, msg_list):
        GRLSharedModule = getattr(self, "GRLSharedModule", None)
        if not msg_list or not GRLSharedModule:
            return None
        try:
            for i in range(msg_list.Count):
                msg = msg_list[i]
                try:
                    if (msg.msgType == GRLSharedModule.MsgType.SourceCap) and (not msg.IsTesterMsg):
                        return msg
                except Exception:
                    continue
        except Exception:
            pass
        return None

    def generate_test_report(
        self,
        test_id: str,
        test_name: str,
        section: str,
        msg_list,
        result: dict,
        cable_type: int = 1,
        port: int = 1,
        project_root: str = None,
        log_cb=None,
    ) -> dict:
        """
        Creates a timestamped report folder under:
            reports/<section>/<tid>_<name>_<YYYYMMDD_HHMMSS>/
        """
        import json as _json
        from datetime import datetime

        def _log(msg):
            if log_cb:
                log_cb(msg)
            else:
                logger.info(msg)

        if project_root is None:
            project_root = os.path.dirname(os.path.abspath(__file__))
        elif not os.path.isabs(project_root):
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), project_root))

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = test_name.replace(" ", "_").replace("/", "_")
        folder_name = f"{test_id.replace(' ', '_')}_{safe_name}_{ts}"
        report_dir = os.path.join(project_root, "reports", section, folder_name)
        os.makedirs(report_dir, exist_ok=True)
        _log(f"Report directory created: {report_dir}")

        api = self.api
        safe_tag = safe_name
        port_name = f"Port{port}" if port else "Port1"
        report_tag = f"{safe_tag}_{port_name}"
        short_tag = test_id.replace(' ', '')

        if hasattr(api, "SetMOIReportPath"):
            try:
                api.SetMOIReportPath(report_dir)
            except Exception:
                pass

        if hasattr(api, "CreateReportFolder"):
            try:
                api.CreateReportFolder()
            except Exception:
                pass

        native_report_dir = None
        if hasattr(api, "GetReportFolderPath"):
            try:
                native_report_dir = api.GetReportFolderPath()
            except Exception:
                pass

        port_tag = f"port{port}" if port else "port1"

        # 1. Generate CSV Report
        csv_path = None
        if msg_list is not None and hasattr(api, "SaveTestPDPacketInCSV"):
            try:
                csv_result = None
                try:
                    csv_result = api.SaveTestPDPacketInCSV(msg_list, port_tag)
                except TypeError:
                    csv_result = api.SaveTestPDPacketInCSV(msg_list, report_tag, False)
                
                if isinstance(csv_result, str) and os.path.exists(csv_result):
                    csv_path = csv_result
                else:
                    search_dirs = [report_dir, native_report_dir, project_root, os.getcwd()]
                    for s_dir in search_dirs:
                        if s_dir and os.path.exists(s_dir):
                            for f in os.listdir(s_dir):
                                if f.endswith(".csv"):
                                    src_f = os.path.join(s_dir, f)
                                    dest_f = os.path.join(report_dir, f)
                                    if src_f != dest_f and os.path.exists(src_f):
                                        try:
                                            import shutil
                                            shutil.copy2(src_f, dest_f)
                                        except Exception:
                                            pass
                                    csv_path = dest_f
                                    break
                if csv_path:
                    _log(f"CSV report generated: {csv_path}")
            except Exception as e:
                _log(f"CSV report failed: {e}")

        # 2. Generate HTML Report
        html_path = None
        if msg_list is not None and hasattr(api, "SaveHTMLForPDPacketsForFourPort"):
            try:
                target_dir = native_report_dir if native_report_dir else report_dir
                h_res = api.SaveHTMLForPDPacketsForFourPort(msg_list, target_dir, port_tag, "")
                if isinstance(h_res, str) and os.path.exists(h_res):
                    html_path = h_res
            except Exception as e:
                _log(f"SaveHTMLForPDPacketsForFourPort warning: {e}")

        if not html_path and hasattr(api, "SaveHTMLForPDPackets"):
            try:
                html_file = os.path.join(report_dir, f"{safe_tag}_{port_name}.html")
                h_res = None
                try:
                    h_res = api.SaveHTMLForPDPackets(html_file, test_name, "", False)
                except TypeError:
                    h_res = api.SaveHTMLForPDPackets(report_dir, test_name, test_id)
                if isinstance(h_res, str) and os.path.exists(h_res):
                    html_path = h_res
            except Exception as e:
                _log(f"SaveHTMLForPDPackets warning: {e}")

        if not html_path:
            search_dirs = [report_dir, native_report_dir, project_root, os.getcwd()]
            for s_dir in search_dirs:
                if s_dir and os.path.exists(s_dir):
                    for f in os.listdir(s_dir):
                        if f.endswith(".html") and not f.startswith("report") and f.lower() != "index.html":
                            src_f = os.path.join(s_dir, f)
                            dest_f = os.path.join(report_dir, f)
                            if src_f != dest_f and os.path.exists(src_f):
                                try:
                                    import shutil
                                    shutil.copy2(src_f, dest_f)
                                except Exception:
                                    pass
                            html_path = dest_f
                            break
        if html_path:
            _log(f"HTML report generated: {html_path}")

        # 3. Stop capture before saving trace file
        if hasattr(api, "StopCapture"):
            try:
                api.StopCapture()
            except Exception as e:
                _log(f"StopCapture warning: {e}")

        # 4. Generate .grltrace Trace File
        trace_path = None
        if hasattr(api, "SaveTraceFile"):
            try:
                trace_name = f"{safe_tag}_{port_name}"
                t_res = None
                try:
                    t_res = api.SaveTraceFile(trace_name)
                except TypeError:
                    t_res = api.SaveTraceFile(os.path.join(report_dir, trace_name))
                
                if isinstance(t_res, str) and os.path.exists(t_res):
                    trace_path = t_res
                else:
                    search_dirs = [report_dir, native_report_dir, project_root, os.getcwd()]
                    for s_dir in search_dirs:
                        if s_dir and os.path.exists(s_dir):
                            for f in os.listdir(s_dir):
                                if f.endswith(".grltrace") or f.endswith(".txt") or f.endswith(".log") or f.endswith(".bin"):
                                    src_f = os.path.join(s_dir, f)
                                    dest_f = os.path.join(report_dir, f)
                                    if src_f != dest_f and os.path.exists(src_f):
                                        try:
                                            import shutil
                                            shutil.copy2(src_f, dest_f)
                                        except Exception:
                                            pass
                                    trace_path = dest_f
                                    break
                if not trace_path:
                    trace_path = os.path.join(report_dir, f"{trace_name}.grltrace")
                _log(f"Trace report generated: {trace_path}")
            except Exception as e:
                _log(f"Trace report failed: {e}")

        json_path = os.path.join(report_dir, "report.json")
        cable_type_name = "Standard Type-C Cable" if cable_type == 1 else "GRL Special Cable"
        report_payload = {
            "test_suite": "VDPWR Sink Operations Test Suite (snk)",
            "timestamp": datetime.now().isoformat(),
            "controller_ip": getattr(self, "ip", "N/A"),
            "configuration": {
                "cable_type_id": cable_type,
                "cable_type_name": cable_type_name,
                "port": port,
            },
            "test_id": test_id,
            "test_name": test_name,
            "section": section,
            "status": result.get("status", "UNKNOWN"),
            "details": result.get("details", ""),
            "data": result.get("data", {}),
            "actions": result.get("actions", []),
            "artifacts": {
                "report_dir": report_dir,
                "csv": csv_path,
                "html": html_path,
                "trace": trace_path,
            },
        }
        try:
            with open(json_path, "w", encoding="utf-8") as f:
                _json.dump(report_payload, f, indent=4, default=str)
            _log(f"JSON report saved: {json_path}")
        except Exception as e:
            _log(f"JSON save error: {e}")

        return {
            "report_dir": report_dir,
            "csv_path": csv_path,
            "html_path": html_path,
            "trace_path": trace_path,
            "json_path": json_path,
        }


if __name__ == "__main__":
    ctrl = HWController("192.168.101.107")
    print("Backend controller module loaded successfully.")
