# Market Analyst: a team of AI agents studies one stock

**Live demo:** https://multi-agent-market-analyser.vercel.app (three made-up companies)<br>
**API:** https://market-analyst-demo.onrender.com/api/health

Five agents (News, Fundamentals, Technical, Sentiment, Risk) each study one stock, and a Manager writes one report. Python calculates every figure, FinBERT scores the headlines, and an LLM explains the results. For research and learning only. Not financial advice.

The free server sleeps without visitors, so the first page can take about a minute.

## A real run with real stocks

[![Recording of a real run, opens the video](docs/real-run.jpg)](docs/real-run.mp4)

The live demo shows made-up companies, because Yahoo's data may not be redistributed. The agents really wrote those reports once, and the demo plays them back. This video (62 seconds, no sound, not sped up) shows the same app on my computer with a real company and live agents, recorded on 27 December 2026.

- **Blurred on purpose:** Yahoo's figures, the charts, the headlines, and the agents' texts that repeat them.
- **It is the fourth take.** All six agents finished each time, but in the first three takes our checks rejected one side of the Bull vs Bear debate, for example for a figure that is not in the facts.

## More

- [Decisions](DECISIONS.md): why things are the way they are
- [Evaluation results](evaluation/results/README.md): with sample sizes and limits

A full README with a diagram and setup steps is planned.
