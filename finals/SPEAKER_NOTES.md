# AgentPassport – Finals deck: speaker notes

## 1. AgentPassport

Presenter 1 opens. “We’re Kadhai Paneer. Our project is AgentPassport: every agent carries a passport, and every payment needs a visa.” Keep it to 15 seconds and move to the problem.

## 2. AI agents now log in and pay. The bank can’t see who is acting.

Presenter 1, minutes 0–3. Banks are starting to see AI agents act for customers. Some are legitimate, some are attacks, and the newest attack is a legitimate agent tricked by text on a web page. The agent is legitimate, the payment is fraud. So “is this a bot?” is the wrong question on its own.

## 3. We minimise the brief’s rupee cost, not a fixed threshold

Presenter 1. Point at the formula: first we turn the model’s raw score into an honest probability with isotonic calibration, a mapping that only goes up and is fitted on scores for sessions the model never trained on, so 5% really means about 5% of such sessions are fraud. Then expected cost per action, take the cheapest. This is the brief’s cost matrix. We don’t pick a threshold; we pick the action with the lowest expected rupee cost. Worked example: with the same 5% suspicion, a ₹50,000 payment is held, a ₹500 payment is allowed. That’s why we never just “block all bots”: a wrongly blocked customer costs ₹500.

## 4. Two questions for every payment

Presenter 2, minutes 3–6. Two questions. Who is acting: that’s identity, from behaviour. And is it allowed to do this: that’s the mandate, our passport, plus provenance of the payee, our visa. A bot with a valid passport and a clean visa is allowed. A human-looking session paying an account it read on a third-party page is not.

## 5. One session in, one decision out, in under 10 ms

Presenter 2. Walk left to right. The two boxes outlined in blue are where the security lives: the trust boundary, and the guards. Everything in between is a normal, fast tabular model. LightGBM because it runs in milliseconds on a CPU and gives exact explanations; we deliberately keep any LLM out of the decision path.

## 6. Free text never reaches the scorer.

Presenter 2. This is the one sentence to remember about security. Our own scorer is immune to prompt injection by construction: it never reads text, and there is no language model in it. Tests like test_free_text_never_changes_decision enforce it.

## 7. A mandate the customer signs, checked on every payment

Presenter 2. The customer signs what their agent may do: which agent, limits, merchant categories, whether it may add new payees, expiry. Change any field and the signature breaks, which is a block. The dashboard shows exactly this passport page live during the demo.

## 8. Where did this account number come from?

Presenter 2. This is our key idea against prompt injection. We don’t try to read the fake review and judge it; we know where the value came from. The one disguise it misses is arithmetic, where the number never appears on the page. Hold that thought: we come back to it in the adaptive-attacker slide.

## 9. Five sessions, five stamps

Minutes 6–13. Presenter 1 at the keyboard, Presenter 3 narrating. Follow docs/DEMO_SCRIPT.md, segments A to E. Commands are in the script. If an agent doesn’t fall for the injection live, say “across 43 naive runs, 25 fell for it, and all were caught”, then click Injected agent on the dashboard.

## 10. 1,091 sessions, labelled from what actually happened

Presenter 4, minutes 13–17. The held-out set has an agent framework, injection wording and a volunteer the model never saw. Humans are split by person, so one person’s sessions never sit in both training and test. Privacy: we log timing only, never which keys were pressed.

## 11. Better at telling who is acting, far cheaper in rupees

Presenter 4. Lead with cost: that’s the brief’s own metric. Then classification and hard mode. On the held-out set, be the first to say it’s small; judges trust a team that states its own error bars.

## 12. 47× cheaper than rules, 7,800× cheaper than allowing everything

Presenter 4. Point out it’s a log scale: each gridline is ten times the last. The rule baseline loses about 47 times more money than we do, mostly from LLM agents it can’t see.

## 13. Identity tells you who. The other pillars save the money.

Presenter 4. This answers “isn’t it just fingerprinting the browser?”. Identity matters for classification, but the rupee decisions rest on delegation, scope, consistency and provenance, which don’t depend on how the session looks.

## 14. Three ways the numbers could be lying, and what we found

Presenter 4, 30 seconds. “Before you ask whether these numbers are too good: we tried to break them. Shuffled labels go to chance. Removing the easy browser flags changes nothing. At a realistic 1% fraud rate we are still 3.7 times cheaper than rules.”

## 15. What if the notice never shows the real account number?

Presenter 4. This is our strongest honesty slide. We found a real hole, closed it with one cheap step-up rule that banks already use for new beneficiaries, and re-ran every evaluation. Say plainly that the fix was designed after seeing the test, so its 10 of 10 is not an independent result. The trained models were not changed.

## 16. Three honest limits, and what we do next

Parthvi, 17:30 to 19:30. Read each limit, then its next step. One: we tested in our own practice bank; next, a real bank's test setup and more scam types. Two: only a few real people tested it, so we never block on behaviour alone; next, many more people on phones and with accessibility tools. Three: all our agents were Gemini, and a stolen mandate still works within its limits; next, other AI models, and lock each mandate to one agent's key. None of these changes the design: each is a new feature or a new guard.

## 17. Every agent carries a passport. Every payment needs a visa.

Presenter 2 closes in one breath: who is acting, is it authorised, what it costs. Then Q&A. The Q&A answers are in the study guide, section 8.
