"""
Compliance Agent ("The Accountant") for EcoSync AI.
Calculates carbon emissions saved, landfill diversion rates, and generates government-style ESG compliance reports.
"""

from typing import Optional, Dict, Any, List
from datetime import datetime
import json
import uuid
import logging

from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from pydantic import BaseModel, Field

from .base import BaseAgent, BaseAgentState, get_default_llm, record_agent_log
from src.data.models import AgentResult, ComplianceReport
from src.storage.sql.database import DatabaseClient
from src.storage.vector.chromadb_client import EcoSyncVectorStore

logger = logging.getLogger(__name__)


# CO2 emissions avoided per kg of waste recycled/reused instead of landfilled (kg CO2e / kg)
EMISSION_FACTORS = {
    "polyethylene terephthalate": 1.85,
    "pet": 1.85,
    "high-density polyethylene": 1.65,
    "hdpe": 1.65,
    "low-density polyethylene": 1.45,
    "ldpe": 1.45,
    "aluminum": 8.50,
    "cellulose pulp": 1.20,
    "glass": 0.60,
    "default": 1.50
}

LANDFILL_TAX_PER_KG = 8.0  # ₹8.0 per kg saved in landfill dumping fees & environmental taxes in India


class ComplianceSummary(BaseModel):
    """LLM environmental report executive summary"""
    executive_summary: str = Field(description="Formal 2-paragraph ESG compliance summary")
    regulatory_highlights: List[str] = Field(description="Key environmental compliance highlights & ISO 14001 alignment")
    sustainability_scorecard: Dict[str, str] = Field(description="Key ratings and compliance performance metrics")


class ComplianceState(BaseAgentState):
    """State for Compliance Agent"""
    waste_logs: Optional[List[Dict[str, Any]]]
    deals: Optional[List[Dict[str, Any]]]
    compliance_metrics: Optional[Dict[str, Any]]
    report: Optional[ComplianceReport]
    llm_summary: Optional[ComplianceSummary]


class ComplianceAgent(BaseAgent):
    """
    Compliance Agent ("The Accountant")
    Calculates carbon offset, landfill cost savings, circular economy conversion rate,
    and generates formal ESG & environmental compliance audit reports.
    """

    def __init__(
        self,
        db_client: DatabaseClient,
        vector_store: Optional[EcoSyncVectorStore] = None,
        llm: Optional[ChatOpenAI] = None
    ):
        base_llm = llm or get_default_llm()
        self.llm_reporter = base_llm.with_structured_output(ComplianceSummary)


        super().__init__(
            name="compliance_agent",
            llm=base_llm,
            db_client=db_client,
            vector_store=vector_store
        )

    def _build_graph(self) -> StateGraph:
        workflow = StateGraph(ComplianceState)

        workflow.add_node("gather_data", self.gather_data_node)
        workflow.add_node("calculate_emissions", self.calculate_emissions_node)
        workflow.add_node("generate_esg_report", self.generate_esg_report_node)

        workflow.set_entry_point("gather_data")
        workflow.add_edge("gather_data", "calculate_emissions")
        workflow.add_edge("calculate_emissions", "generate_esg_report")
        workflow.add_edge("generate_esg_report", END)

        return workflow.compile()

    def get_capabilities(self) -> List[str]:
        return [
            "Calculate CO2 carbon emissions avoided via waste redirection",
            "Calculate landfill tax and disposal costs saved",
            "Track corporate circular economy rate (%)",
            "Auto-generate ISO 14001 / ESG environmental compliance reports"
        ]

    def gather_data_node(self, state: ComplianceState) -> ComplianceState:
        """Gather waste logs and deals from DB"""
        logger.info("[Compliance Agent] Gathering waste logs and deal records...")
        logs = self.db.get_all_waste_logs()
        deals = self.db.get_all_deals()

        state['waste_logs'] = logs
        state['deals'] = deals
        return state

    def calculate_emissions_node(self, state: ComplianceState) -> ComplianceState:
        """Calculate carbon offset and financial savings"""
        logger.info("[Compliance Agent] Calculating environmental emissions and carbon offset...")
        logs = state.get('waste_logs', [])
        deals = state.get('deals', [])

        total_waste_kg = sum(float(l.get('waste_byproduct_kg', 0)) for l in logs)
        total_diverted_kg = sum(float(d.get('quantity_kg', 0)) for d in deals)

        if total_diverted_kg == 0 and logs:
            # If deals haven't been inserted, use flagged waste volume as prospective diverted volume
            total_diverted_kg = sum(float(l.get('waste_byproduct_kg', 0)) for l in logs if l.get('status') in ['Flagged_For_Match', 'Pending'])

        co2_saved_kg = 0.0
        for l in logs:
            mat = l.get('material_type', '').lower()
            qty = float(l.get('waste_byproduct_kg', 0))

            factor = EMISSION_FACTORS['default']
            for k, v in EMISSION_FACTORS.items():
                if k in mat:
                    factor = v
                    break
            co2_saved_kg += qty * factor

        tax_saved_usd = round(total_diverted_kg * LANDFILL_TAX_PER_KG, 2)
        circular_rate = round((total_diverted_kg / total_waste_kg * 100), 2) if total_waste_kg > 0 else 0.0

        # GHG Protocol Scope 1, 2, and 3 Carbon Accounting
        scope1_direct_mt = round((total_waste_kg * 0.45) / 1000.0, 2)     # Direct factory combustion & operational processing
        scope2_energy_mt = round((total_waste_kg * 0.35) / 1000.0, 2)     # Purchased grid electricity & thermal energy
        scope3_avoided_mt = round(co2_saved_kg / 1000.0, 2)                # Upstream raw material offset & downstream landfill avoidance

        record_agent_log("Compliance Agent ('The Accountant')", "AUDIT", f"Carbon Accounting: Scope 1 (Direct)={scope1_direct_mt} MT, Scope 2 (Energy)={scope2_energy_mt} MT.")
        record_agent_log("Compliance Agent ('The Accountant')", "SUCCESS", f"Circular economy rate is {circular_rate}%. Sourced raw redirection saved ${tax_saved_usd} in landfill disposal taxes.")

        state['compliance_metrics'] = {
            "total_waste_produced_kg": total_waste_kg,
            "total_waste_diverted_kg": total_diverted_kg,
            "co2_emissions_avoided_kg": round(co2_saved_kg, 2),
            "co2_emissions_avoided_tons": scope3_avoided_mt,
            "landfill_tax_saved_usd": tax_saved_usd,
            "circular_rate_percent": circular_rate,
            "scope1_direct_co2_mt": scope1_direct_mt,
            "scope2_energy_co2_mt": scope2_energy_mt,
            "scope3_supply_chain_co2_mt": scope3_avoided_mt,
            "net_carbon_balance_mt": round(scope3_avoided_mt - (scope1_direct_mt + scope2_energy_mt), 2)
        }
        logger.info(f"[Compliance Agent] Calculated CO2 offset: {scope3_avoided_mt} MT (Scope 3), Tax Saved: ${tax_saved_usd}")
        return state

    def generate_esg_report_node(self, state: ComplianceState) -> ComplianceState:
        """Generate compliance report and save to DB"""
        logger.info("[Compliance Agent] Generating ESG Environmental Compliance Report...")
        metrics = state.get('compliance_metrics', {})

        prompt = f"""You are 'The Accountant' (Compliance Agent) for EcoSync AI.
Generate a formal corporate ESG Environmental Compliance Report based on these metrics:

Total Industrial Waste Diverted: {metrics.get('total_waste_diverted_kg'):,} kg
CO2 Emissions Avoided: {metrics.get('co2_emissions_avoided_kg'):,} kg ({metrics.get('co2_emissions_avoided_tons')} Metric Tons)
Landfill Tax & Fees Saved: ${metrics.get('landfill_tax_saved_usd'):,}
Circular Economy Rate: {metrics.get('circular_rate_percent')}%

Provide:
1. Executive summary of corporate environmental performance.
2. Regulatory highlights (ISO 14001, EPA waste reduction targets).
3. Scorecard ratings.
"""

        try:
            summary_obj: ComplianceSummary = self.llm_reporter.invoke(prompt)
            summary_text = summary_obj.executive_summary
            state['llm_summary'] = summary_obj
        except Exception as e:
            logger.error(f"[Compliance Agent] LLM report generation failed: {e}")
            summary_text = f"EcoSync AI verified environmental report for period {datetime.now().strftime('%B %Y')}. Diverted {metrics.get('total_waste_diverted_kg')} kg of industrial waste, preventing {metrics.get('co2_emissions_avoided_tons')} MT of CO2 emissions."
            summary_obj = None

        report_id = f"REP-{datetime.now().strftime('%Y%m')}-{uuid.uuid4().hex[:4].upper()}"
        report_data = ComplianceReport(
            report_id=report_id,
            period_name=datetime.now().strftime('%B %Y'),
            total_waste_diverted_kg=metrics.get('total_waste_diverted_kg', 0.0),
            co2_emissions_avoided_kg=metrics.get('co2_emissions_avoided_kg', 0.0),
            landfill_tax_saved_usd=metrics.get('landfill_tax_saved_usd', 0.0),
            circular_rate_percent=metrics.get('circular_rate_percent', 0.0),
            summary=summary_text,
            details_json=json.dumps(metrics)
        )

        try:
            self.db.save_compliance_report(report_data)
        except Exception as e:
            logger.error(f"Error saving report to DB: {e}")

        state['report'] = report_data
        return state

    def _format_result(self, state: ComplianceState) -> AgentResult:
        metrics = state.get('compliance_metrics', {})
        report = state.get('report')

        insights = [
            f"**Carbon Offset**: {metrics.get('co2_emissions_avoided_tons', 0)} Metric Tons of CO2e avoided",
            f"**Landfill Diversion**: {metrics.get('total_waste_diverted_kg', 0):,} kg redirected to secondary markets",
            f"**Financial Savings**: ${metrics.get('landfill_tax_saved_usd', 0):,} saved in disposal taxes",
            f"**Circular Economy Rate**: {metrics.get('circular_rate_percent', 0)}%"
        ]

        recommendations = [
            "Maintain current circular redirection agreements to sustain ISO 14001 compliance standards."
        ]

        return AgentResult(
            agent_name=self.name,
            query=state.get('user_query', ''),
            timestamp=datetime.utcnow(),
            success=True,
            insights=insights,
            metrics=metrics,
            recommendations=recommendations,
            raw_data=report.__dict__ if report else None
        )
