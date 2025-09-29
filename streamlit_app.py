# File: streamlit_app.py
import streamlit as st
import requests
import pandas as pd
import json
import altair as alt

st.set_page_config(layout="wide")

API_BASE_URL = "http://localhost:8000"

st.title("FinOps Copilot Dashboard 💰")

# --- KPI Section ---
st.header("Monthly KPIs")
st.markdown("---")

kpi_month = st.selectbox(
    "Select Month",
    ("2025-05", "2025-06", "2025-07")
)

if st.button("Fetch KPIs"):
    try:
        response = requests.get(f"{API_BASE_URL}/kpi?month={kpi_month}")
        if response.status_code == 200:
            kpis = response.json()
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric(label="Total Cost", value=f"${kpis['total_cost']:.2f}")
            with col2:
                st.metric(label="Services", value=len(kpis['cost_by_service']))
            with col3:
                st.metric(label="Resource Groups", value=len(kpis['cost_by_resource_group']))

            st.subheader("Cost by Service")
            service_df = pd.DataFrame(kpis['cost_by_service'].items(), columns=['Service', 'Cost'])
            st.bar_chart(service_df, x='Service', y='Cost')

            st.subheader("Top Cost Drivers")
            drivers_df = pd.DataFrame(kpis['top_cost_drivers'])
            st.table(drivers_df)
        else:
            st.error(f"Error fetching KPIs: {response.json().get('detail', 'Unknown error')}")
    except requests.exceptions.RequestException as e:
        st.error(f"Could not connect to the API. Make sure the API service is running. Error: {e}")

st.markdown("---")

# --- Recommendations Section ---
st.header("Recommendations")
st.markdown("---")
if st.button("Generate Recommendations"):
    try:
        response = requests.get(f"{API_BASE_URL}/recommendations")
        if response.status_code == 200:
            recommendations = response.json()
            if not recommendations:
                st.info("No saving opportunities or tagging gaps found.")
            for rec in recommendations:
                st.subheader(f"💡 {rec['type']}")
                st.write(rec['description'])
                st.write(f"**Impacted Resources:** {', '.join(rec['resources'])}")
                if rec.get('estimated_monthly_saving', 0) > 0:
                    st.success(f"**Estimated Monthly Saving:** ${rec['estimated_monthly_saving']:.2f}")
        else:
            st.error(f"Error fetching recommendations: {response.json().get('detail', 'Unknown error')}")
    except requests.exceptions.RequestException as e:
        st.error(f"Could not connect to the API. Error: {e}")

st.markdown("---")

# --- Chatbot Section ---
st.header("Ask the FinOps Copilot")
st.markdown("---")
user_question = st.text_input("Ask a question about your cloud spend:", "What was total spend in May? Break it down by service and resource group.")

if st.button("Ask"):
    if not user_question:
        st.warning("Please enter a question.")
    else:
        try:
            with st.spinner("Thinking..."):
                response = requests.post(f"{API_BASE_URL}/ask", json={"question": user_question})
            
            if response.status_code == 200:
                answer_data = response.json()
                st.success("Here's your answer:")
                
                st.markdown(f"**Answer:** {answer_data['answer']}")
                
                if answer_data.get('table_data'):
                    st.subheader("Table Data")
                    st.table(pd.DataFrame(answer_data['table_data']))
                
                st.markdown("---")
                st.subheader("Sources")
                for source in answer_data['sources']:
                    st.markdown(f"- {source}")
                
                st.subheader("Next Steps")
                for suggestion in answer_data['suggestions']:
                    st.markdown(f"- {suggestion}")
            else:
                st.error(f"Error from Copilot API: {response.json().get('detail', 'Unknown error')}")
        except requests.exceptions.RequestException as e:
            st.error(f"Could not connect to the API. Make sure the API service is running. Error: {e}")