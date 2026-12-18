# Demonstration guide

About ten minutes. Everything below was measured on the two real datasets loaded for this project; nothing is typed in.

## Before you start

PostgreSQL running, `scripts\start.ps1`, sign in, and make sure the Dataset management page lists both datasets as ready. Run `python scripts\smoke.py` once to warm the caches and confirm every endpoint answers.

## The story to tell

1. **Security overview.** One screen of facts: flows analysed, models trained, severity of the held-out period. Point at the dashes elsewhere: a dash means "not measured", never "zero".
2. **Network traffic** (CSE-CIC-IDS2018). The flow timeline shows the DoS bursts on 16 February. Labels are the dataset's own.
3. **Anomaly detection.** The honest slide. On this data the detector's ROC-AUC is 0.049, worse than random: DoS floods are repetitive, so an unsupervised model scores them as normal. Say why the platform keeps it anyway: it is the only component that can flag something nobody has labelled, and the intelligence engine shows when it fires alone.
4. **Threat intelligence.** Each event has written reasons and the features that drove the classifier. Show that "critical" is empty: it needs the classifier and the detector to agree, and they never did here.
5. **Model performance.** Classifier on later days it never trained on. Show the confusion matrix: DoS-SlowHTTPTest, a variant it never saw, was named "Brute force" every time (19,462 flows).
6. **Attack forecasting.** The suspicious-rate series with the forecast point and band. State plainly that the learned model lost to "same as now" in the backtest, so the naive forecast is served, and read the limitations aloud.
7. **AI security analyst.** Needs an API key (Claude or Gemini). Ask "Why were the top events rated high?" and open the tools list under the answer: every claim traces to a tool result. Try asking for something the data cannot support and show that it says so.
8. **Dataset management.** Upload, column mapping, clean-and-split report (rows dropped and why), and the split by time.

## Measured results

CICIDS2017, all five days (2,830,743 flows read, 2,448,457 kept). No timestamps, so train = Monday to part of Friday by file order (1,713,919 flows), test = the rest (734,538: DDoS, PortScan, Bot, Infiltration, benign).

| | Result on the later days |
|---|---|
| Anomaly detector | ROC-AUC 0.84, recall 1.3%, false-positive rate 3.6% (target 1%), precision 13% |
| Classifier, same period (later 20% of each category) | accuracy 97.9%, macro F1 0.80, attack recall 83% at 0.14% false alarms |
| Classifier, later days | accuracy 80.8%, macro F1 0.33, attack recall 37% at 0.32% false alarms, precision 98% |
| DDoS | 64% recognised |
| PortScan, Bot (never seen in training) | none named; called benign |

CSE-CIC-IDS2018, 14 to 16 February (3,145,725 read, 2,757,796 kept). Timestamps present; train = 14 Feb to early 16 Feb (1,926,896 flows), test = the rest of 16 Feb (830,900: 415,146 benign, 396,292 DoS-Hulk, 19,462 DoS-SlowHTTPTest).

| | Result on the later period |
|---|---|
| Anomaly detector | ROC-AUC 0.049; flags nothing |
| Classifier | accuracy 97.7%, macro F1 0.99, attack recall 99.99%, false alarms 0.00% (DoS here is easy to separate; treat as optimistic) |
| SlowHTTPTest (unseen variant) | named Brute force, 19,462 of 19,462 |
| Forecast, 6 windows of 1 minute ahead | model error 0.143 vs 0.044 for "same as now"; naive served; 80% band covered 88% of held-out points |
| Severity | 404,626 high, 0 critical |

## What to say about limits

- Results come from two recorded lab datasets; they say little about other networks.
- The forecast looks past the end of a recorded period, not at live traffic.
- A closed-set classifier cannot name an attack it was not trained on, and it calls such traffic benign. That is the case for pairing it with detection and with forecasting of trends.
- The CSE-CIC-IDS2018 day files were cut at the spreadsheet row limit (1,048,575 rows each), so the last day ends at 12:58.
- Dataset labels are used only to train the classifier and to score every model on the held-out period; they are never shown as model output.
