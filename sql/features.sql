-- Dates and hours are local clock labels. The source has gaps, so row offsets
-- like LAG(cnt, 168) would sometimes point at the wrong hour.
CREATE TABLE rentals (
    day TEXT NOT NULL,
    hour INTEGER NOT NULL CHECK (hour BETWEEN 0 AND 23),
    weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
    holiday INTEGER NOT NULL CHECK (holiday IN (0, 1)),
    workday INTEGER NOT NULL CHECK (workday IN (0, 1)),
    weather INTEGER NOT NULL CHECK (weather BETWEEN 1 AND 4),
    casual INTEGER NOT NULL CHECK (casual >= 0),
    registered INTEGER NOT NULL CHECK (registered >= 0),
    cnt INTEGER NOT NULL CHECK (cnt = casual + registered),
    PRIMARY KEY(day, hour)
);

-- Each window closes yesterday, even for a forecast of 23:00.
-- RANGE on a Julian date measures calendar days, skipping unobserved slots.
CREATE VIEW history AS
SELECT r.*,
       AVG(cnt) OVER (
           PARTITION BY hour, workday ORDER BY julianday(day)
           RANGE BETWEEN 28 PRECEDING AND 1 PRECEDING
       ) AS typical,
       AVG(cnt) OVER (
           PARTITION BY hour, workday ORDER BY julianday(day)
           RANGE BETWEEN 7 PRECEDING AND 1 PRECEDING
       ) AS recent,
       AVG(cnt) OVER (
           PARTITION BY hour, weekday ORDER BY julianday(day)
           RANGE BETWEEN 28 PRECEDING AND 1 PRECEDING
       ) AS weekday_mean
FROM rentals AS r;

CREATE VIEW features AS
SELECT h.day, h.hour, CAST(strftime('%m', h.day) AS INTEGER) AS month,
       h.weekday, h.holiday, h.workday,
       h.typical, h.recent, h.weekday_mean,
       yesterday.cnt AS lag_1, week.cnt AS lag_7,
       week.workday AS last_week_workday,
       COALESCE(week.cnt, h.typical) AS weekly_forecast,
       h.cnt AS actual, h.weather AS observed_weather
FROM history AS h
LEFT JOIN rentals AS yesterday
    ON yesterday.day = date(h.day, '-1 day') AND yesterday.hour = h.hour
LEFT JOIN rentals AS week
    ON week.day = date(h.day, '-7 days') AND week.hour = h.hour;
