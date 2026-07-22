from datetime import datetime
from typing import Optional

from sqlalchemy import Column, Integer, String, Float, DateTime, Text, Boolean
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class WasteLogDB(Base):
    __tablename__ = 'waste_logs'
    id = Column(Integer, primary_key=True, autoincrement=True)
    log_id = Column(String(128), unique=True, nullable=False)
    facility_name = Column(String(255))
    production_line = Column(String(255))
    material_input = Column(String(255))
    output_good_kg = Column(Float)
    waste_byproduct_kg = Column(Float)
    material_type = Column(String(128))
    timestamp = Column(DateTime, default=datetime.utcnow)
    status = Column(String(64), default='Pending')


class BuyerDemandDB(Base):
    __tablename__ = 'buyer_demands'
    id = Column(Integer, primary_key=True, autoincrement=True)
    demand_id = Column(String(128), unique=True, nullable=False)
    company_name = Column(String(255))
    required_material = Column(String(128))
    monthly_quantity_kg = Column(Float)
    max_price_per_kg = Column(Float)
    location = Column(String(255))
    contact_email = Column(String(255))
    status = Column(String(64), default='Active')


class DealDB(Base):
    __tablename__ = 'deals'
    id = Column(Integer, primary_key=True, autoincrement=True)
    deal_id = Column(String(128), unique=True, nullable=False)
    waste_log_id = Column(String(128))
    buyer_demand_id = Column(String(128))
    facility_name = Column(String(255))
    buyer_name = Column(String(255))
    material_type = Column(String(128))
    quantity_kg = Column(Float)
    agreed_price_per_kg = Column(Float)
    total_value = Column(Float)
    contract_terms = Column(Text)
    status = Column(String(64), default='Pending_Approval')  # Pending_Approval, Approved, Rejected, Completed
    shipping_cost = Column(Float, default=0.0)
    logistics_carrier = Column(String(128), default="Flexport Logistics")
    escrow_status = Column(String(64), default="Unpaid")
    distance_km = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)



class ComplianceReportDB(Base):
    __tablename__ = 'compliance_reports'
    id = Column(Integer, primary_key=True, autoincrement=True)
    report_id = Column(String(128), unique=True, nullable=False)
    period_name = Column(String(128))
    total_waste_diverted_kg = Column(Float)
    co2_emissions_avoided_kg = Column(Float)
    landfill_tax_saved_usd = Column(Float)
    circular_rate_percent = Column(Float)
    summary = Column(Text)
    details_json = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


class ShipmentDB(Base):
    __tablename__ = 'shipments'
    id = Column(Integer, primary_key=True, autoincrement=True)
    shipment_id = Column(String(128), unique=True, nullable=False)
    product_id = Column(String(128))
    origin_port = Column(String(128))
    destination_port = Column(String(128))
    departure_date = Column(DateTime)
    arrival_date = Column(DateTime)
    shipment_date = Column(DateTime)
    expected_delivery = Column(DateTime)
    actual_delivery = Column(DateTime)
    status = Column(String(64), default='In Transit')
    delay_reason = Column(Text)


class OrdersDB(Base):
    __tablename__ = 'orders'
    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String(128), unique=True, nullable=False)
    order_date = Column(DateTime)
    customer_id = Column(String(128))
    product_id = Column(String(128))
    category = Column(String(128))
    sub_category = Column(String(128))
    sale_price = Column(Float)
    profit = Column(Float)
    quantity = Column(Integer)
    discount_percent = Column(Float)
    revenue = Column(Float)
    is_returned = Column(Boolean)
    ship_mode = Column(String(64))
    segment = Column(String(128))
    region = Column(String(128))
    state = Column(String(128))
    city = Column(String(128))
    postal_code = Column(String(32))
    expected_delivery = Column(DateTime)
    actual_delivery = Column(DateTime)


class InventoryDB(Base):
    __tablename__ = 'inventory'
    id = Column(Integer, primary_key=True, autoincrement=True)
    sku = Column(String(128), unique=True, nullable=False)
    product_id = Column(String(128))
    product_name = Column(String(255))
    category = Column(String(128))
    warehouse_location = Column(String(255))
    stock_quantity = Column(Integer, default=0)
    reorder_level = Column(Integer)
    reorder_quantity = Column(Integer)
    unit_cost = Column(Float)
    last_restock_date = Column(DateTime)
    lead_time_days = Column(Integer)
    supplier_id = Column(String(128))


class FinancialTransactionDB(Base):
    __tablename__ = 'financial_transactions'
    id = Column(Integer, primary_key=True, autoincrement=True)
    transaction_id = Column(String(128), unique=True, nullable=False)
    transaction_date = Column(DateTime)
    transaction_type = Column(String(64))
    category = Column(String(128))
    subcategory = Column(String(128))
    amount = Column(Float)
    currency = Column(String(8))
    cost_center = Column(String(128))
    business_unit = Column(String(128))
    payment_method = Column(String(64))
    vendor_id = Column(String(128))
    notes = Column(Text)


class AgentExecutionLog(Base):
    __tablename__ = 'agent_execution_logs'
    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_name = Column(String(128))
    started_at = Column(DateTime, default=datetime.utcnow)
    finished_at = Column(DateTime)
    status = Column(String(64))
    details = Column(Text)


class ReportArchive(Base):
    __tablename__ = 'report_archive'
    id = Column(Integer, primary_key=True, autoincrement=True)
    report_name = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)
    content = Column(Text)


class AlertLog(Base):
    __tablename__ = 'alert_logs'
    id = Column(Integer, primary_key=True, autoincrement=True)
    level = Column(String(32))
    message = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

