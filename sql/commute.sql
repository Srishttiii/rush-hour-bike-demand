-- Compare the same observed dates for both forecasts. Keep the two day
-- types separate and use the original rows for each six-month estimate.
CREATE VIEW commute_hours AS
SELECT substr(day, 1, 7) AS month, day, hour, workday, actual,
       forecast - actual AS model_error,
       typical - actual AS rolling_error
FROM predictions
WHERE hour IN (8, 17, 18);

CREATE VIEW commute_summary AS
WITH periods AS (
    SELECT month AS period, * FROM commute_hours
    UNION ALL
    SELECT 'All' AS period, * FROM commute_hours
)
SELECT period, hour, workday, COUNT(*) AS observations,
       ROUND(AVG(actual), 3) AS mean_rentals,
       ROUND(AVG(ABS(model_error)), 3) AS model_mae,
       ROUND(AVG(ABS(rolling_error)), 3) AS rolling_mae,
       ROUND(AVG(model_error), 3) AS model_bias,
       ROUND(AVG(ABS(rolling_error) - ABS(model_error)), 3) AS model_advantage,
       SUM(model_error < 0) AS underpredictions
FROM periods
GROUP BY period, hour, workday;
