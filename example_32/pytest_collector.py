"""
Provides a pytest plugin to collect detailed test results and error information
"""
import pytest
import re
import json
import os
import sys
from pathlib import Path

class ResultCollector:
    """
    A pytest plugin for capturing test results and detailed error information.
    
    This class captures all types of test failures and errors:
    1. Collection errors
    2. Setup errors
    3. Call phase errors (the actual test execution)
    4. Teardown errors
    
    Args:
        write_to_file: Whether to write results to a JSON file (default: True)
    """
    
    def __init__(self, write_to_file=True):
        self.test_results = {}
        self.error_details = {}
        self.write_to_file = write_to_file
    
    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_makereport(self, item, call):
        """
        Hook to capture test results and detailed error information.
        
        Captures errors during all test phases: setup, call, and teardown
        """
        outcome = yield
        result = outcome.get_result()
        # Record test status
        # If this is the call phase or if we don't have a result for this test yet
        if result.nodeid not in self.test_results or result.when == "call":
            self.test_results[result.nodeid] = "passed" if result.passed else "failed" if result.failed else "error"
            
        # Collect error details if test didn't pass
        if not result.passed:
            # Create or update error details for this test
            if result.nodeid not in self.error_details:
                self.error_details[result.nodeid] = {}
                
            self.error_details[result.nodeid] = {
                "status": "failed" if result.failed else "error",
                "phase": result.when,  # Record which phase (setup, call, teardown)
                "message": result.longrepr.reprcrash.message if result.longrepr and hasattr(result.longrepr, 'reprcrash') else "",
                "traceback": str(result.longrepr) if result.longrepr else "",
                "line_number": str(result.longrepr.reprcrash.lineno) if result.longrepr and hasattr(result.longrepr, 'reprcrash') else "",
                "file_path": result.longrepr.reprcrash.path if result.longrepr and hasattr(result.longrepr, 'reprcrash') else ""
            }
    
    @pytest.hookimpl(hookwrapper=True)
    def pytest_collectreport(self, report):
        """
        Hook to capture collection errors (e.g., import errors, syntax errors).
        """
        outcome = yield
        report = outcome.get_result()
        if hasattr(report, 'failed') and report.failed:
            # Create a unique node ID for the collection error
            nodeid = f"{report.nodeid or 'collection_error'}"
            # Record the collection error
            self.test_results[nodeid] = "error"
            
            # Extract line number from longrepr if possible
            line_number = ""
            traceback_text = str(report.longrepr) if hasattr(report, 'longrepr') else ""
            
            # Try to extract line number from traceback
            if traceback_text:
                # First try python file pattern
                line_match = re.search(r'\.py:(\d+):', traceback_text)
                if line_match:
                    line_number = line_match.group(1)
                else:
                    # Try standard pattern
                    line_match = re.search(r'line (\d+)', traceback_text)
                    if line_match:
                        line_number = line_match.group(1)
            
            # Collect detailed error information
            self.error_details[nodeid] = {
                "status": "error",  # Collection errors are treated as errors, not failures
                "phase": "collection",  # Add phase field for collection errors
                "message": str(report.longrepr) if hasattr(report, 'longrepr') and report.longrepr else "Collection error",
                "traceback": traceback_text,
                "line_number": line_number,
                "file_path": report.fspath.strpath if hasattr(report, 'fspath') else ""
            }
    
    def pytest_sessionfinish(self, session):
        """
        Hook called after the pytest session finishes.
        
        Writes the test results and error details to a file if write_to_file is True.
        """
        if self.write_to_file:
            # Write the test results and error details to a file
            results_file = Path("test_results.json")
            with open(results_file, "w") as f:
                json.dump({
                    "test_results": self.test_results,
                    "error_details": self.error_details
                }, f, indent=2)
            print(f"Wrote test results to {results_file}")

def main():
    """
    Main function to run tests and collect results.
    
    This function:
    1. Creates a ResultsCollector instance
    2. Runs pytest on tests in the 'tests' directory
    3. Writes results to test_results.json in the current directory
    
    Returns:
        Result from pytest.main(...)
    """
    # Create our collector instance with file writing enabled
    collector = ResultCollector(write_to_file=False)  # Don't write yet
    
    # Run pytest with the collector plugin
    print("Running tests with ResultsCollector...")
    result = pytest.main([
        'tests',  # Look for tests in the tests directory
        '-v',    # Verbose output
        "-p", "no:cacheprovider",  # Disable cache
        '-c', 'nothing',  # No config file
    ], plugins=[collector])
    
    # Manually write the results file to ensure it's in the right location
    if collector.test_results or collector.error_details:
        results_file = Path("test_results.json")
        with open(results_file, "w") as f:
            json.dump({
                "test_results": collector.test_results,
                "error_details": collector.error_details
            }, f, indent=2)
        print(f"Wrote test results to {results_file.absolute()}")
    
    success = result == pytest.ExitCode.OK
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
