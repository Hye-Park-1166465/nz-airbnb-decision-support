-- Check 1 & 2: Verify total rows and unique listing IDs
-- Purpose: Confirm record count and detect duplicate listing IDs.
SELECT COUNT(*) AS total_rows,
       COUNT(DISTINCT id) AS unique_ids
FROM public.listings;

-- Check 3: Count missing price values
-- Purpose: Identify listings without a recorded price.

SELECT COUNT(*) AS missing_prices
FROM public.listings
WHERE price IS NULL;
-- Check 4: Count listings with available prices
-- Purpose: Identify records eligible for price analysis.
SELECT COUNT(*) AS available_prices
FROM public.listings
WHERE price IS NOT NULL;

-- Check 5: Calculate missing price rate
-- Purpose: Measure price data completeness.

SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE price IS NULL) AS missing_prices
FROM public.listings;