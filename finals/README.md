# AgentPassport: finals folder

Everything we need for the finals at IIT Bombay (15–18 Dec 2026) is in this folder. Team Kadhai Paneer, TM-270980AD316.

## Hand in or show

The finals brief asks for four things: the code repository with README (this repo), the technical report (at most 6 pages), a results summary table against every success metric, and a demo video of at most 3 minutes.

| File | What it is |
|---|---|
| [AgentPassport_Report.pdf](AgentPassport_Report.pdf) | Technical report, 6 pages (the limit) |
| [AgentPassport_Results_Summary.pdf](AgentPassport_Results_Summary.pdf) | Results summary table: every success metric in the brief, with targets, baselines, CV and held-out |
| [AgentPassport_Demo_Video.webm](AgentPassport_Demo_Video.webm) | Backup demo video, 2 min 41 s, captioned, no voice. Opens in Chrome, Edge or VLC |
| [AgentPassport_Slides.pdf](AgentPassport_Slides.pdf) | Finals deck, 17 slides (16:9) |
| [AgentPassport_Speaker_Notes.pdf](AgentPassport_Speaker_Notes.pdf) | Who says what on each slide (Presenters 1–4) |

## Read before the finals

| File | What it is |
|---|---|
| [AgentPassport_Study_Guide.pdf](AgentPassport_Study_Guide.pdf) | Explainer for the team: pitch, pipeline, numbers, limitations, judge Q&A |
| [AgentPassport_Phone_Pack.pdf](AgentPassport_Phone_Pack.pdf) | Phone-sized PDF: pitch script plus Q&A prep, large text (`python -m tools.md_to_phone_pdf`) |
| [AgentPassport_Pitch_Script.pdf](AgentPassport_Pitch_Script.pdf) | Word-for-word 20-minute script: Jash, Parthvi, Navika, Kaarthik, with slide and demo cues |
| [AgentPassport_QA_Prep.pdf](AgentPassport_QA_Prep.pdf) | Judge Q&A prep: about 60 questions (business and technical) with short answers, and the numbers to know |
| [DEMO_SCRIPT.md](DEMO_SCRIPT.md) | Live demo steps and the 3-minute video script |
| [SCENARIO_NOTE.md](SCENARIO_NOTE.md) | Fraud typologies, guards and the cost matrix |

## Sources (edit these, then rebuild the PDFs)

| Source | Rebuild with |
|---|---|
| [REPORT.md](REPORT.md) | `python -m tools.md_to_pdf finals/REPORT.md finals/AgentPassport_Report.pdf` |
| [STUDY_GUIDE.md](STUDY_GUIDE.md) | `python -m tools.md_to_pdf finals/STUDY_GUIDE.md finals/AgentPassport_Study_Guide.pdf` |
| [slides/](slides/) (`deck.json`, `deck.css`, one HTML file per slide; notes are in each slide's `<aside>`) | `python -m tools.deck_to_pdf` (writes the slides PDF and `SPEAKER_NOTES.md`), then `python -m tools.md_to_pdf finals/SPEAKER_NOTES.md finals/AgentPassport_Speaker_Notes.pdf` |
| [RESULTS_SUMMARY.md](RESULTS_SUMMARY.md) | `python -m eval.robustness` then `python -m eval.summary`, then `python -m tools.md_to_pdf finals/RESULTS_SUMMARY.md finals/AgentPassport_Results_Summary.pdf` |
| Demo video | Start the demo bank (see DEMO_SCRIPT.md), then `python -m tools.record_demo_video` (`--dry` saves one frame per step to check first) |
| [charts/](charts/) | `python -m tools.make_charts` (from `results/*.json`) |

Raw result tables are in [../results/](../results/). Run all commands from the `agentpassport` folder with the virtual environment active.

## Still to do

- [x] Backup demo video recorded (captions, no narration). Optional: a teammate records a voice-over on top, or re-records with OBS using the video section of DEMO_SCRIPT.md.
- [ ] Rehearse the live demo with the slides, twice, with the timer.
- [ ] Print two copies of the report for the judges, in case.
