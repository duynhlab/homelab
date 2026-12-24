# FixtureGone

## Diagnosis

```promql
# The alert expr
up == 0

# Drill-down
sum(fixture_errors_total)
```
