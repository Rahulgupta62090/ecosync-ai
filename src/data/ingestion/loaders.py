from pathlib import Path
from typing import List, Dict, Any
import pandas as pd
from datetime import datetime
import logging

from ..models import WasteLog, BuyerDemand, Shipment, InventoryItem, FinancialTransaction

logger = logging.getLogger(__name__)


class EcoSyncDataLoader:
    """Loads CSV data for EcoSync AI and converts it to dataclass models."""

    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)

    def load_factory_logs(self) -> List[WasteLog]:
        csv_path = self.data_dir / "factory_logs.csv"
        if not csv_path.exists():
            logger.warning(f"File not found: {csv_path}")
            return []

        try:
            df = pd.read_csv(csv_path)
            if df.empty:
                return []
        except pd.errors.EmptyDataError:
            return []

        records: List[WasteLog] = []
        for _, row in df.iterrows():
            ts = row.get("timestamp")
            if pd.isna(ts):
                timestamp = datetime.utcnow()
            else:
                try:
                    timestamp = pd.to_datetime(ts).to_pydatetime()
                except Exception:
                    timestamp = datetime.utcnow()

            wl = WasteLog(
                log_id=str(row.get("log_id", "")),
                facility_name=str(row.get("facility_name", "")),
                production_line=str(row.get("production_line", "")),
                material_input=str(row.get("material_input", "")),
                output_good_kg=float(row.get("output_good_kg", 0.0) or 0.0),
                waste_byproduct_kg=float(row.get("waste_byproduct_kg", 0.0) or 0.0),
                material_type=str(row.get("material_type", "")),
                timestamp=timestamp,
                status=str(row.get("status", "Pending") or "Pending")
            )
            records.append(wl)

        return records

    def load_buyer_demands(self) -> List[BuyerDemand]:
        csv_path = self.data_dir / "buyer_demands.csv"
        if not csv_path.exists():
            return []

        try:
            df = pd.read_csv(csv_path)
            if df.empty:
                return []
        except pd.errors.EmptyDataError:
            return []

        demands: List[BuyerDemand] = []
        for _, row in df.iterrows():
            bd = BuyerDemand(
                demand_id=str(row.get("demand_id", "")),
                company_name=str(row.get("company_name", "")),
                required_material=str(row.get("required_material", "")),
                monthly_quantity_kg=float(row.get("monthly_quantity_kg", 0.0) or 0.0),
                max_price_per_kg=float(row.get("max_price_per_kg", 0.0) or 0.0),
                location=str(row.get("location", "")),
                contact_email=str(row.get("contact_email", "")),
                status=str(row.get("status", "Active") or "Active")
            )
            demands.append(bd)

        return demands

    def load_all(self) -> Dict[str, List[Any]]:
        """Return all EcoSync datasets"""
        waste_logs = self.load_factory_logs()
        buyer_demands = self.load_buyer_demands()

        return {
            "waste_logs": waste_logs,
            "buyer_demands": buyer_demands
        }


# Backward compatibility alias for legacy scripts
EcoSyncDataLoader = EcoSyncDataLoader
