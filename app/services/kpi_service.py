# File: app/services/kpi_service.py
import pandas as pd
from sqlalchemy.orm import Session
from app.models.models import BillingData, ResourceData
import altair as alt
from typing import List, Dict, Any

def get_kpis(db: Session, month: str) -> Dict[str, Any]:
    """Calculates key performance indicators for a given month."""
    billing_data = db.query(BillingData).filter(BillingData.invoice_month == month).all()
    if not billing_data:
        return {"error": "No data found for the specified month."}

    df = pd.DataFrame([row.__dict__ for row in billing_data])

    total_cost = df['cost'].sum()
    cost_by_service = df.groupby('service')['cost'].sum().to_dict()
    cost_by_resource_group = df.groupby('resource_group')['cost'].sum().to_dict()
    top_cost_drivers = df.nlargest(5, 'cost')[['resource_id', 'service', 'cost']].to_dict('records')

    return {
        "total_cost": total_cost,
        "cost_by_service": cost_by_service,
        "cost_by_resource_group": cost_by_resource_group,
        "top_cost_drivers": top_cost_drivers,
    }

def get_cost_trend(db: Session, months: int = 6) -> Any:
    """Generates a 6-month cost trend chart."""
    billing_data = db.query(BillingData).all()
    if not billing_data:
        return {"error": "No data available to create a trend chart."}
    
    df = pd.DataFrame([row.__dict__ for row in billing_data])
    df['invoice_month'] = pd.to_datetime(df['invoice_month'])
    df = df.sort_values(by='invoice_month')
    
    monthly_cost = df.groupby(df['invoice_month'].dt.to_period('M'))['cost'].sum().reset_index()
    monthly_cost['invoice_month'] = monthly_cost['invoice_month'].astype(str)

    chart = alt.Chart(monthly_cost).mark_line().encode(
        x=alt.X('invoice_month:T', title='Month'),
        y=alt.Y('cost:Q', title='Total Cost ($)'),
        tooltip=['invoice_month', 'cost']
    ).properties(
        title=f"Cost Trend over Last {months} Months"
    )
    return chart.to_json()

def get_recommendations(db: Session) -> List[Dict[str, Any]]:
    """Identifies and returns cost-saving recommendations."""
    recommendations = []
    
    # Recommendation 1: Idle/underutilized resources
    # This is a simplified heuristic based on a fixed low usage, as real data is not available.
    # In a real-world scenario, you'd analyze usage_qty over time.
    idle_resources = db.query(BillingData).filter(BillingData.usage_qty < 200).all()
    if idle_resources:
        for resource in idle_resources:
            recommendations.append({
                "type": "Idle/Underutilized Resource",
                "description": f"Resource '{resource.resource_id}' ({resource.service}) has very low usage.",
                "resources": [resource.resource_id],
                "estimated_monthly_saving": resource.cost,
            })
    
    # Recommendation 2: Tagging gaps
    # Identify resources with no 'owner' tag
    resources_with_tags = db.query(ResourceData).all()
    untagged_resources = [r for r in resources_with_tags if 'owner' not in r.tags_json or not r.tags_json['owner']]
    if untagged_resources:
        ids = [r.resource_id for r in untagged_resources]
        recommendations.append({
            "type": "Tagging Gap",
            "description": "The following resources have a missing 'owner' tag, causing a lack of cost visibility.",
            "resources": ids,
            "estimated_monthly_saving": 0, # No direct saving, but improves visibility
        })
        
    return recommendations