"""Restricted, read-only analytics for the NZ Airbnb PostgreSQL dataset.

Only approved dimensions and metrics can be selected. User input is always
bound as SQL parameters, never interpolated as SQL syntax.
"""

import psycopg
from psycopg.rows import dict_row
import streamlit as st


DIMENSIONS = {
    "region": ("neighbourhood_group AS region", "neighbourhood_group"),
    "room_type": ("room_type AS room_type", "room_type"),
    "region_and_room_type": (
        "neighbourhood_group AS region, room_type AS room_type",
        "neighbourhood_group, room_type",
    ),
}

METRICS = {
    "total_listings",
    "valid_prices",
    "missing_prices",
    "price_completeness_pct",
    "average_price_nzd",
    "median_price_nzd",
}

ROOM_TYPES = {
    "Entire home/apt",
    "Private room",
    "Shared room",
    "Hotel room",
}


def analyse_airbnb(
    group_by="region",
    regions=None,
    room_type=None,
    order_by="median_price_nzd",
    order="asc",
    limit=10,
    min_total_listings=0,
    min_valid_prices=0,
):
    """Return grouped listing counts, price completeness, mean and median.

    - `regions`: optional list of partial region-name matches (case-insensitive).
    - `order_by`: one of METRICS, using `order` asc or desc.
    - Minimum counts are caller-selected exploration thresholds, not standards.
    - Counts consider any non-NULL price present; this is not price validation.
    """
    if group_by not in DIMENSIONS:
        raise ValueError("Unsupported grouping dimension")
    if order_by not in METRICS:
        raise ValueError("Unsupported sorting metric")
    if order not in {"asc", "desc"}:
        raise ValueError("Unsupported sort order")
    if room_type is not None and room_type not in ROOM_TYPES:
        raise ValueError("Unsupported room type")

    limit = max(1, min(int(limit), 20))
    min_total_listings = max(0, min(int(min_total_listings), 100000))
    min_valid_prices = max(0, min(int(min_valid_prices), 100000))

    filters = ["neighbourhood_group IS NOT NULL"]
    params = []

    if regions is not None:
        if not isinstance(regions, list) or not (1 <= len(regions) <= 10):
            raise ValueError("Supply 1 to 10 region names, or null")
        cleaned = [str(item).strip() for item in regions]
        if any(not item or len(item) > 80 for item in cleaned):
            raise ValueError("Invalid region name")
        # Escape SQL LIKE wildcard characters: names are treated literally.
        patterns = [
            "%" + item.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            for item in cleaned
        ]
        filters.append(
            "(" + " OR ".join("neighbourhood_group ILIKE %s" for _ in patterns) + ")"
        )
        params.extend(patterns)

    if room_type is not None:
        filters.append("room_type = %s")
        params.append(room_type)

    select_dims, group_cols = DIMENSIONS[group_by]
    where_clause = " AND ".join(filters)
    # Safe: select_dims, group_cols, order_by and order come from fixed allowlists.
    query = f"""
        SELECT
            {select_dims},
            COUNT(*) AS total_listings,
            COUNT(price) AS valid_prices,
            COUNT(*) - COUNT(price) AS missing_prices,
            ROUND(COUNT(price)::numeric / COUNT(*) * 100, 2)
                AS price_completeness_pct,
            ROUND(AVG(price)::numeric, 2) AS average_price_nzd,
            ROUND((PERCENTILE_CONT(0.5)
                WITHIN GROUP (ORDER BY price))::numeric, 2)
                AS median_price_nzd
        FROM public.listings
        WHERE {where_clause}
        GROUP BY {group_cols}
        HAVING COUNT(*) >= %s AND COUNT(price) >= %s
        ORDER BY {order_by} {order.upper()} NULLS LAST, 1 ASC
        LIMIT %s
    """
    params.extend((min_total_listings, min_valid_prices, limit))

    db = st.secrets["connections"]["postgresql"]
    with psycopg.connect(
        host=db["host"],
        port=db["port"],
        dbname=db["database"],
        user=db["username"],
        password=db["password"],
        row_factory=dict_row,
        connect_timeout=10,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute("SET LOCAL statement_timeout = '15s'")
            cur.execute(query, params)
            rows = cur.fetchall()

    return [
        {
            key: float(value) if key in {
                "price_completeness_pct", "average_price_nzd", "median_price_nzd"
            } and value is not None else value
            for key, value in row.items()
        }
        for row in rows
    ]
