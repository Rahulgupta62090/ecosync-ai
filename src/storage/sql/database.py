"""
Database connection and operations for EcoSync platform.
Supports both DuckDB (for local/analytics) and PostgreSQL (for production).
"""

import os
from typing import List, Optional, Dict, Any, Generator
from contextlib import contextmanager
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
import logging
import pandas as pd

from .models import Base, WasteLogDB, ShipmentDB, InventoryDB, FinancialTransactionDB, OrdersDB, BuyerDemandDB, DealDB, ComplianceReportDB
from src.data.models import WasteLog, Shipment, InventoryItem, FinancialTransaction, BuyerDemand, Deal, ComplianceReport

logger = logging.getLogger(__name__)


class DatabaseClient:
    """Database client for EcoSync"""

    def __init__(self, database_url: Optional[str] = None, echo: bool = False):
        """
        Initialize database connection, falling back gracefully to SQLite if PostgreSQL not available.
        """
        if database_url is None:
            database_url = os.getenv("DATABASE_URL")

        # Convert Render/Heroku postgres:// schema to SQLAlchemy postgresql:// schema
        if database_url and database_url.startswith("postgres://"):
            database_url = database_url.replace("postgres://", "postgresql://", 1)

        if not database_url or not database_url.startswith("postgresql"):
            logger.warning("No PostgreSQL database URL provided or invalid format. Defaulting to SQLite database!")
            self.is_sqlite = True
            self.engine = create_engine(
                "sqlite:///ecosync_fallback.db",
                connect_args={"check_same_thread": False}
            )
            self.SessionLocal = sessionmaker(
                autocommit=False,
                autoflush=False,
                bind=self.engine
            )
            self.create_tables()
            # Seed SQLite if empty
            try:
                self.seed_sqlite_fallback()
            except Exception as se:
                logger.error(f"Error seeding fallback database: {se}")
            return

        logger.info(f"Initializing database: {database_url.split('://')[0]}")

        # Extract username from connection string for schema authorization
        import re
        match = re.search(r'postgresql://([^:]+):', database_url)
        if not match:
            logger.warning("Could not extract username from PostgreSQL URL. Defaulting to SQLite!")
            self.is_sqlite = True
            self.engine = create_engine(
                "sqlite:///ecosync_fallback.db",
                connect_args={"check_same_thread": False}
            )
            self.SessionLocal = sessionmaker(
                autocommit=False,
                autoflush=False,
                bind=self.engine
            )
            self.create_tables()
            try:
                self.seed_sqlite_fallback()
            except Exception as se:
                logger.error(f"Error seeding fallback database: {se}")
            return

        self.pg_username = match.group(1)
        self.schema_name = "ecosync"  # Our custom schema

        # Set search_path to use our schema
        connect_args = {"options": f"-c search_path={self.schema_name},public"}
        logger.info(f"PostgreSQL: Will use schema '{self.schema_name}' with user '{self.pg_username}'")


        # Initialize database schema or fallback to SQLite
        try:
            # Create PostgreSQL engine
            self.engine = create_engine(
                database_url,
                echo=echo,
                pool_pre_ping=True,
                pool_size=10,
                max_overflow=20,
                connect_args=connect_args
            )
            # Quick ping to verify server connection
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))

            self.is_sqlite = False
            self.SessionLocal = sessionmaker(
                autocommit=False,
                autoflush=False,
                bind=self.engine
            )
            self.init_postgres_schema()
            self.create_tables()
        except Exception as e:
            logger.info("No active PostgreSQL connection detected. Initializing fallback SQLite database engine...")
            self.is_sqlite = True
            self.engine = create_engine(
                "sqlite:///ecosync_fallback.db",
                connect_args={"check_same_thread": False}
            )
            self.SessionLocal = sessionmaker(
                autocommit=False,
                autoflush=False,
                bind=self.engine
            )
            self.create_tables()
            # Seed SQLite if empty
            try:
                self.seed_sqlite_from_csv()
            except Exception as se:
                logger.warning(f"Could not seed SQLite fallback database: {se}")

    def seed_sqlite_from_csv(self):
        """Seed SQLite database with default waste logs and buyer demands if they do not exist"""
        with self.get_session() as session:
            # Check if logs already exist
            if session.query(WasteLogDB).count() > 0:
                return
            
            logger.info("Seeding SQLite fallback database from factory CSVs...")
            from src.data.ingestion.loaders import EcoSyncDataLoader
            loader = EcoSyncDataLoader()
            waste_logs = loader.load_factory_logs()
            buyer_demands = loader.load_buyer_demands()
            
            # Ingest waste logs
            for l in waste_logs:
                session.add(WasteLogDB(
                    log_id=l.log_id,
                    facility_name=l.facility_name,
                    production_line=l.production_line,
                    material_input=l.material_input,
                    output_good_kg=l.output_good_kg,
                    waste_byproduct_kg=l.waste_byproduct_kg,
                    material_type=l.material_type,
                    timestamp=l.timestamp,
                    status=l.status
                ))
            # Ingest buyer demands
            for b in buyer_demands:
                session.add(BuyerDemandDB(
                    demand_id=b.demand_id,
                    company_name=b.company_name,
                    required_material=b.required_material,
                    monthly_quantity_kg=b.monthly_quantity_kg,
                    max_price_per_kg=b.max_price_per_kg,
                    location=b.location
                ))
            session.commit()
            logger.info("✅ SQLite fallback database successfully seeded!")





    def init_postgres_schema(self):
        """Initialize PostgreSQL schema - create custom schema with proper authorization"""
        try:
            import psycopg2
            from psycopg2 import sql

            # Get connection parameters from engine URL
            url = self.engine.url

            # Connect using psycopg2 directly for schema creation
            conn = psycopg2.connect(
                host=url.host,
                port=url.port,
                database=url.database,
                user=url.username,
                password=url.password
            )
            cursor = conn.cursor()

            # Create schema with proper authorization (matching your working example)
            cursor.execute(
                sql.SQL("CREATE SCHEMA IF NOT EXISTS {} AUTHORIZATION {}").format(
                    sql.Identifier(self.schema_name),
                    sql.Identifier(self.pg_username)
                )
            )
            conn.commit()
            logger.info(f"✅ Created/confirmed schema '{self.schema_name}' with authorization '{self.pg_username}'")

            # Set search_path for this connection
            cursor.execute(
                sql.SQL("SET search_path TO {}, public").format(
                    sql.Identifier(self.schema_name)
                )
            )
            conn.commit()

            cursor.close()
            conn.close()

            # Now configure SQLAlchemy to use this schema
            Base.metadata.schema = self.schema_name
            logger.info(f"✅ Configured SQLAlchemy to use schema '{self.schema_name}'")

        except Exception as e:
            logger.error(f"❌ Failed to initialize PostgreSQL schema: {e}")
            raise

    def create_tables(self):
        """Create all tables"""
        logger.info("Creating database tables...")
        Base.metadata.create_all(bind=self.engine)
        logger.info("Tables created successfully")

    def drop_tables(self):
        """Drop all tables (use with caution!)"""
        logger.warning("Dropping all tables...")
        Base.metadata.drop_all(bind=self.engine)

    @contextmanager
    def get_session(self) -> Generator[Session, None, None]:
        """Get database session context manager"""
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Database session error: {e}")
            raise
        finally:
            session.close()

    # Bulk insert operations

    def insert_waste_logs(self, logs: List[WasteLog]) -> int:
        """Bulk insert waste logs"""
        logger.info(f"Inserting {len(logs)} waste logs...")

        with self.get_session() as session:
            db_logs = [
                WasteLogDB(
                    log_id=w.log_id,
                    facility_name=w.facility_name,
                    production_line=w.production_line,
                    material_input=w.material_input,
                    output_good_kg=w.output_good_kg,
                    waste_byproduct_kg=w.waste_byproduct_kg,
                    material_type=w.material_type,
                    timestamp=w.timestamp,
                    status=getattr(w, 'status', 'Pending')
                )
                for w in logs
            ]

            session.bulk_save_objects(db_logs)

        logger.info(f"✅ Inserted {len(logs)} waste logs")
        return len(logs)

    def insert_shipments(self, shipments: List[Shipment]) -> int:
        """Bulk insert shipments"""
        logger.info(f"Inserting {len(shipments)} shipments...")

        with self.get_session() as session:
            db_shipments = []
            for s in shipments:
                # Accept either dataclass-like objects or dicts
                sid = getattr(s, 'shipment_id', None) or (s.get('shipment_id') if isinstance(s, dict) else None)
                product_id = getattr(s, 'product_id', None) or (s.get('product_id') if isinstance(s, dict) else None)
                origin = getattr(s, 'origin_port', None) or (s.get('origin_port') or s.get('origin_location') if isinstance(s, dict) else None)
                destination = getattr(s, 'destination_port', None) or (s.get('destination_port') or s.get('destination_location') if isinstance(s, dict) else None)
                departure = getattr(s, 'shipment_date', None) or (s.get('shipment_date') if isinstance(s, dict) else None)
                arrival = getattr(s, 'actual_delivery', None) or (s.get('actual_delivery') or s.get('expected_delivery') if isinstance(s, dict) else None)
                status = getattr(s, 'status', None) or (s.get('status') if isinstance(s, dict) else None)
                delay = getattr(s, 'delay_reason', None) or (s.get('delay_reason') if isinstance(s, dict) else None)

                db_shipments.append(ShipmentDB(
                    shipment_id=str(sid or ""),
                    product_id=str(product_id or ""),
                    origin_port=str(origin or ""),
                    destination_port=str(destination or ""),
                    departure_date=pd.to_datetime(departure) if departure else None,
                    arrival_date=pd.to_datetime(arrival) if arrival else None,
                    status=str(status or ""),
                    delay_reason=delay
                ))

            session.bulk_save_objects(db_shipments)

        logger.info(f"✅ Inserted {len(shipments)} shipments")
        return len(shipments)

    def insert_inventory(self, inventory: List[InventoryItem]) -> int:
        """Bulk insert inventory"""
        logger.info(f"Inserting {len(inventory)} inventory items...")

        with self.get_session() as session:
            db_inventory = [
                InventoryDB(
                    sku=i.sku,
                    product_id=i.product_id,
                    product_name=i.product_name,
                    category=i.category,
                    warehouse_location=i.warehouse_location,
                    stock_quantity=i.stock_quantity,
                    reorder_level=i.reorder_level,
                    reorder_quantity=i.reorder_quantity,
                    unit_cost=i.unit_cost,
                    last_restock_date=i.last_restock_date,
                    lead_time_days=i.lead_time_days,
                    supplier_id=i.supplier_id
                )
                for i in inventory
            ]

            session.bulk_save_objects(db_inventory)

        logger.info(f"✅ Inserted {len(inventory)} inventory items")
        return len(inventory)

    def insert_transactions(self, transactions: List[FinancialTransaction]) -> int:
        """Bulk insert financial transactions"""
        logger.info(f"Inserting {len(transactions)} transactions...")

        with self.get_session() as session:
            db_transactions = [
                FinancialTransactionDB(
                    transaction_id=t.transaction_id,
                    transaction_date=t.transaction_date,
                    transaction_type=t.transaction_type,
                    category=t.category,
                    subcategory=t.subcategory,
                    amount=t.amount,
                    currency=t.currency,
                    cost_center=t.cost_center,
                    business_unit=t.business_unit,
                    payment_method=t.payment_method,
                    vendor_id=t.vendor_id,
                    notes=t.notes
                )
                for t in transactions
            ]

            session.bulk_save_objects(db_transactions)

        logger.info(f"✅ Inserted {len(transactions)} transactions")
        return len(transactions)

    def load_all_data(self, data: Dict[str, List[Any]], clear_existing: bool = False) -> Dict[str, int]:
        """
        Load all data from loaders.

        Args:
            data: Dictionary with data to load
            clear_existing: If True, clear all existing data before loading
        """
        counts = {}

        # Clear existing data if requested
        if clear_existing:
            logger.info("Clearing existing data before loading...")
            self.clear_all_data()

        # Use upsert for waste logs to handle duplicates
        if 'waste_logs' in data:
            counts['waste_logs'] = self.upsert_waste_logs(data['waste_logs'])

        if 'buyer_demands' in data:
            counts['buyer_demands'] = self.upsert_buyer_demands(data['buyer_demands'])

        # Insert orders if present
        if 'orders' in data:
            try:
                counts['orders'] = self.insert_orders(data['orders'])
            except Exception as e:
                logger.error(f"Failed to insert orders: {e}")

        # For other tables, use regular insert (they typically don't have duplicates)
        if 'shipments' in data:
            counts['shipments'] = self.insert_shipments(data['shipments'])

        if 'inventory' in data:
            counts['inventory'] = self.insert_inventory(data['inventory'])

        if 'transactions' in data:
            counts['transactions'] = self.insert_transactions(data['transactions'])

        return counts

    def insert_orders(self, orders: List[dict]) -> int:
        """Bulk insert orders from dict/list inputs"""
        logger.info(f"Inserting {len(orders)} orders...")
        db_orders = []
        for o in orders:
            try:
                # Accept dicts or objects
                if isinstance(o, dict):
                    od = o
                else:
                    # try to convert dataclass/model to dict
                    od = o.model_dump() if hasattr(o, 'model_dump') else getattr(o, '__dict__', dict(o))

                db_orders.append(OrdersDB(
                    order_id=str(od.get('order_id') or od.get('id') or ''),
                    order_date=pd.to_datetime(od.get('order_date')) if od.get('order_date') else None,
                    customer_id=str(od.get('customer_id', '')),
                    product_id=str(od.get('product_id', '')),
                    category=str(od.get('category', '')),
                    sub_category=str(od.get('sub_category', '')),
                    sale_price=float(od.get('sale_price', 0.0) or 0.0),
                    profit=float(od.get('profit', 0.0) or 0.0),
                    quantity=int(od.get('quantity', 0) or 0),
                    discount_percent=float(od.get('discount_percent', 0.0) or 0.0),
                    revenue=float(od.get('revenue', 0.0) or 0.0),
                    is_returned=bool(od.get('is_returned', False)),
                    ship_mode=str(od.get('ship_mode', '')),
                    segment=str(od.get('segment', '')),
                    region=str(od.get('region', '')),
                    state=str(od.get('state', '')),
                    city=str(od.get('city', '')),
                    postal_code=str(od.get('postal_code', '')),
                    expected_delivery=pd.to_datetime(od.get('expected_delivery')) if od.get('expected_delivery') else None,
                    actual_delivery=pd.to_datetime(od.get('actual_delivery')) if od.get('actual_delivery') else None
                ))
            except Exception as e:
                logger.debug(f"Skipping order due to error: {e}")

        with self.get_session() as session:
            session.bulk_save_objects(db_orders)

        logger.info(f"✅ Inserted {len(db_orders)} orders")
        return len(db_orders)

    # Query operations

    def execute_query(self, query: str, params: Optional[Dict] = None) -> List[Dict]:
        """Execute raw SQL query"""
        with self.get_session() as session:
            result = session.execute(text(query), params or {})
            return [dict(row._mapping) for row in result]

    def upsert_buyer_demands(self, demands: List[BuyerDemand]) -> int:
        """Insert buyer demands, skipping duplicates"""
        logger.info(f"Upserting {len(demands)} buyer demands...")
        with self.get_session() as session:
            existing_ids = {row[0] for row in session.query(BuyerDemandDB.demand_id).all()}
            new_demands = [d for d in demands if d.demand_id not in existing_ids]
            db_demands = [
                BuyerDemandDB(
                    demand_id=d.demand_id,
                    company_name=d.company_name,
                    required_material=d.required_material,
                    monthly_quantity_kg=d.monthly_quantity_kg,
                    max_price_per_kg=d.max_price_per_kg,
                    location=d.location,
                    contact_email=d.contact_email,
                    status=getattr(d, 'status', 'Active')
                )
                for d in new_demands
            ]
            session.bulk_save_objects(db_demands)
        logger.info(f"✅ Upserted {len(db_demands)} buyer demands")
        return len(db_demands)

    def insert_deal(self, deal: Deal) -> DealDB:
        """Insert a proposed deal"""
        with self.get_session() as session:
            db_deal = DealDB(
                deal_id=deal.deal_id,
                waste_log_id=deal.waste_log_id,
                buyer_demand_id=deal.buyer_demand_id,
                facility_name=deal.facility_name,
                buyer_name=deal.buyer_name,
                material_type=deal.material_type,
                quantity_kg=deal.quantity_kg,
                agreed_price_per_kg=deal.agreed_price_per_kg,
                total_value=deal.total_value,
                contract_terms=deal.contract_terms,
                status=deal.status or "Pending_Approval",
                shipping_cost=deal.shipping_cost or 0.0,
                logistics_carrier=deal.logistics_carrier or "Flexport Logistics",
                escrow_status=deal.escrow_status or "Unpaid",
                distance_km=deal.distance_km or 0.0
            )
            session.add(db_deal)
            session.commit()
            logger.info(f"✅ Deal {deal.deal_id} created")
            return db_deal

    def update_deal_status(self, deal_id: str, new_status: str) -> bool:
        """Update deal approval status (e.g., Pending_Approval -> Approved)"""
        with self.get_session() as session:
            deal = session.query(DealDB).filter(DealDB.deal_id == deal_id).first()
            if deal:
                deal.status = new_status
                session.commit()
                logger.info(f"✅ Updated deal {deal_id} status to '{new_status}'")
                return True
            return False

    def save_compliance_report(self, report: ComplianceReport) -> ComplianceReportDB:
        """Save compliance report"""
        with self.get_session() as session:
            db_report = ComplianceReportDB(
                report_id=report.report_id,
                period_name=report.period_name,
                total_waste_diverted_kg=report.total_waste_diverted_kg,
                co2_emissions_avoided_kg=report.co2_emissions_avoided_kg,
                landfill_tax_saved_usd=report.landfill_tax_saved_usd,
                circular_rate_percent=report.circular_rate_percent,
                summary=report.summary,
                details_json=report.details_json
            )
            session.add(db_report)
            session.commit()
            logger.info(f"✅ Saved compliance report {report.report_id}")
            return db_report

    def get_all_deals(self) -> List[Dict[str, Any]]:
        """Fetch all deals"""
        with self.get_session() as session:
            deals = session.query(DealDB).all()
            return [
                {
                    "id": d.id,
                    "deal_id": d.deal_id,
                    "waste_log_id": d.waste_log_id,
                    "buyer_demand_id": d.buyer_demand_id,
                    "facility_name": d.facility_name,
                    "buyer_name": d.buyer_name,
                    "material_type": d.material_type,
                    "quantity_kg": d.quantity_kg,
                    "agreed_price_per_kg": d.agreed_price_per_kg,
                    "total_value": d.total_value,
                    "contract_terms": d.contract_terms,
                    "status": d.status,
                    "shipping_cost": d.shipping_cost,
                    "logistics_carrier": d.logistics_carrier,
                    "escrow_status": d.escrow_status,
                    "distance_km": d.distance_km,
                    "created_at": d.created_at.isoformat() if d.created_at else None
                }
                for d in deals
            ]


    def get_all_waste_logs(self) -> List[Dict[str, Any]]:
        """Fetch all waste logs"""
        with self.get_session() as session:
            logs = session.query(WasteLogDB).all()
            return [
                {
                    "log_id": l.log_id,
                    "facility_name": l.facility_name,
                    "production_line": l.production_line,
                    "material_input": l.material_input,
                    "output_good_kg": l.output_good_kg,
                    "waste_byproduct_kg": l.waste_byproduct_kg,
                    "material_type": l.material_type,
                    "timestamp": l.timestamp.isoformat() if l.timestamp else None,
                    "status": l.status
                }
                for l in logs
            ]

    def get_all_buyer_demands(self) -> List[Dict[str, Any]]:
        """Fetch all buyer demands"""
        with self.get_session() as session:
            demands = session.query(BuyerDemandDB).all()
            return [
                {
                    "demand_id": d.demand_id,
                    "company_name": d.company_name,
                    "required_material": d.required_material,
                    "monthly_quantity_kg": d.monthly_quantity_kg,
                    "max_price_per_kg": d.max_price_per_kg,
                    "location": d.location,
                    "contact_email": d.contact_email,
                    "status": d.status
                }
                for d in demands
            ]

    def get_all_compliance_reports(self) -> List[Dict[str, Any]]:
        """Fetch all compliance reports"""
        with self.get_session() as session:
            reports = session.query(ComplianceReportDB).all()
            return [
                {
                    "report_id": r.report_id,
                    "period_name": r.period_name,
                    "total_waste_diverted_kg": r.total_waste_diverted_kg,
                    "co2_emissions_avoided_kg": r.co2_emissions_avoided_kg,
                    "landfill_tax_saved_usd": r.landfill_tax_saved_usd,
                    "circular_rate_percent": r.circular_rate_percent,
                    "summary": r.summary,
                    "details_json": r.details_json,
                    "created_at": r.created_at.isoformat() if r.created_at else None
                }
                for r in reports
            ]

    def get_table_counts(self) -> Dict[str, int]:
        """Get row counts for all tables"""
        with self.get_session() as session:
            return {
                'waste_logs': session.query(WasteLogDB).count(),
                'buyer_demands': session.query(BuyerDemandDB).count(),
                'deals': session.query(DealDB).count(),
                'compliance_reports': session.query(ComplianceReportDB).count()
            }

    def clear_all_data(self):
        """Clear all data (keep schema)"""
        logger.warning("Clearing all data from database...")
        with self.get_session() as session:
            session.query(ComplianceReportDB).delete()
            session.query(DealDB).delete()
            session.query(BuyerDemandDB).delete()
            session.query(WasteLogDB).delete()
            session.query(FinancialTransactionDB).delete()
            session.query(InventoryDB).delete()
            session.query(ShipmentDB).delete()
        logger.info("✅ All data cleared")


    def has_data(self) -> bool:
        """Check if database has any data"""
        counts = self.get_table_counts()
        return any(count > 0 for count in counts.values())

    def upsert_waste_logs(self, logs: List[WasteLog]) -> int:
        """Insert waste logs, skipping duplicates"""
        logger.info(f"Upserting {len(logs)} waste logs...")

        # Deduplicate by log_id (keep last occurrence)
        unique_logs = {}
        for w in logs:
            unique_logs[w.log_id] = w

        logger.info(f"Deduplicated to {len(unique_logs)} unique logs")

        # Get existing log_ids to skip
        existing_ids = set()
        with self.get_session() as session:
            result = session.query(WasteLogDB.log_id).all()
            existing_ids = {row[0] for row in result}

        logger.info(f"Found {len(existing_ids)} existing logs in database")

        # Filter out existing logs
        new_logs = [w for w in unique_logs.values() if w.log_id not in existing_ids]

        if not new_logs:
            logger.info("No new logs to insert")
            return 0

        logger.info(f"Inserting {len(new_logs)} new logs...")

        # Batch insert for better performance
        batch_size = 1000
        inserted = 0

        with self.get_session() as session:
            for i in range(0, len(new_logs), batch_size):
                batch = new_logs[i:i + batch_size]
                db_logs = [
                    WasteLogDB(
                        log_id=w.log_id,
                        facility_name=w.facility_name,
                        production_line=w.production_line,
                        material_input=w.material_input,
                        output_good_kg=w.output_good_kg,
                        waste_byproduct_kg=w.waste_byproduct_kg,
                        material_type=w.material_type,
                        timestamp=w.timestamp,
                        status=getattr(w, 'status', 'Pending')
                    )
                    for w in batch
                ]
                session.bulk_save_objects(db_logs)
                session.flush()  # Commit this batch
                inserted += len(batch)
                logger.info(f"Inserted batch {i // batch_size + 1}: {inserted}/{len(new_logs)} logs")

        logger.info(f"✅ Upserted {inserted} new logs (skipped {len(logs) - inserted} duplicates)")
        return inserted

    def close(self):
        """Close database connection"""
        self.engine.dispose()
        logger.info("Database connection closed")