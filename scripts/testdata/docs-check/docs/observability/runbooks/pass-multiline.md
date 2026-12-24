# FixtureErrors

## Diagnosis

```promql
# The alert expr
sum by (job) (
  rate(fixture_errors_total[5m])
) > 0

# Drill-down
sum(fixture_errors_total)
```
