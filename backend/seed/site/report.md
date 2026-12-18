# Model-selection report
Data 2023-12-13 00:00:00 to 2026-12-13 23:00:00 UTC (26328 hourly rows).
Tuning (validation): 90 days. Held-out rolling backtest: 150 days, 596 forecast origins every 6 h, leads 1-24 h, ML retrained every 30 days.

## Winners
- Speed: **LightGBM** (mean RMSE 1-24 h 1.060 m/s vs Seasonal naive (24h) 1.323; 19.9% better; 95% CI of error difference [-0.220, -0.136]).
- Direction: **LightGBM** (circular MAE, obs speed >= 3.0 m/s, 19.7 deg vs Seasonal naive (24h) 23.4 deg; 15.5% better; CI [-6.869, -2.028]).
- SARIMAX settings chosen on validation: speed (1,0,0)x(1,0,0,24); direction (1,0,1)x(1,0,1,24) [orig].
- LightGBM settings chosen on validation: speed medium (delta target=False); direction large.

## Held-out metrics
```
                      MAE@1h  MAE@6h  MAE@12h  MAE@24h  RMSE@1h  RMSE@6h  RMSE@12h  RMSE@24h  MAE_1-24h  RMSE_1-24h  dirMAE_fast@1h  dirMAE_fast@6h  dirMAE_fast@12h  dirMAE_fast@24h  dirMAE_all_1-24h  dirMAE_fast_1-24h
model                                                                                                                                                                                                                     
Persistence            0.464   1.178    1.343    1.004    0.695    1.475     1.654     1.315      1.183       1.497           8.683          26.760           30.543           22.721            34.286             26.807
Seasonal naive (24h)   0.979   1.007    1.005    1.004    1.282    1.318     1.317     1.315      1.009       1.323          22.352          22.760           22.733           22.721            31.189             23.363
SARIMAX                0.443   0.943    1.039    1.072    0.649    1.200     1.321     1.373      0.966       1.237           8.159          22.731           27.760           30.207            32.570             26.748
LightGBM               0.426   0.798    0.842    0.889    0.616    1.037     1.086     1.142      0.830       1.060           7.645          17.318           19.686           22.904            26.701             19.741
```

Metrics are computed against reanalysis values, not site anemometer data.
