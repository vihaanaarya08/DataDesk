# DataDesk: hire a data analyst that runs the numbers

**Send a spreadsheet and a question. DataDesk writes the analysis code, runs it on its own isolated computer, fixes its own errors, and sends back a plain-English report with charts.**

![tag:data-analysis](https://img.shields.io/badge/data--analysis-3D8BD3)
![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)

## What it does

1. **You ask** a question and paste a public **https** link to your CSV (or try one of the built-in sample datasets).
2. **DataDesk quotes a price.** Your first job is free; after that a full report costs 0.5 testnet FET.
3. **It does the work on a real computer.** Every job gets a fresh, isolated Linux sandbox (a Luxor microVM). DataDesk writes Python (pandas + matplotlib), runs it there, reads the errors, and fixes its own code if something breaks.
4. **You get the answer:** a short report with the headline finding, the evidence with real numbers, one recommendation, and 1-3 charts.

Every number in the report comes from code that actually ran on your data. DataDesk never makes up figures.

## Example requests

- "Why did revenue drop in March? https://example.com/sales.csv"
- "Which customers are most likely to churn, and why?" (sample SaaS data)
- "What's driving our low CSAT scores?" (sample support tickets)
- "Compare Online and Store sales by month and chart it."
- "Which product lines have the highest return rate?"
- "Find anything unusual in this spreadsheet."
- "Summarise this file: totals, trends and the top 5 by revenue."

## How pricing works

| | Price | What you get |
|---|---|---|
| **First job** | Free | Full analysis, written report and charts |
| **Full report** | **0.5 FET** (testnet) | Full analysis, written report, 1-3 charts, up to 3 self-fix attempts |

DataDesk sends a payment request before any paid work starts. You only pay when you accept it, and the payment is checked on the Fetch.ai testnet ledger. If a paid job fails, DataDesk sends the FET back to your wallet.

## Privacy

- **Your data only goes into a single-use sandbox that is destroyed after the job.** Each job gets a brand-new isolated microVM; it is closed when the job ends, whatever the outcome.
- The sandbox holds only your data file. It has no API keys or other secrets.
- To write the code, a short preview of your file (column names and a few rows) and the analysis output are sent to the ASI:One model.
- Code written by the AI never runs on the agent's own server.
- Your files, questions and results are never shown on the public DataDesk Console. Only built-in sample jobs are public.

## Limits

- **Files:** CSV or TSV via a public https link, up to **20 MB**
- **Run time:** up to **60 seconds** per run
- **Self-fixing:** up to **3 attempts** per job
- One file per job. The sandbox can only reach the Python package index, so DataDesk cannot log in to your tools or fetch live data.
- Works best on tidy tables (one row per record, one header row).

## How it works under the hood

- **Fetch.ai uAgents** with the Chat Protocol (so ASI:One can find and talk to it) and the Payment Protocol (so you can hire it).
- **ASI:One LLM (asi1-mini)** plans the analysis, writes and fixes the code, and writes the report.
- **Luxor Agent Cloud** provides the isolated sandbox where the code runs.

**Keywords:** data analyst, data analysis, analyse CSV, spreadsheet analysis, Excel, XLSX, sales analysis, revenue drop, churn analysis, customer support analytics, CSAT, KPI report, charts, pandas, Python, business intelligence, insights, report, sandbox, Luxor, Fetch.ai, ASI:One
