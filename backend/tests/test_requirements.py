#!/usr/bin/env python3
"""
Comprehensive test runner for RentRadar platform.

Runs all tests and generates detailed reports with coverage metrics.
"""
import os
import sys
import subprocess
import json
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Tuple


class TestRunner:
    """Run all tests and collect results."""

    def __init__(self, project_root: str = "../../"):
        self.project_root = Path(project_root).resolve()
        self.backend_dir = self.project_root / "backend"
        self.frontend_dir = self.project_root / "frontend"
        self.results = {
            "timestamp": datetime.now().isoformat(),
            "total_tests": 0,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "errors": [],
            "suites": {},
        }

    def run_backend_tests(self) -> Dict[str, Any]:
        """Run backend pytest tests."""
        print("\n" + "=" * 60)
        print("Running Backend Tests")
        print("=" * 60)

        os.chdir(self.backend_dir)

        # Check if pytest is available
        try:
            subprocess.run(["pytest", "--version"], capture_output=True, check=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            print("⚠ pytest not found. Skipping backend tests.")
            return {"status": "skipped", "reason": "pytest not found"}

        # Run tests with coverage
        test_files = [
            "tests/test_auth.py",
            "tests/test_security.py",
            "tests/test_models.py",
            "tests/test_api_endpoints.py",
            "tests/test_etl.py",
            "tests/test_ml.py",
            "tests/test_database.py",
            "tests/test_performance.py",
            "tests/test_e2e.py",
        ]

        cmd = [
            "python", "-m", "pytest",
            "-v",
            "--tb=short",
            "--maxfail=20",
            *test_files
        ]

        print(f"Command: {' '.join(cmd)}\n")

        start_time = time.time()

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=600  # 10 minutes
            )

            elapsed = time.time() - start_time

            # Parse pytest output
            return self._parse_pytest_output(result, elapsed)

        except subprocess.TimeoutExpired:
            return {
                "status": "error",
                "error": "Tests timed out after 10 minutes",
                "elapsed": 600
            }
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
            }

    def _parse_pytest_output(self, result: subprocess.CompletedProcess, elapsed: float) -> Dict[str, Any]:
        """Parse pytest output and extract metrics."""
        output = result.stdout + result.stderr

        # Extract test counts from output
        passed = output.count("PASSED")
        failed = output.count("FAILED")
        errors = output.count("ERROR")
        skipped = output.count("SKIPPED")

        # Look for summary line
        for line in output.split('\n'):
            if ' passed' in line or ' failed' in line:
                # Parse summary line
                parts = line.split()
                for i, part in enumerate(parts):
                    if 'passed' in part:
                        try:
                            passed = int(parts[i-1])
                        except (ValueError, IndexError):
                            pass
                    elif 'failed' in part:
                        try:
                            failed = int(parts[i-1])
                        except (ValueError, IndexError):
                            pass
                    elif 'skipped' in part:
                        try:
                            skipped = int(parts[i-1])
                        except (ValueError, IndexError):
                            pass

        total = passed + failed + errors + skipped

        # Extract failed test names
        failed_tests = []
        for line in output.split('\n'):
            if 'FAILED' in line and 'tests/' in line:
                parts = line.split()
                for part in parts:
                    if 'tests/' in part:
                        failed_tests.append(part.split('::')[-1])

        return {
            "status": "completed",
            "total": total,
            "passed": passed,
            "failed": failed,
            "errors": errors,
            "skipped": skipped,
            "failed_tests": failed_tests,
            "elapsed": elapsed,
            "exit_code": result.returncode,
        }

    def run_docker_validation(self) -> Dict[str, Any]:
        """Run Docker Compose validation."""
        print("\n" + "=" * 60)
        print("Running Docker Validation")
        print("=" * 60)

        validator_script = self.backend_dir / "tests" / "validate_docker.py"

        if not validator_script.exists():
            return {"status": "skipped", "reason": "Validator not found"}

        try:
            result = subprocess.run(
                ["python", str(validator_script)],
                capture_output=True,
                text=True,
                timeout=60
            )

            return {
                "status": "completed" if result.returncode == 0 else "failed",
                "output": result.stdout + result.stderr,
            }

        except subprocess.TimeoutExpired:
            return {"status": "error", "error": "Validation timed out"}
        except Exception as e:
            return {"status": "error", "error": str(e)}

    def run_frontend_validation(self) -> Dict[str, Any]:
        """Run frontend build validation."""
        print("\n" + "=" * 60)
        print("Running Frontend Validation")
        print("=" * 60)

        validator_script = self.backend_dir / "tests" / "validate_frontend.py"

        if not validator_script.exists():
            return {"status": "skipped", "reason": "Validator not found"}

        try:
            result = subprocess.run(
                ["python", str(validator_script)],
                capture_output=True,
                text=True,
                timeout=120
            )

            return {
                "status": "completed" if result.returncode == 0 else "failed",
                "output": result.stdout + result.stderr,
            }

        except subprocess.TimeoutExpired:
            return {"status": "error", "error": "Validation timed out"}
        except Exception as e:
            return {"status": "error", "error": str(e)}

    def check_code_quality(self) -> Dict[str, Any]:
        """Check code quality with linting tools."""
        print("\n" + "=" * 60)
        print("Running Code Quality Checks")
        print("=" * 60)

        os.chdir(self.backend_dir)

        results = {}

        # Check with ruff
        try:
            result = subprocess.run(
                ["ruff", "check", "app/", "tests/"],
                capture_output=True,
                text=True,
                timeout=30
            )
            results["ruff"] = {
                "status": "completed",
                "exit_code": result.returncode,
                "issues": result.stdout.count("\n") if result.returncode != 0 else 0,
            }
        except (FileNotFoundError, subprocess.TimeoutExpired):
            results["ruff"] = {"status": "skipped"}

        # Check with mypy
        try:
            result = subprocess.run(
                ["mypy", "app/"],
                capture_output=True,
                text=True,
                timeout=60
            )
            results["mypy"] = {
                "status": "completed",
                "exit_code": result.returncode,
                "errors": result.stdout.count("error:") if result.returncode != 0 else 0,
            }
        except (FileNotFoundError, subprocess.TimeoutExpired):
            results["mypy"] = {"status": "skipped"}

        return results

    def collect_coverage_metrics(self) -> Dict[str, Any]:
        """Collect code coverage metrics."""
        print("\n" + "=" * 60)
        print("Collecting Coverage Metrics")
        print("=" * 60)

        os.chdir(self.backend_dir)

        try:
            result = subprocess.run(
                ["python", "-m", "pytest", "--cov=app", "--cov-report=json", "tests/"],
                capture_output=True,
                text=True,
                timeout=300
            )

            # Read coverage report
            coverage_file = self.backend_dir / "coverage.json"
            if coverage_file.exists():
                with open(coverage_file) as f:
                    coverage_data = json.load(f)

                return {
                    "status": "completed",
                    "total_coverage": coverage_data.get("totals", {}).get("percent_covered", 0),
                    "files": coverage_data.get("files", {}),
                }

        except (FileNotFoundError, subprocess.TimeoutExpired, json.JSONDecodeError):
            pass

        return {"status": "skipped"}

    def generate_report(self) -> str:
        """Generate comprehensive test report."""
        report_lines = [
            "\n",
            "=" * 70,
            " " * 20 + "RENTRADAR TEST REPORT",
            "=" * 70,
            f"Generated: {self.results['timestamp']}",
            f"Project: {self.project_root}",
            "",
            "=" * 70,
            " SUMMARY",
            "=" * 70,
        ]

        # Overall summary
        total = self.results.get("total_tests", 0)
        passed = self.results.get("passed", 0)
        failed = self.results.get("failed", 0)
        skipped = self.results.get("skipped", 0)

        if total > 0:
            pass_rate = (passed / total) * 100
            report_lines.extend([
                f"Total Tests:  {total}",
                f"Passed:       {passed} ({pass_rate:.1f}%)",
                f"Failed:       {failed}",
                f"Skipped:      {skipped}",
                "",
            ])

            # Status indicator
            if failed == 0:
                report_lines.append("✓ ALL TESTS PASSED")
            else:
                report_lines.append(f"✗ {failed} TEST(S) FAILED")

        # Backend tests
        if "backend" in self.results["suites"]:
            backend = self.results["suites"]["backend"]
            report_lines.extend([
                "",
                "=" * 70,
                " BACKEND TESTS",
                "=" * 70,
                f"Status:    {backend.get('status', 'unknown').upper()}",
                f"Duration:  {backend.get('elapsed', 0):.1f}s",
            ])

            if backend.get("status") == "completed":
                report_lines.extend([
                    f"Total:     {backend.get('total', 0)}",
                    f"Passed:    {backend.get('passed', 0)}",
                    f"Failed:    {backend.get('failed', 0)}",
                    f"Skipped:   {backend.get('skipped', 0)}",
                ])

                if backend.get("failed_tests"):
                    report_lines.extend([
                        "",
                        "Failed Tests:",
                    ])
                    for test in backend.get("failed_tests", [])[:10]:
                        report_lines.append(f"  ✗ {test}")

        # Docker validation
        if "docker" in self.results["suites"]:
            docker = self.results["suites"]["docker"]
            report_lines.extend([
                "",
                "=" * 70,
                " DOCKER VALIDATION",
                "=" * 70,
                f"Status: {docker.get('status', 'unknown').upper()}",
            ])

        # Frontend validation
        if "frontend" in self.results["suites"]:
            frontend = self.results["suites"]["frontend"]
            report_lines.extend([
                "",
                "=" * 70,
                " FRONTEND VALIDATION",
                "=" * 70,
                f"Status: {frontend.get('status', 'unknown').upper()}",
            ])

        # Code quality
        if "code_quality" in self.results["suites"]:
            cq = self.results["suites"]["code_quality"]
            report_lines.extend([
                "",
                "=" * 70,
                " CODE QUALITY",
                "=" * 70,
            ])

            for tool, result in cq.items():
                status = result.get("status", "unknown").upper()
                if status == "COMPLETED":
                    issues = result.get("issues", result.get("errors", 0))
                    report_lines.append(f"{tool.upper()}:  {status} ({issues} issues)")
                else:
                    report_lines.append(f"{tool.upper()}:  {status}")

        # Coverage
        if "coverage" in self.results["suites"]:
            cov = self.results["suites"]["coverage"]
            if cov.get("status") == "completed":
                report_lines.extend([
                    "",
                    "=" * 70,
                    " CODE COVERAGE",
                    "=" * 70,
                    f"Total Coverage: {cov.get('total_coverage', 0):.1f}%",
                ])

        # Recommendations
        report_lines.extend([
            "",
            "=" * 70,
            " RECOMMENDATIONS",
            "=" * 70,
        ])

        if failed > 0:
            report_lines.append("• Fix failing tests before deploying")
        if skipped > 0:
            report_lines.append("• Review and address skipped tests")

        if "coverage" in self.results["suites"]:
            cov = self.results["suites"]["coverage"]
            if cov.get("status") == "completed":
                coverage = cov.get("total_coverage", 0)
                if coverage < 80:
                    report_lines.append(f"• Improve test coverage (currently {coverage:.1f}%, target 80%)")

        report_lines.extend([
            "• Run security audits before production releases",
            "• Monitor performance metrics in production",
            "",
            "=" * 70,
        ])

        return "\n".join(report_lines)

    def run_all_tests(self) -> int:
        """Run all test suites."""
        print("\n" + "=" * 70)
        print(" " * 15 + "RENTRADAR COMPREHENSIVE TEST SUITE")
        print("=" * 70)

        start_time = time.time()

        # Run backend tests
        backend_result = self.run_backend_tests()
        self.results["suites"]["backend"] = backend_result

        if backend_result.get("status") == "completed":
            self.results["total_tests"] += backend_result.get("total", 0)
            self.results["passed"] += backend_result.get("passed", 0)
            self.results["failed"] += backend_result.get("failed", 0)
            self.results["skipped"] += backend_result.get("skipped", 0)

        # Run Docker validation
        docker_result = self.run_docker_validation()
        self.results["suites"]["docker"] = docker_result

        # Run frontend validation
        frontend_result = self.run_frontend_validation()
        self.results["suites"]["frontend"] = frontend_result

        # Run code quality checks
        quality_result = self.check_code_quality()
        self.results["suites"]["code_quality"] = quality_result

        # Collect coverage
        coverage_result = self.collect_coverage_metrics()
        self.results["suites"]["coverage"] = coverage_result

        # Generate and print report
        self.results["elapsed"] = time.time() - start_time

        report = self.generate_report()
        print(report)

        # Save report to file
        report_file = self.project_root / "test_report.txt"
        with open(report_file, 'w') as f:
            f.write(report)

        print(f"\n✓ Report saved to: {report_file}")

        # Return exit code
        return 0 if self.results["failed"] == 0 else 1


def main():
    """Main entry point."""
    runner = TestRunner()
    exit_code = runner.run_all_tests()
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
