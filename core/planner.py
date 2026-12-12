"""The 'brain': asks an LLM to write, fix and explain analysis code.

- AsiPlanner: ASI:One LLM (OpenAI-compatible API at https://api.asi1.ai/v1, model asi1-mini).
- OfflinePlanner: built-in scripts for the sample datasets, for local previews without a key.
"""

from __future__ import annotations

import re
from pathlib import Path

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
_CODE_BLOCK = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL)


def extract_code(text: str) -> str:
    """Pull the Python out of an LLM reply (fenced block preferred)."""
    blocks = _CODE_BLOCK.findall(text or "")
    if blocks:
        return max(blocks, key=len).strip() + "\n"
    return (text or "").strip() + "\n"


def _prompt(name: str, fallback: str) -> str:
    path = PROMPTS / f"{name}.md"
    return path.read_text() if path.exists() else fallback


def _file_name(data_preview: str) -> str:
    first = data_preview.splitlines()[0] if data_preview else ""
    return first.removeprefix("File: ").strip()


class AsiPlanner:
    name = "asi1"

    def __init__(self, api_key: str, model: str = "asi1-mini", base_url: str = "https://api.asi1.ai/v1", timeout_s: float = 12.0) -> None:
        from openai import AsyncOpenAI

        self.model = model
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=timeout_s, max_retries=0)

    async def _chat(self, system: str, user: str, temperature: float = 0.2) -> str:
        resp = await self._client.chat.completions.create(
            model=self.model,
            temperature=temperature,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        return resp.choices[0].message.content or ""

    async def write_code(self, question: str, data_preview: str) -> str:
        system = _prompt("write_code", "Write a complete pandas+matplotlib script. Reply with one python code block.")
        user = f"Question: {question}\n\nThe data file is in the current directory.\n{data_preview}"
        return extract_code(await self._chat(system, user))

    async def fix_code(self, question: str, data_preview: str, code: str, error: str) -> str:
        system = _prompt("fix_code", "Fix the script. Reply with the full corrected script in one python code block.")
        user = f"Question: {question}\n\n{data_preview}\n\nScript:\n```python\n{code}```\n\nError:\n{error}"
        return extract_code(await self._chat(system, user))

    async def write_report(self, question: str, stdout: str) -> str:
        system = _prompt("report", "Write a short plain-English markdown report using only numbers from the output.")
        user = f"Question: {question}\n\nAnalysis output:\n{stdout[-12_000:]}"
        return (await self._chat(system, user, temperature=0.3)).strip()

    async def answer_quick(self, question: str) -> str:
        system = (
            "You are DataDesk, a data analyst agent. Answer briefly. If the user needs real analysis, "
            "explain that a full report (code run in a secure sandbox, with charts) costs 0.5 FET and ask "
            "them to attach a CSV or paste a link."
        )
        return (await self._chat(system, question, temperature=0.4)).strip()


GENERIC_SCRIPT = '''
import glob
import pandas as pd
import matplotlib.pyplot as plt

path = [p for p in glob.glob("*") if p.lower().endswith((".csv", ".tsv"))][0]
df = pd.read_csv(path, sep="\\t" if path.lower().endswith(".tsv") else ",")
print(f"Rows: {len(df):,}  Columns: {len(df.columns)}")
print("Columns:", ", ".join(map(str, df.columns)))
num = df.select_dtypes("number")
if not num.empty:
    print("\\nSummary of numeric columns:")
    print(num.describe().round(2).to_string())
    top = num.var().sort_values(ascending=False).index[:3]
    fig, axes = plt.subplots(1, len(top), figsize=(4 * len(top), 3.2))
    axes = axes if len(top) > 1 else [axes]
    for ax, col in zip(axes, top):
        num[col].dropna().plot.hist(ax=ax, bins=30, color="#f5a524")
        ax.set_title(str(col))
    plt.tight_layout()
    plt.savefig("charts/distributions.png", dpi=120, bbox_inches="tight")
missing = df.isna().mean().sort_values(ascending=False).head(5)
print("\\nMost missing values (share):")
print(missing.round(3).to_string())
'''.lstrip()


class OfflinePlanner:
    """No LLM: canned scripts for the sample datasets (and a generic profile for uploads)."""

    name = "offline"

    def __init__(self) -> None:
        try:
            from core import offline_scripts as scripts
        except ImportError:  # content not generated yet
            scripts = None
        self._scripts = scripts

    def _dataset(self, data_preview: str) -> str:
        return Path(_file_name(data_preview)).stem

    def _get(self, table: str, ds: str) -> str | None:
        return getattr(self._scripts, table, {}).get(ds) if self._scripts else None

    async def write_code(self, question: str, data_preview: str) -> str:
        ds = self._dataset(data_preview)
        return self._get("BUGGY_FIRST", ds) or self._get("SCRIPTS", ds) or GENERIC_SCRIPT

    async def fix_code(self, question: str, data_preview: str, code: str, error: str) -> str:
        return self._get("SCRIPTS", self._dataset(data_preview)) or GENERIC_SCRIPT

    async def write_report(self, question: str, stdout: str) -> str:
        if self._scripts and hasattr(self._scripts, "offline_report") and "HEADLINE:" in stdout:
            low = stdout.lower()
            ds = "saas" if "churn" in low else "support" if "csat" in low else "sales"
            return self._scripts.offline_report(ds, stdout)
        lines = [ln for ln in stdout.splitlines() if ln.strip()][:8]
        bullets = "\n".join(f"- {ln.strip()}" for ln in lines)
        return f"## Data profile\n\n{bullets}\n\n_Offline preview: connect the ASI:One LLM for a full answer._"

    async def answer_quick(self, question: str) -> str:
        return "I'm DataDesk. Attach a CSV and ask a question, and I'll run the analysis in a secure sandbox."
