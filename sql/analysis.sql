-- Run these queries against reports/rides.sqlite after running build.py.
-- How often does an hour disappear from the local calendar?
SELECT day, 24 - COUNT(*) AS missing_hours
FROM rentals GROUP BY day HAVING COUNT(*) < 24
ORDER BY missing_hours DESC, day;

-- When does the system have its two busiest hours for each day type?
WITH rates AS (
    SELECT workday, hour, AVG(actual) AS mean_rentals, COUNT(*) AS observations
    FROM predictions GROUP BY workday, hour
), ranked AS (
    SELECT *, ROW_NUMBER() OVER (
        PARTITION BY workday ORDER BY mean_rentals DESC, hour
    ) AS position FROM rates
)
SELECT workday, hour, ROUND(mean_rentals, 1) AS mean_rentals, observations
FROM ranked WHERE position <= 2 ORDER BY workday DESC, position;

-- Does the improvement hold each month? Compare identical rows for all methods.
SELECT substr(day, 1, 7) AS month, COUNT(*) AS hours,
       ROUND(AVG(ABS(actual - weekly)), 2) AS last_week_mae,
       ROUND(AVG(ABS(actual - typical)), 2) AS rolling_mae,
       ROUND(AVG(ABS(actual - forecast)), 2) AS model_mae,
       ROUND(100.0 * (1 - SUM(ABS(actual - forecast)) /
              NULLIF(SUM(ABS(actual - weekly)), 0)), 1) AS gain_vs_week_pct
FROM predictions GROUP BY month ORDER BY month;

-- Which hours need a manual review? Weather here is only for error analysis.
SELECT p.day, p.hour, r.weather, p.actual, ROUND(p.forecast) AS expected,
       ROUND(p.forecast - p.actual) AS over_prediction
FROM predictions p JOIN rentals r USING (day, hour)
ORDER BY ABS(p.forecast - p.actual) DESC LIMIT 10;

-- Which method had smaller misses at 5 PM on each type of day?
SELECT workday, observations, model_mae, rolling_mae, model_bias, underpredictions
FROM commute_summary WHERE period = 'All' AND hour = 17
ORDER BY workday DESC;

-- How stable is the result? Positive advantage means smaller model errors.
SELECT period, hour, workday, observations, model_mae, rolling_mae,
       model_bias, model_advantage
FROM commute_summary WHERE period <> 'All'
ORDER BY hour, workday DESC, period;

-- Count winning months separately. This gives each month one vote.
SELECT hour, workday, SUM(model_advantage > 0) AS model_wins,
       SUM(model_advantage < 0) AS rolling_wins, COUNT(*) AS months
FROM commute_summary WHERE period <> 'All'
GROUP BY hour, workday ORDER BY hour, workday DESC;
