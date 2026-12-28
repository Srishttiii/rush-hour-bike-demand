# Rush Hour

**Can a bike-share operator forecast hourly rentals for the coming day more accurately than it could by copying last week?**

On 4,376 observed hours from July through December 2012, a gradient-boosted tree model reduced mean absolute error by **24.3%** against last week and **4.5%** against a 28-day average. At 5 PM, the better forecast depended on the day of the week and whether it was a holiday.

[Open the dashboard](index.html) by downloading the repository and opening `index.html` in a browser. The dashboard runs offline. Use **Compare errors at 5 PM** to see the main tradeoff. The [hourly forecasts](reports/hourly_predictions.csv) are also available as CSV.

![Rush Hour dashboard showing actual demand, forecasts and two benchmarks](reports/dashboard.png)

## Results

All three methods cover exactly the same observed hours. Errors are measured in rentals per hour. Lower values are better.

| Method | Mean absolute error | Root mean squared error | Weighted absolute percentage error |
| --- | ---: | ---: | ---: |
| Same hour last week | 63.03 | 107.77 | 24.81% |
| Same hour and day type over 28 days | 49.99 | 84.43 | 19.68% |
| Gradient-boosted trees | **47.73** | **80.40** | **18.78%** |

Mean absolute error (MAE) is the average size of a miss. Root mean squared error gives larger misses more weight. Weighted absolute percentage error divides the sum of absolute misses by total rentals. The relative reduction in MAE is `100 × (1 − model MAE / benchmark MAE)`. The dashboard computes metrics on individual observations before aggregating the chart.

### What an operator should know

- **Timing depends on the calendar.** Workdays peaked at 5 PM with 717.5 rentals on average. Weekends and holidays peaked at 1 PM with 484.7. These are network-wide rental starts.
- **Check the busiest hour separately.** Across 183 observed 5 PM slots, the model missed by 128.7 rentals on average. The 28-day average missed by 106.3. If the objective is peak planning, evaluate a separate peak-hour rule on fresh dates before switching methods.
- **Rain and snow deserve a closer look.** In the 290 hours coded as light rain or snow, the model overestimated demand by 102.7 rentals on average. This is a signed difference. The association could also reflect factors such as season or time of day.
- **The stronger benchmark matters.** The 28-day method beat the model in July, September and October. The model's overall advantage depends on the month and the operational goal.

## Who wins at rush hour?

The pooled 5 PM result suggested that a 28-day average might be the safer choice for both day types. Splitting the 183 observations showed that it won on the 124 workdays, while boosted trees won on the 59 weekend and holiday dates. A useful follow-up would test a rule on fresh data that uses the average at 5 PM on workdays and keeps the model on other dates.

![Average forecast errors at 5 PM split by month and day type](reports/rush-hours.png)

| Local time | Day type | Observed days | Model MAE | 28-day MAE | Model bias | Months with lower model MAE |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 8 AM | Workdays | 123 | 95.9 | **93.3** | −7.9 | 4 of 6 |
| 8 AM | Weekends and holidays | 59 | **45.1** | 47.6 | +22.5 | 4 of 6 |
| 5 PM | Workdays | 124 | 136.2 | **97.4** | −55.7 | 2 of 6 |
| 5 PM | Weekends and holidays | 59 | **112.9** | 124.9 | +45.5 | 6 of 6 |
| 6 PM | Workdays | 124 | 114.7 | **108.1** | −29.9 | 3 of 6 |
| 6 PM | Weekends and holidays | 59 | **103.3** | 109.2 | +40.3 | 3 of 6 |

**Why the split matters.** Across the three selected hours, the rolling average had smaller absolute errors on workdays and boosted trees had smaller errors on weekends and holidays. At 5 PM the model fell short of actual rentals on 88 of 124 workdays. On weekends and holidays the model overshot by 45.5 rentals on average. Bias is the signed difference between forecast and actual, so positive and negative errors can offset each other.

**Why winning more months can still mean a higher error.** At 8 AM on workdays the model won four months. Its larger misses in September and October outweighed those gains. Overall MAE counts each observed date equally. The monthly win count gives each month one vote.

**Evidence limits.** This comparison is exploratory. It uses the same test predictions that revealed the 5 PM weakness. Monthly groups have only 8–23 observations, and the workday bias at 5 PM changed direction in November. A fresh time period would be needed to estimate how well a new rule generalizes.

The [SQL views](sql/commute.sql) produce the [42-row comparison](reports/commute_comparison.csv) covering 36 monthly groups and six pooled groups. The dashboard's **Rush hours** section reads those same results and keeps the 28-day comparison fixed.

## How the evaluation works

1. **Audit the data.** The original file covers 2011–2012 and contains 17,379 observed hours and 3,292,679 rentals. The import verifies the original file digest, requires unique date and hour pairs and checks that both rider groups sum to the total. The nominal 24-hour calendar contains 165 slots with no row. They remain unscored. Their actual counts are unknown.
2. **Build features with SQL.** At the start of day D, the available inputs are the calendar, counts on D−1 and D−7 at the same hour, last week's workday flag and recent averages. The 7- and 28-day windows match the hour and workday flag. Another 28-day window matches hour and weekday. All end on D−1. Date joins handle gaps. Missing model inputs remain missing. The weekly benchmark falls back to the 28-day mean in 39 test hours.
3. **Avoid information leakage.** The count of casual riders plus registered riders is exactly the answer. Neither field enters the model. Observed weather on D is used only for diagnosis. The simulation assumes calendar flags are known in advance and the previous day's counts are available at midnight.
4. **Choose the model.** Compare predicting counts directly with predicting the ratio of counts to the 28-day average plus a stabilizing constant of 20. Both use scikit-learn's histogram gradient boosting with absolute error loss. On validation, direct prediction won with MAE 54.810 versus 57.262 for the ratio.
5. **Test in time order.** Refit the selected model once using training and validation data. Freeze the model and update historical inputs as each test day ends. This simulates issuing a new set of forecasts each morning. It does not simulate predicting six months in one run.

| Role | Dates | Observations |
| --- | --- | ---: |
| History only | Jan 1–28, 2011 | 618 |
| Train | Jan 29, 2011 – Mar 31, 2012 | 10,203 |
| Validate | Apr 1 – Jun 30, 2012 | 2,182 |
| Test | Jul 1 – Dec 31, 2012 | 4,376 |

## Run the project

For the interactive report, open `index.html` directly. The source data, predictions and SQLite database are included in the ZIP. No account, API key or server is needed.

For SQL analysis only, run `python explore.py` in the project directory. It uses Python's built-in SQLite library. A source checkout that omits the generated database requires the full build below first.

To retrain, use 64-bit Python 3.12 or 3.13. Internet access is needed once to install dependencies. The commands below work in Windows PowerShell from the extracted folder.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe explore.py
```

On macOS or Linux, create the environment with `python3 -m venv .venv` and replace `.\.venv\Scripts\python.exe` with `.venv/bin/python` in the remaining commands.

## Repository map

| File | Purpose |
| --- | --- |
| [build.py](build.py) | Import data, train, validate, score and generate the report |
| [sql/features.sql](sql/features.sql) | Table constraints, historical windows and exact date joins |
| [sql/analysis.sql](sql/analysis.sql) | Coverage, busy hours, monthly comparisons and error analysis |
| [sql/commute.sql](sql/commute.sql) | Monthly and pooled errors at 8 AM, 5 PM and 6 PM |
| [explore.py](explore.py) | Run the analysis queries against the generated database |
| [tests/test_project.py](tests/test_project.py) | Eight tests covering data quality, leakage, forecast metrics and SQL reproducibility |
| [web/template.html](web/template.html) | Editable dashboard source with inline CSS and JavaScript |
| [reports/metrics.json](reports/metrics.json) | Validation and test results |
| [reports/hourly_predictions.csv](reports/hourly_predictions.csv) | One row per observed test hour |
| [reports/commute_comparison.csv](reports/commute_comparison.csv) | Counts, errors, bias and benchmark differences by hour, month and day type |
| [data/README.md](data/README.md) | Data dictionary and attribution |

Edit `web/template.html` to change the dashboard. Running `build.py` regenerates `index.html`, the database, both CSVs and metrics. Screenshots are static previews.

## Scope and data credit

This historical study measures completed rentals across the system. It cannot estimate unmet demand or identify which station needs more bikes. Current operations would require recent observations and a new evaluation. No cost savings or operational impact were measured.

Fanaee-T, H. (2013). [Bike Sharing](https://doi.org/10.24432/C5W894) [Dataset]. UCI Machine Learning Repository. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original hourly CSV is included unchanged. The forecasts, extracted database, visualizations and summary statistics are derived from that data.
