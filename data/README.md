# Data dictionary

The file `hour.csv` is the unmodified hourly table in the [UCI download](https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip). The pipeline uses the fields below. All dates and hours follow the original local labels.

| Source field | Meaning and use |
| --- | --- |
| `dteday`, `hr` | Date and hour from 0 through 23. Together these form a unique key. |
| `weekday` | Sunday is 0, Saturday is 6. |
| `holiday` | Public holiday flag in the source data. |
| `workingday` | 1 for a workday and 0 for a weekend or holiday. |
| `weathersit` | Observed conditions used for error analysis only. Codes 1 to 4 correspond broadly to clear or partly cloudy, mist or cloud, light precipitation, and heavy precipitation. |
| `casual`, `registered` | Rental subtotals, used to verify the target. |
| `cnt` | Total recorded rentals in the hour. The prediction target. |

## Prediction export

`reports/hourly_predictions.csv` contains test dates and local hours, the workday flag, actual rentals, the model's forecast, the weekly benchmark, the 28-day benchmark (`typical`), observed weather code and `used_fallback`. A fallback value of 1 means that the matching hour last week was absent and the weekly benchmark used the 28-day average. Predicted counts are continuous estimates rounded to three decimals.

## Rush hour export

In `reports/commute_comparison.csv`, each row identifies a period, local hour and workday flag. Periods labeled `All` summarize July through December 2012. Use the monthly rows or the pooled rows separately to avoid double counting.

| Column | Meaning |
| --- | --- |
| `observations` | Number of observed dates in the group |
| `mean_rentals` | Average actual rental starts at that hour |
| `model_mae`, `rolling_mae` | Average absolute miss for boosted trees and the 28-day average |
| `model_bias` | Mean model forecast minus actual rentals. Negative values indicate underprediction on average. |
| `model_advantage` | Rolling MAE minus model MAE, calculated before rounding. Positive values favor the model. |
| `underpredictions` | Number of dates for which the model forecast fell below the observed count |

## Attribution

Fanaee-T, H. (2013). [Bike Sharing](https://doi.org/10.24432/C5W894) [Dataset]. UCI Machine Learning Repository. Licensed under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). The dataset describes Capital Bikeshare. See the [UCI catalog](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset) for all remaining fields. Counts here are computed directly from the CSV. The derived tables use renamed columns, selected rows and calculated features, forecasts and metrics.

The expected SHA-256 digest of `hour.csv` is `e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f`. If the digest check fails, restore the original file from the ZIP. Text editors can change its line endings.
