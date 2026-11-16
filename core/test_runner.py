import json
import os
from datetime import datetime, timezone
from pathlib import Path
from unittest import TextTestResult, TextTestRunner

from django.test.runner import DiscoverRunner


class Eva3Result(TextTestResult):
    records = None

    def startTestRun(self):
        super().startTestRun()
        self.records = []

    def record(self, test, status, detail=""):
        self.records.append({"test": test.id(), "description": test.shortDescription(), "status": status, "detail": detail})

    def addSuccess(self, test):
        super().addSuccess(test)
        self.record(test, "Aprobado")

    def addFailure(self, test, error):
        super().addFailure(test, error)
        self.record(test, "Fallido", self._exc_info_to_string(error, test))

    def addError(self, test, error):
        super().addError(test, error)
        self.record(test, "Error", self._exc_info_to_string(error, test))

    def addExpectedFailure(self, test, error):
        super().addExpectedFailure(test, error)
        self.record(test, "Fallido respecto al diseño previo", self._exc_info_to_string(error, test))


class Eva3Runner(DiscoverRunner):
    test_runner = TextTestRunner

    def get_test_runner_kwargs(self):
        options = super().get_test_runner_kwargs()
        options["resultclass"] = Eva3Result
        return options

    def run_suite(self, suite, **kwargs):
        result = super().run_suite(suite, **kwargs)
        path = os.getenv("UBIMED_TEST_REPORT")
        if path:
            output = Path(path)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps({
                "executed_at_utc": datetime.now(timezone.utc).isoformat(),
                "environment": "SQLite en memoria; datos controlados; sin conexiones a bases reales",
                "version": "UBIMED EVA3 2026-11-15",
                "tests": result.records,
                "note": "Los fallos esperados se registran como desviaciones, no como casos aprobados.",
            }, ensure_ascii=False, indent=2), encoding="utf-8")
        return result
