
import altair as alt
import streamlit as st
import pandas as pd
import psycopg

st.set_page_config(
    page_title="NZ Airbnb Intelligence",
    layout="wide"
)

st.title("NZ Airbnb Intelligence")
st.subheader("Data Analytics & Decision Support")
st.write("Explore Airbnb listings and nightly prices across New Zealand.")

@st.cache_data(ttl=300)
def load_data():
    settings = st.secrets["connections"]["postgresql"]

    with psycopg.connect(
        host=settings["host"],
        port=settings["port"],
        dbname=settings["database"],
        user=settings["username"],
        password=settings["password"]
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    neighbourhood_group AS region,
                    room_type,
                    price
                FROM public.listings
            """)
            rows = cur.fetchall()

    return pd.DataFrame(
        rows, columns=["region", "room_type", "price"]
    )

try:
    df = load_data()

    st.sidebar.header("Filters")

    regions = sorted(df["region"].dropna().unique())
    selected_region = st.sidebar.selectbox(
        "Region", ["All Regions"] + list(regions)
    )

    room_types = sorted(df["room_type"].dropna().unique())
    selected_room = st.sidebar.selectbox(
        "Room Type", ["All Types"] + list(room_types)
    )

    filtered = df.copy()

    if selected_region != "All Regions":
        filtered = filtered[filtered["region"] == selected_region]

    if selected_room != "All Types":
        filtered = filtered[filtered["room_type"] == selected_room]

    total = len(filtered)
    valid = filtered["price"].notna().sum()
    completeness = valid / total * 100 if total else 0
    median = filtered["price"].median()

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Listings", f"{total:,}")
    c2.metric(
        "Median Nightly Price",
        f"NZ${median:,.2f}" if pd.notna(median) else "N/A"
    )
    c3.metric("Valid Prices", f"{valid:,}")
    c4.metric("Price Completeness", f"{completeness:.2f}%")

    st.divider()
    st.subheader("Median Nightly Price by Region")

    regional = (
        filtered.dropna(subset=["price", "region"])
        .groupby("region")
        .agg(
            median_price=("price", "median"),
            valid_prices=("price", "count")
        )
        .query("valid_prices >= 100")
        .sort_values("median_price", ascending=False)
        .head(10)
    )

    if not regional.empty:
        st.bar_chart(
    regional["median_price"],
    horizontal=True,
    sort="-median_price"
)
    else:
        st.info("No regions meet the minimum sample threshold.")

    st.caption(
        "Source: Inside Airbnb, New Zealand, September 2026. "
        "Regional chart requires at least 100 valid price records "
        "per region in the selected data."
    )

    # Step 5: Regional Data Quality Analysis
    st.divider()
    st.subheader("Regional Data Quality Comparison")

    quality = (
        filtered.groupby("region", dropna=False)
        .agg(
            total_listings=("price", "size"),
            valid_prices=("price", "count")
        )
        .reset_index()
    )

    quality["missing_prices"] = (
        quality["total_listings"] - quality["valid_prices"]
    )

    quality["completeness_pct"] = (
        quality["valid_prices"]
        / quality["total_listings"] * 100
    ).round(2)

    quality = quality.sort_values(
        "total_listings", ascending=False
    )

    st.dataframe(
        quality,
        hide_index=True,
        use_container_width=True
    )

    
    st.subheader("Lowest Price Completeness: 10 Regions")

    chart_data = (
        quality[quality["total_listings"] >= 100]
        .nsmallest(10, "completeness_pct")
        .sort_values("completeness_pct", ascending=False)
    )


    if not chart_data.empty:
        chart = (
            alt.Chart(chart_data)
            .mark_bar()
            .encode(
                x=alt.X(
                    "completeness_pct:Q",
                    scale=alt.Scale(domain=[0, 100]),
                    title="Price Completeness (%)"
                ),
                y=alt.Y(
                    "region:N",
                    sort=alt.SortField(
                        field="completeness_pct",
                        order="ascending"
                    ),
                    title="Region"
                ),
                tooltip=[
                    "region:N",
                    "completeness_pct:Q"
                ]
            )
            .properties(height=400)
        )

        st.altair_chart(
            chart,
            use_container_width=True
        )

    else:
        st.info("No regions meet the minimum sample threshold.")


    st.caption(
        "Data completeness is the percentage of listings "
        "with a non-null price. This does not verify price accuracy."
    )

except Exception as e:
    st.error("Unable to load data from PostgreSQL.")
    st.exception(e)



# Step 6: AI Agent Interface

st.divider()
st.subheader("Ask AI - Regional Analysis")

st.caption(
    "Ask AI to compare Airbnb regions using real PostgreSQL data."
)

with st.form("ai_analysis_form"):
    question = st.text_input(
        "Your question",
        value="Which three regions have the lowest median nightly prices?"
    )

    submitted = st.form_submit_button("Ask AI")

if submitted:
    if question.strip():
        try:
            from ai_agent_v2 import ask_ai

            with st.spinner("Analysing Airbnb data..."):
                st.session_state["ai_answer"] = ask_ai(
                    question.strip()
                )

        except Exception as e:
            st.session_state.pop("ai_answer", None)
            st.error(
                f"AI analysis failed: {type(e).__name__}"
            )
    else:
        st.warning("Please enter a question.")

if st.session_state.get("ai_answer"):
    st.markdown(st.session_state["ai_answer"])
