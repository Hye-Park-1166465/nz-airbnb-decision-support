"""AI analysis agent using one controlled PostgreSQL tool."""

import json
import psycopg
import streamlit as st
from openai import OpenAI
from analysis_engine import analyse_airbnb


TOOLS = [{
    "type": "function",
    "name": "analyse_airbnb",
    "description": (
        "Analyse real NZ Airbnb listings in PostgreSQL. The tool can group by "
        "region, room type, or both, filter region names and room types, "
        "and rank by total listings, valid/missing prices, completeness, "
        "mean nightly NZD price, or median nightly NZD price. "
        "For a named city, use regions e.g. ['Christchurch']; "
        "for a comparison, supply multiple region names."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "group_by": {
                "type": "string",
                "enum": ["region", "room_type", "region_and_room_type"],
                "description": "Dimension(s) to group by."
            },
            "regions": {
                "type": ["array", "null"],
                "items": {"type": "string"},
                "description": "Region name fragments, or null for all regions."
            },
            "room_type": {
                "type": ["string", "null"],
                "enum": [None, "Entire home/apt", "Private room", "Shared room", "Hotel room"],
                "description": "Specific room type, or null for all room types."
            },
            "order_by": {
                "type": "string",
                "enum": [
                    "total_listings", "valid_prices", "missing_prices",
                    "price_completeness_pct", "average_price_nzd", "median_price_nzd"
                ],
                "description": "Metric to rank the grouped rows."
            },
            "order": {
                "type": "string",
                "enum": ["asc", "desc"],
                "description": "Ascending or descending order for order_by."
            },
            "limit": {
                "type": "integer",
                "description": "Maximum rows to return, clamped from 1 to 20."
            },
            "min_total_listings": {
                "type": "integer",
                "description": "Minimum listing count per group; 0 means no threshold."
            },
            "min_valid_prices": {
                "type": "integer",
                "description": "Minimum non-null price count per group; 0 means no threshold."
            },
        },
        "required": [
            "group_by", "regions", "room_type", "order_by", "order", "limit",
            "min_total_listings", "min_valid_prices"
        ],
        "additionalProperties": False,
    },
    "strict": True,
}]

INSTRUCTIONS = (
    "You are a careful NZ Airbnb dataset analysis assistant. "
    "For any numerical answer about this dataset, call analyse_airbnb; "
    "never fabricate counts, prices, completeness or comparisons. "
    "Choose the grouping, filters, metric, sort direction and limit based on the question. "
    "If the user names Christchurch, search regions ['Christchurch']; "
    "if they ask Auckland vs Wellington, include both in regions. "
    "For 'cheapest' and 'most expensive', prefer median_price_nzd and "
    "usually require min_valid_prices=100 when ranking all regions; "
    "state any threshold and label it an exploratory rule. "
    "For 'most missing data by percentage', sort price_completeness_pct ascending; "
    "for 'most missing records', sort missing_prices descending. "
    "A non-NULL price is not necessarily an accurate price; averages can be skewed. "
    "Use actual returned units: NZD per night. Distinguish mean from median. "
    "If no data match, say so; never invent a region. "
    "We have a snapshot of listings, not property acquisition costs, operating costs, "
    "verified occupancy or historical time series: do not claim to calculate "
    "investment ROI or forecast next year's prices. State why those are unsupported. "
    "Keep answers concise, evidence-based, and state relevant limitations. "
)


def ask_ai(question):
    client = OpenAI(api_key=st.secrets["OPENAI_API_KEY"])
    history = [{"role": "user", "content": question}]

    for _ in range(3):
        response = client.responses.create(
            model="gpt-4.1-mini",
            instructions=INSTRUCTIONS,
            input=history,
            tools=TOOLS,
            store=False,
            max_output_tokens=650,
        )
        history.extend(response.output)
        calls = [item for item in response.output if item.type == "function_call"]
        if not calls:
            return response.output_text or "I could not produce an answer."

        for call in calls:
            if call.name == "analyse_airbnb":
                try:
                    arguments = json.loads(call.arguments)
                    rows = analyse_airbnb(**arguments)
                    result = {"parameters": arguments, "rows": rows}
                except (ValueError, TypeError, psycopg.Error) as exc:
                    result = {"error": f"Analysis error: {type(exc).__name__}"}
            else:
                result = {"error": "Unsupported tool"}
            history.append({
                "type": "function_call_output",
                "call_id": call.call_id,
                "output": json.dumps(result),
            })

    return "I could not complete the analysis within the tool-call limit."


if __name__ == "__main__":
    print(ask_ai("What is the average nightly price in Christchurch?"))
