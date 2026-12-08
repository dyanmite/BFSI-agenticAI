# AgentPassport: finals folder

Everything we need for the finals at IIT Bombay (15–18 Dec 2026) is in this folder. Team Kadhai Paneer, TM-270980AD316.

## Hand in or show

| File | What it is |
|---|---|
| [AgentPassport_Report.pdf](AgentPassport_Report.pdf) | Technical report, 5 pages |
| [AgentPassport_Slides.pdf](AgentPassport_Slides.pdf) | Finals deck, 16 slides (16:9) |
| [AgentPassport_Speaker_Notes.pdf](AgentPassport_Speaker_Notes.pdf) | Who says what on each slide (Presenters 1–4) |

## Read before the finals

| File | What it is |
|---|---|
| [AgentPassport_Study_Guide.pdf](AgentPassport_Study_Guide.pdf) | Explainer for the team: pitch, pipeline, numbers, limitations, judge Q&A |
| [DEMO_SCRIPT.md](DEMO_SCRIPT.md) | Live demo steps and the 3-minute video script |
| [SCENARIO_NOTE.md](SCENARIO_NOTE.md) | Fraud typologies, guards and the cost matrix |

## Sources (edit these, then rebuild the PDFs)

| Source | Rebuild with |
|---|---|
| [REPORT.md](REPORT.md) | `python -m tools.md_to_pdf finals/REPORT.md finals/AgentPassport_Report.pdf` |
| [STUDY_GUIDE.md](STUDY_GUIDE.md) | `python -m tools.md_to_pdf finals/STUDY_GUIDE.md finals/AgentPassport_Study_Guide.pdf` |
| [slides/](slides/) (`deck.json`, `deck.css`, one HTML file per slide; notes are in each slide's `<aside>`) | `python -m tools.deck_to_pdf` (writes the slides PDF and `SPEAKER_NOTES.md`), then `python -m tools.md_to_pdf finals/SPEAKER_NOTES.md finals/AgentPassport_Speaker_Notes.pdf` |
| [charts/](charts/) | `python -m tools.make_charts` (from `results/*.json`) |

Raw result tables are in [../results/](../results/). Run all commands from the `agentpassport` folder with the virtual environment active.

## Still to do

- [ ] Record the 3-minute video (script in DEMO_SCRIPT.md).
- [ ] Rehearse the live demo with the slides, twice, with the timer.
- [ ] Print two copies of the report for the judges, in case.
