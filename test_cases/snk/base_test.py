import logging
import time

logger = logging.getLogger("SinkTestCase")

class BaseSinkTestCase:
    """
    Abstract Base Class for VDPWR Sink Test Cases (TID 1 - TID 12).
    """
    test_id = "TID 1"
    name = "Base Sink Test Case"
    description = "Base class for Sink operations"
    requirements = "Provider DUT, Standard Type-C Cable"
    pass_criteria = "Test conditions met"
    fail_criteria = "Test conditions failed"

    def __init__(self):
        self.actions = []

    def log(self, msg, log_cb=None):
        ts = time.strftime("%H:%M:%S")
        entry = f"[{ts}] {msg}"
        self.actions.append(entry)
        logger.info(f"[{self.test_id}] {msg}")
        if log_cb:
            log_cb(f"[{self.test_id}] {msg}")

    def run(self, controller, log_cb=None, cable_type=1, port=1):
        """
        Executes the test case. Must be overridden by subclasses.
        """
        raise NotImplementedError("Subclasses must implement run()")

    def detach(self, controller, port=1):
        if hasattr(controller, "detach"):
            return controller.detach(port=port)
        api = getattr(controller, "api", None)
        if hasattr(api, "Detach"):
            p_id = controller._to_port_id(port)
            try:
                return api.Detach(p_id)
            except TypeError:
                try:
                    return api.Detach(p_id, controller.ip)
                except TypeError:
                    return api.Detach()

    def attach(self, controller, port=1):
        if hasattr(controller, "attach"):
            return controller.attach(port=port)
        api = getattr(controller, "api", None)
        if hasattr(api, "Attach"):
            p_id = controller._to_port_id(port)
            try:
                return api.Attach(p_id)
            except TypeError:
                try:
                    return api.Attach(p_id, controller.ip)
                except TypeError:
                    return api.Attach()

    def set_cable_type(self, controller, cable_type=1, port=1):
        if hasattr(controller, "set_cable_type"):
            return controller.set_cable_type(cable_type=cable_type, port=port)
        api = getattr(controller, "api", None)
        p_id = controller._to_port_id(port)
        if hasattr(api, "SetCableType"):
            try:
                return api.SetCableType(int(cable_type), p_id)
            except TypeError:
                return api.SetCableType(int(cable_type))
        elif hasattr(api, "CableSelection"):
            cable_enum = controller.enums.get("CableType")
            if cable_enum:
                if str(cable_type) in ["0", "Special", "Special_Cable"] or cable_type == 0:
                    c_val = getattr(cable_enum, "Special_Cable", getattr(cable_enum, "Special", cable_enum.Special_Cable))
                else:
                    c_val = getattr(cable_enum, "TypeC_Cable", getattr(cable_enum, "TypeC", cable_enum.TypeC_Cable))
            else:
                c_val = int(cable_type)
            return api.CableSelection(p_id, c_val, controller.ip)

    def set_controller_mode(self, controller, mode=1, port=1):
        if hasattr(controller, "set_controller_mode"):
            return controller.set_controller_mode(mode=mode, port=port)
        api = getattr(controller, "api", None)
        p_id = controller._to_port_id(port)
        if hasattr(api, "SetControllerMode"):
            GRLSharedModule = getattr(controller, "GRLSharedModule", None)
            mode_val = GRLSharedModule.ControllerMode.Sink if str(mode) in ["1", "Sink", "SINK"] or mode == 1 else GRLSharedModule.ControllerMode.Source
            try:
                return api.SetControllerMode(mode_val, p_id)
            except TypeError:
                return api.SetControllerMode(mode_val)
        elif hasattr(api, "Set_Controller_Mode"):
            mode_enum = controller.enums.get("ControllerMode")
            if mode_enum:
                if str(mode) in ["1", "Sink", "SINK"] or mode == 1:
                    mode_val = getattr(mode_enum, "Sink")
                elif str(mode) in ["0", "Source", "SOURCE"] or mode == 0:
                    mode_val = getattr(mode_enum, "Source")
                else:
                    mode_val = getattr(mode_enum, "DRP", getattr(mode_enum, "Sink"))
            else:
                mode_val = int(mode)
            return api.Set_Controller_Mode(mode_val, controller.ip)

    def start_capture(self, controller, port=1):
        if hasattr(controller, "start_capture"):
            return controller.start_capture(port=port)
        api = getattr(controller, "api", None)
        if hasattr(api, "ClearPlotDisplayList") and hasattr(controller, "GRLSharedModule"):
            try:
                api.ClearPlotDisplayList()
                api.AddPlotDisplayList(controller.GRLSharedModule.MeasurementChannel.PORTA_VBUS_VOLTAGE)
                api.AddPlotDisplayList(controller.GRLSharedModule.MeasurementChannel.PORTA_VBUS_CURRENT)
            except Exception:
                pass
        if hasattr(api, "StartCapture"):
            try:
                api.StartCapture()
            except Exception:
                pass

    def stop_capture(self, controller, port=1):
        if hasattr(controller, "stop_capture"):
            return controller.stop_capture(port=port)
        api = getattr(controller, "api", None)
        if hasattr(api, "StopCapture"):
            try:
                api.StopCapture()
            except Exception:
                pass
