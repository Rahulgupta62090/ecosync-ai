"""
EcoSync AI — Industrial Waste Management & Circular-Economy Multi-Agent Platform Demo
"""

import os
import sys
import argparse
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Set UTF-8 encoding for Windows console compatibility
if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

# Ensure OpenAI API key is present
if not os.getenv("OPENAI_API_KEY"):
    print("❌ ERROR: OPENAI_API_KEY not found in environment variables.")
    print("Please add OPENAI_API_KEY to your .env file.")
    sys.exit(1)

# Add root directory to sys.path
sys.path.insert(0, str(Path(__file__).parent))

from src.data.ingestion.loaders import EcoSyncDataLoader
from src.storage.sql.database import DatabaseClient
from src.storage.vector.chromadb_client import EcoSyncVectorStore
from src.agents import (
    AgentRegistry,
    IngestionAgent,
    MarketplaceAgent,
    ComplianceAgent
)
from src.supervisor.orchestrator import SupervisorAgent


def print_section(title: str):
    print(f"\n{'=' * 80}")
    print(f"  {title}")
    print(f"{'=' * 80}\n")


def print_result(agent_name: str, result):
    print(f"\n📋 Results from {agent_name}:")
    print(f"{'─' * 80}")
    print(f"✅ Success: {result.success}")
    if result.execution_time_ms:
        print(f"⏱️  Execution time: {result.execution_time_ms:.2f}ms")

    if result.insights:
        print(f"\n💡 Insights:")
        for insight in result.insights[:5]:
            print(f"   {insight}")

    if result.recommendations:
        print(f"\n🎯 Recommendations:")
        for rec in result.recommendations[:3]:
            print(f"   • {rec}")

    if result.metrics:
        print(f"\n📊 Key Metrics:")
        for key, value in result.metrics.items():
            print(f"   • {key}: {value}")

    print(f"{'─' * 80}")


def main():
    parser = argparse.ArgumentParser(description="EcoSync AI Multi-Agent Platform Demo")
    parser.add_argument("--reload", action="store_true", help="Reload fresh data into PostgreSQL")
    parser.add_argument("--skip-data", action="store_true", help="Skip data loading")
    args = parser.parse_args()

    print_section("🌱 EcoSync AI — Circular Economy & Industrial Waste Platform")

    # PostgreSQL Connection
    postgres_user = os.getenv("POSTGRES_USER", "ecosync")
    postgres_password = os.getenv("POSTGRES_PASSWORD", "ecosync123")
    postgres_db = os.getenv("POSTGRES_DB", "ecosync")
    postgres_host = os.getenv("POSTGRES_HOST", "127.0.0.1")
    postgres_port = os.getenv("POSTGRES_PORT", "5432")


    database_url = f"postgresql://{postgres_user}:{postgres_password}@{postgres_host}:{postgres_port}/{postgres_db}"
    print(f"📊 Connecting to PostgreSQL: {postgres_host}:{postgres_port}/{postgres_db}")

    db = DatabaseClient(database_url=database_url)
    print("✅ Connected to PostgreSQL successfully!")

    vector_store = EcoSyncVectorStore()

    # Step 1: Load Data
    print_section("📥 STEP 1: Ingesting Industrial Waste & Buyer Demand Data")
    data_dir = Path("data")
    loader = EcoSyncDataLoader(data_dir=str(data_dir))
    data = loader.load_all()

    if args.reload:
        print("🗑️  Reloading all data (--reload flag)...")
        db.clear_all_data()

    counts = db.load_all_data(data)
    print("✅ Current Database Record Counts:")
    for table, count in db.get_table_counts().items():
        print(f"   • {table}: {count} records")

    # Step 2: Initialize Agents
    print_section("🤖 STEP 2: Initializing Specialized Waste Management Agents")

    registry = AgentRegistry()

    ingestion_agent = IngestionAgent(db_client=db, vector_store=vector_store)
    registry.register(ingestion_agent)
    print(f"✅ Ingestion Agent ('The Detective'): Flagging upcoming/produced industrial waste")

    marketplace_agent = MarketplaceAgent(db_client=db, vector_store=vector_store)
    registry.register(marketplace_agent)
    print(f"✅ Marketplace Agent ('The Matchmaker'): Matching waste to buyer demand & drafting contracts")

    compliance_agent = ComplianceAgent(db_client=db, vector_store=vector_store)
    registry.register(compliance_agent)
    print(f"✅ Compliance Agent ('The Accountant'): CO2 savings & ESG audit report generation")

    # Step 3: Test Individual Agent Pipeline
    print_section("🧪 STEP 3: Executing Agent Workflow Pipeline")

    print("\n1️⃣ Running Ingestion Agent ('The Detective')...")
    ing_res = ingestion_agent.execute("Scan factory production logs and flag waste streams")
    print_result("Ingestion Agent", ing_res)

    print("\n2️⃣ Running Marketplace Agent ('The Matchmaker')...")
    mkt_res = marketplace_agent.execute("Match flagged waste to buyers and draft contracts", context={"ingestion_agent_result": ing_res})
    print_result("Marketplace Agent", mkt_res)

    print("\n3️⃣ Running Compliance Agent ('The Accountant')...")
    comp_res = compliance_agent.execute("Calculate carbon emissions saved and generate ESG report")
    print_result("Compliance Agent", comp_res)

    # Step 4: Test Supervisor Orchestration
    print_section("🎯 STEP 4: Supervisor Multi-Agent Orchestration")

    supervisor = SupervisorAgent(agent_registry=registry)
    sup_res = supervisor.execute("Run complete circular economy workflow: detect waste, match buyers, and generate ESG compliance report")

    if sup_res.get('final_report'):
        print("\n📄 Executive Report Summary:")
        print(sup_res['final_report'][:1500])

    print_section("🎉 EcoSync AI Demo Completed Successfully!")


if __name__ == "__main__":
    main()
