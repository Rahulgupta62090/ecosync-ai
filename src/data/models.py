"""
Plain data classes for EcoSync platform.
These represent parsed/loaded data before it gets inserted into the database.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any
from decimal import Decimal


@dataclass
class WasteLog:
    """Represents one row of factory waste log data"""
    log_id: str
    facility_name: str
    production_line: str
    material_input: str
    output_good_kg: float
    waste_byproduct_kg: float
    material_type: str
    timestamp: datetime
    status: str = "Pending"


@dataclass
class Shipment:
    """Represents one shipment record"""
    shipment_id: str
    product_id: str
    origin_port: str
    destination_port: str
    carrier: str
    shipment_date: datetime
    expected_delivery: datetime
    actual_delivery: Optional[datetime]
    quantity: int
    weight_kg: float
    freight_cost: float
    insurance_cost: float
    customs_cost: float
    status: str
    delay_reason: Optional[str] = None


@dataclass
class InventoryItem:
    """Represents one inventory record"""
    sku: str
    product_id: str
    product_name: str
    category: str
    warehouse_location: str
    stock_quantity: int
    reorder_level: int
    reorder_quantity: int
    unit_cost: float
    last_restock_date: datetime
    lead_time_days: int
    supplier_id: str


@dataclass
class FinancialTransaction:
    """Represents one financial transaction record"""
    transaction_id: str
    transaction_date: datetime
    transaction_type: str
    category: str
    subcategory: Optional[str]
    amount: float
    currency: str = "USD"
    cost_center: Optional[str] = None
    business_unit: Optional[str] = None
    payment_method: Optional[str] = None
    vendor_id: Optional[str] = None
    notes: Optional[str] = None


@dataclass
class BuyerDemand:
    """Represents a registered buyer's demand for raw material/waste input"""
    demand_id: str
    company_name: str
    required_material: str
    monthly_quantity_kg: float
    max_price_per_kg: float
    location: str
    contact_email: str
    status: str = "Active"


@dataclass
class Deal:
    """Represents a circular-economy deal matched between waste producer and buyer"""
    deal_id: str
    waste_log_id: str
    buyer_demand_id: str
    facility_name: str
    buyer_name: str
    material_type: str
    quantity_kg: float
    agreed_price_per_kg: float
    total_value: float
    contract_terms: str
    status: str = "Pending_Approval"  # Pending_Approval, Approved, Rejected, Completed
    shipping_cost: float = 0.0
    logistics_carrier: str = "Flexport Logistics"
    escrow_status: str = "Unpaid"
    distance_km: float = 0.0
    created_at: Optional[datetime] = None



@dataclass
class ComplianceReport:
    """Represents an ESG / environmental compliance report"""
    report_id: str
    period_name: str
    total_waste_diverted_kg: float
    co2_emissions_avoided_kg: float
    landfill_tax_saved_usd: float
    circular_rate_percent: float
    summary: str
    details_json: Optional[str] = None
    created_at: Optional[datetime] = None


@dataclass
class AgentResult:
    """Standardized result container returned by agents"""
    agent_name: str
    query: str
    timestamp: datetime
    success: bool = True
    error: Optional[str] = None
    execution_time_ms: Optional[float] = None
    insights: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    raw_data: Optional[Any] = None

