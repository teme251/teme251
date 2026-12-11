"""Coaching recommendation engine (R6).

Builds the prompt, calls Claude, returns structured JSON. Runs in --mock with no
credentials so you can test the chain locally.

    python -m src.coaching.coach --mock
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

PROMPT = (Path(__file__).resolve().parents[2] / "prompts" / "coaching_prompt.md").read_text()


def build_user_message(rsa_record: dict) -> str:
    return PROMPT + "\n\n## Rental Sales Agent record\n" + json.dumps(rsa_record, indent=2)


def recommend_mock(rsa_record: dict) -> dict:
    """Deterministic stub so the pipeline runs without an API."""
    nps = rsa_record.get("nps", 50)
    sales = rsa_record.get("sales_eligible", 0)
    risk = "high" if (nps < 30 or sales < 5) else "medium" if nps < 50 else "low"
    return {
        "revenue_risk": risk,
        "primary_behavior_gap": "wheel_step_4 (offer the upgrade)" if sales < 5 else "none material",
        "metric_evidence": f"sales_eligible={sales}, nps={nps}",
        "recommended_next_step": "Side-by-side on the upgrade step during next 3 check-ins.",
        "up_or_out_signal": "escalate" if risk == "high" else "develop" if risk == "medium" else "monitor",
    }


def recommend_via_anthropic(rsa_record: dict) -> dict:
    """Fallback path. Requires the anthropic SDK + ANTHROPIC_API_KEY."""
    import anthropic  # noqa
    client = anthropic.Anthropic()
    resp = client.messages.create(
        model="claude-opus-4-8",
        max_tokens=1024,
        messages=[{"role": "user", "content": build_user_message(rsa_record)}],
    )
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
    return json.loads(text.replace("```json", "").replace("```", "").strip())


if __name__ == "__main__":
    sample = {"canonical_agent_id": "C12345", "location_name": "Sample City Center",
              "sales_eligible": 3, "nps": 22, "helpfulness": 41,
              "wheel_step_4": 2, "core": 3}
    fn = recommend_mock if "--mock" in sys.argv else recommend_via_anthropic
    print(json.dumps(fn(sample), indent=2))
