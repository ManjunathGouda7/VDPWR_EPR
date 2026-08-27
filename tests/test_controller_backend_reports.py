import os
import shutil
import tempfile
import unittest

from backend.controller_backend import HWController


class FakeAPI:
    def __init__(self, report_dir):
        self.report_dir = report_dir

    def SaveTestPDPacketInCSV(self, msg_list, report_tag, include_header=True):
        path = os.path.join(self.report_dir, f"{report_tag}.csv")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("msg,source\n1,test\n")
        return path

    def SaveHTMLForPDPackets(self, report_dir, tag, version, include_header=True):
        path = report_dir if isinstance(report_dir, str) and report_dir.endswith(".html") else os.path.join(report_dir, f"{tag}.html")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("<html><body>report</body></html>")
        return path

    def SaveTraceFile(self, trace_name):
        path = f"{trace_name}.txt"
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("trace")
        return path


class ControllerBackendReportTests(unittest.TestCase):
    def test_generate_test_report_creates_artifacts(self):
        temp_dir = tempfile.mkdtemp(prefix="controller_backend_test_", dir=os.getcwd())
        try:
            controller = HWController.__new__(HWController)
            controller.api = FakeAPI(temp_dir)
            controller.ip = "192.168.101.107"

            result = controller.generate_test_report(
                test_id="TID 1",
                test_name="Read Source Capabilities",
                section="snk",
                msg_list=[{"msg": "cap"}],
                result={"status": "PASS", "details": "ok"},
                project_root=temp_dir,
            )

            self.assertTrue(os.path.isdir(result["report_dir"]))
            self.assertTrue(os.path.exists(result["json_path"]))
            self.assertTrue(os.path.exists(result["csv_path"]))
            self.assertTrue(os.path.exists(result["html_path"]))
            self.assertTrue(os.path.exists(result["trace_path"]))
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
