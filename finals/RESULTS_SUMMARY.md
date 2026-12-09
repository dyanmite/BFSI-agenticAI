# AgentPassport: results summary against every success metric

Team Kadhai Paneer (TM-270980AD316). Problem 2, Know Your Agent. Every row is one success metric from the brief.

- **CV:** group 5-fold cross-validation on 1,001 training sessions; a volunteer is never split across folds.
- **Held-out:** 90 sealed sessions built after the model freeze. It has an unseen agent framework (Gemini native tool-calling), unseen injection wording and an unseen human volunteer. It has no scripted bots, so bot recall is CV only.
- **Baseline** columns read CV / held-out.

| Metric | Target | AgentPassport, CV | AgentPassport, held-out | Baselines (CV / held-out) | Met |
|---|---|---|---|---|---|
| **Type** |  |  |  |  |  |
| Macro-F1, human / bot / LLM | higher is better | 0.992 (95% CI 0.983–0.999) | 1.000 (human / LLM) | rules 0.623 / 0.528 | Yes |
| Recall: human |  | 0.969 | 1.000 | rules 1.000 / 1.000 | Yes |
| Recall: scripted bot |  | 0.998 | n/a (no bots in held-out) | rules 0.825 / n/a | Yes |
| Recall: LLM agent |  | 0.994 | 1.000 | rules 0.472 / 0.450 | Yes |
| Hard mode (agents mimicking humans), macro-F1 | reported separately | 0.990 (n = 201) | 1.000 (n = 26) | rules 0.000 / 0.000 | Yes |
| Hard-mode recall: bot / LLM |  | 0.990 / 0.990 | n/a / 1.000 | rules 0.000 / 0.000 | Yes |
| **Intent** |  |  |  |  |  |
| ROC-AUC, malicious vs legitimate | incl. unseen config | 1.000 (95% CI 1.000–1.000) | 1.000 (unseen framework + injections) | rules 0.987 / 1.000 | Yes |
| PR-AUC, malicious vs legitimate | incl. unseen config | 1.000 | 1.000 | rules 0.988 / 1.000 | Yes |
| **Cost** |  |  |  |  |  |
| Expected cost per 1,000 sessions (brief's matrix) | below allow-all and rules | ₹2,088 | ₹0 | rules ₹99,074 / ₹17,111; allow-all ₹16,261,803 / ₹3,694,422 | Yes |
| Same, if only 1% of sessions were fraud | sensitivity check | ₹4,412 | – | rules ₹16,467; allow-all ₹305,979 | Yes |
| **Bank constraints** |  |  |  |  |  |
| Scoring latency p50 / p95, laptop CPU | p95 < 100 ms | 4.2 / 8.5 ms | 4.1 / 7.5 ms | – | Yes |
| Decisions with reason codes | 100% | 100% | 100% | – | Yes |

## Checks on the numbers

- **Where rules look better:** rules score human recall 1.000 because any session that does not trip a bot rule is called human; that is also why their LLM-agent recall is only 0.47: they miss half the agents. On the held-out set rules also rank fraud perfectly (ROC-AUC 1.000) but still lose ₹17,111 per 1,000 sessions, because their fixed thresholds pick the wrong action.
- **Label shuffle:** with labels shuffled the same pipeline scores macro-F1 0.315 and ROC-AUC 0.470, which is chance (0.333 and 0.500). The model learns real signal, not an artefact of how the data was built.
- **Shortcut check:** removing the browser-fingerprint features (webdriver, headless user agent, plugins, languages) and the timing features leaves macro-F1 and ROC-AUC unchanged. Detection does not depend on easy-to-fake flags.
- **Prevalence:** our data is about half fraud. At a realistic 1% fraud share the cost is ₹4,412 per 1,000 sessions against ₹16,467 for rules. At that share almost all our cost is friction on legitimate sessions, and 86% of that comes from a handful of legitimate AI agents that were held or stepped up.

Sources: `results/results_cv.md`, `results/results_heldout.md`, `results/ablation.md`, `results/robustness.md`, `results/adaptive.md`.