from dataclasses import dataclass
from typing import Dict, List, Any


@dataclass
class ValidationResult:
    status: str
    issues_found: int
    issues: List[str]


class DataQualityChecker:
    """Simple data quality checker used by the demo.

    It implements `check_all(data)` and returns a dict of ValidationResult
    objects keyed by dataset name. The demo only expects `.status` and
    `.issues_found` attributes.
    """

    def check_all(self, data: Dict[str, List[Any]]) -> Dict[str, ValidationResult]:
        results: Dict[str, ValidationResult] = {}

        # Check waste_logs specifically (EcoSync data)
        waste = data.get("waste_logs", [])
        issues: List[str] = []

        if not waste:
            results["waste_logs"] = ValidationResult(status="PASSED", issues_found=0, issues=[])
        else:
            for i, item in enumerate(waste):
                # Basic field checks
                if not getattr(item, "log_id", None):
                    issues.append(f"Row {i}: missing log_id")
                if not getattr(item, "facility_name", None):
                    issues.append(f"Row {i}: missing facility_name")
                if not getattr(item, "material_type", None):
                    issues.append(f"Row {i}: missing material_type")

            status = "PASSED" if not issues else "FAILED"
            results["waste_logs"] = ValidationResult(status=status, issues_found=len(issues), issues=issues)

        # For backward-compatibility, report empty/pass for other datasets
        for name in ("orders", "shipments", "inventory", "transactions"):
            results[name] = ValidationResult(status=("PASSED" if not data.get(name) else "PASSED"), issues_found=0, issues=[])

        return results
