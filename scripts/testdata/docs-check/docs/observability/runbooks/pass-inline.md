# FixtureLatency

## Diagnosis

```promql
# The alert expr
histogram_quantile(0.95, sum by (le) (rate(fixture_seconds_bucket[5m]))) > 2

# Drill-down
sum(fixture_errors_total)
```
