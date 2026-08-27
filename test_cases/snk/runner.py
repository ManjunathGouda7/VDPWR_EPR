# test_cases/snk/runner.py - Fixed version

import os
import json
import logging
from datetime import datetime
from typing import Dict, List, Type

from .base_test import BaseSinkTestCase
from .tid_1_read_src_caps import TestCase_TID_1
from .tid_2_pdo_load_test import TestCase_TID_2
from .tid_3_vbus_current_load import TestCase_TID_3
from .tid_4_vconn_current_load import TestCase_TID_4
from .tid_5_vconn_ra_cc1 import TestCase_TID_5
from .tid_6_vconn_ra_cc2 import TestCase_TID_6
from .tid_7_auto_eload_pd import TestCase_TID_7
from .tid_8_auto_eload_typec import TestCase_TID_8
from .tid_9_ocp_test import TestCase_TID_9
from .tid_10_emarker_verification import TestCase_TID_10
from .tid_11_cable_max_load_100w import TestCase_TID_11
from .tid_12_cc_cr_cp_modes import TestCase_TID_12
from .tid_13_epr_step_load import TestCase_TID_13
from .tid_14_epr_avs_load import TestCase_TID_14
from .tid_15_epr_ocp_test import TestCase_TID_15

# Move PROJECT_ROOT to the TOP before it's used
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

logger = logging.getLogger("SinkTestRunner")

SINK_TEST_REGISTRY: Dict[str, Type[BaseSinkTestCase]] = {
    "TID 1": TestCase_TID_1,
    "TID 2": TestCase_TID_2,
    "TID 3": TestCase_TID_3,
    "TID 4": TestCase_TID_4,
    "TID 5": TestCase_TID_5,
    "TID 6": TestCase_TID_6,
    "TID 7": TestCase_TID_7,
    "TID 8": TestCase_TID_8,
    "TID 9": TestCase_TID_9,
    "TID 10": TestCase_TID_10,
    "TID 11": TestCase_TID_11,
    "TID 12": TestCase_TID_12,
    "TID 13": TestCase_TID_13,
    "TID 14": TestCase_TID_14,
    "TID 15": TestCase_TID_15,
}

def get_all_tests() -> List[Dict[str, str]]:
    """Returns metadata list for all registered Sink test cases (TID 1 to TID 15)."""
    tests_meta = []
    for test_id, test_cls in SINK_TEST_REGISTRY.items():
        t_inst = test_cls()
        tests_meta.append({
            "test_id": t_inst.test_id,
            "name": t_inst.name,
            "description": t_inst.description,
            "requirements": t_inst.requirements,
            "pass_criteria": t_inst.pass_criteria,
            "fail_criteria": t_inst.fail_criteria,
        })
    return tests_meta

def get_test_by_id(test_id: str) -> BaseSinkTestCase:
    """Instantiates and returns the test case object for a given test_id."""
    test_cls = SINK_TEST_REGISTRY.get(test_id)
    if not test_cls:
        raise ValueError(f"Unknown Sink Test ID: '{test_id}'. Available: {list(SINK_TEST_REGISTRY.keys())}")
    return test_cls()

def run_test(test_id: str, controller, log_cb=None, cable_type: int = 1, port: int = 1) -> Dict:
    """Executes a single test case by ID with configurable cable_type and port."""
    test_obj = get_test_by_id(test_id)
    res = test_obj.run(controller, log_cb=log_cb, cable_type=cable_type, port=port)
    res["actions"] = test_obj.actions
    res["test_id"] = test_obj.test_id
    res["name"] = test_obj.name

    # Use the PROJECT_ROOT defined at the top of this file
    if "artifacts" not in res and hasattr(controller, "generate_test_report"):
        msg_list = res.get("data", {}).get("msg_list", None)
        try:
            art = controller.generate_test_report(
                test_id=test_obj.test_id,
                test_name=test_obj.name,
                section="snk",
                msg_list=msg_list,
                result=res,
                cable_type=cable_type,
                port=port,
                project_root=PROJECT_ROOT,  # Now defined
                log_cb=log_cb,
            )
            res["artifacts"] = art
        except Exception as e:
            if log_cb:
                log_cb(f"Warning: Failed to generate artifacts for {test_obj.test_id}: {e}")

    return res

def run_all_tests(controller, log_cb=None, cable_type: int = 1, port: int = 1) -> List[Dict]:
    """Executes all registered Sink test cases sequentially."""
    results = []
    for test_id in SINK_TEST_REGISTRY:
        res = run_test(test_id, controller, log_cb=log_cb, cable_type=cable_type, port=port)
        results.append(res)
    return results

def save_test_report(results: List[Dict], reports_dir: str = None, cable_type: int = 1, port: int = 1, ip: str = "192.168.101.107") -> str:
    """No-op: Overall summary JSON report generation disabled per configuration."""
    logger.info("Overall test report JSON generation disabled; individual test cases log their own artifacts.")
    return None