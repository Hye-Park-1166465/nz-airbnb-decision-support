SELECT COUNT(*) AS total_rows,
       COUNT(DISTINCT id) AS uniqure_ids
FROM public.listings;

-- Check 3: Count missing price values
-- Purpose: Identify listings without a recorded price.

SELECT COUNT(*) AS missing_prices
FROM public.listings
WHERE price IS NULL;