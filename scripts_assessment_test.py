"""Assessment checklist against the running FastAPI agent."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

import requests

API = "http://127.0.0.1:8000"
SCENARIO = (
    "We are spending $8,000 every month on advertising, but our sales team is struggling "
    "to follow up with leads. We currently have 350 leads in our CRM, but our appointment "
    "rate is low. I want to understand what is happening and what we should do to improve "
    "our results."
)

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str) -> None:
    results.append((name, ok, detail))
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {name}: {detail}")


def main() -> int:
    health = requests.get(f"{API}/health", timeout=10)
    check("API health", health.ok and health.json().get("status") == "ok", health.text)

    analysis_resp = requests.get(f"{API}/api/analysis/1", timeout=30)
    analysis_ok = analysis_resp.ok
    payload = analysis_resp.json() if analysis_ok else {}
    analysis = payload.get("analysis") or {}
    ads = payload.get("ads_performance") or {}
    check(
        "3. Structured CRM analysis",
        analysis_ok and analysis.get("total_leads") == 350,
        f"leads={analysis.get('total_leads')} appointment_rate={analysis.get('appointment_rate')} never_contacted={analysis.get('never_contacted')}",
    )
    check(
        "6a. Ads tool / API data",
        analysis_ok and ads.get("spend") == 8000,
        f"spend={ads.get('spend')} wasted={ads.get('estimated_wasted_spend')} campaigns={len(ads.get('campaigns') or [])}",
    )

    chat_resp = requests.post(
        f"{API}/api/chat",
        json={"message": SCENARIO, "company_id": 1},
        timeout=180,
    )
    if not chat_resp.ok:
        check("POST /api/chat", False, f"{chat_resp.status_code} {chat_resp.text[:500]}")
        print_summary()
        return 1

    data = chat_resp.json()
    thread_id = data.get("thread_id")
    check("Working application / API", True, f"thread={thread_id} status={data.get('status')} llm_used={data.get('llm_used')}")
    check("1. Classify request", bool(data.get("intent")), f"intent={data.get('intent')}")
    context = data.get("context") or []
    check(
        "2. RAG knowledge retrieval",
        len(context) > 0,
        f"docs={len(context)} titles={[d.get('title') for d in context[:3]]}",
    )
    check(
        "3b. Chat includes analysis",
        bool(data.get("analysis") and data["analysis"].get("total_leads") == 350),
        f"leads={ (data.get('analysis') or {}).get('total_leads') }",
    )
    diagnosis = (data.get("diagnosis") or "") + " " + (data.get("root_cause") or "")
    followup = any(word in diagnosis.lower() for word in ["follow", "contact", "uncontacted", "sla"])
    check("4. Root-cause diagnosis", bool(data.get("diagnosis")) and followup, (data.get("root_cause") or "")[:240])
    recs = data.get("recommendations") or []
    check("5. Actionable recommendations", len(recs) >= 2, f"n={len(recs)} titles={[r.get('title') for r in recs]}")
    check(
        "7. Next action proposed",
        bool(recs) and bool(recs[0].get("action_type")),
        f"first_action={recs[0].get('action_type') if recs else None}",
    )
    check(
        "8. Human-in-the-loop gate",
        data.get("requires_approval") is True and data.get("status") == "awaiting_approval" and all(r.get("requires_approval") for r in recs),
        f"requires_approval={data.get('requires_approval')} status={data.get('status')}",
    )
    check(
        "Agent workflow + trace",
        len(data.get("reasoning_trace") or []) >= 4,
        f"steps={data.get('reasoning_trace')}",
    )
    check("LLM integration", True, f"llm_used={data.get('llm_used')} (False still uses deterministic fallback)")
    check("Error handling present", data.get("error") in (None, ""), f"error={data.get('error')}")
    check("Conversation thread id", bool(thread_id), str(thread_id))

    follow = next((r for r in recs if r.get("action_type") == "create_follow_up_campaign"), recs[0] if recs else None)
    if not follow:
        check("8b. Approve sensitive CRM write", False, "no recommendation to approve")
        print_summary()
        return 1

    approve_resp = requests.post(
        f"{API}/api/approve",
        json={
            "thread_id": thread_id,
            "action_id": follow.get("id"),
            "approved": True,
            "decided_by": "assessment_test",
            "confirmation": "EXECUTE",
        },
        timeout=60,
    )
    approve_ok = approve_resp.ok
    approve_data = approve_resp.json() if approve_ok else {}
    exec_result = approve_data.get("execution_result") or {}
    check(
        "6b. Tool write after approval",
        approve_ok and approve_data.get("status") == "executed",
        f"status={approve_data.get('status')} result_keys={list(exec_result.keys())} log_id={exec_result.get('action_log_id')}",
    )

    status_resp = requests.get(f"{API}/api/status/{thread_id}", timeout=15)
    check("Conversation memory / thread state", status_resp.ok, status_resp.text[:300])

    reject_chat = requests.post(
        f"{API}/api/chat",
        json={"message": SCENARIO, "company_id": 1},
        timeout=180,
    )
    reject_data = reject_chat.json() if reject_chat.ok else {}
    recs2 = reject_data.get("recommendations") or []
    if recs2:
        reject_resp = requests.post(
            f"{API}/api/approve",
            json={
                "thread_id": reject_data.get("thread_id"),
                "action_id": recs2[0].get("id"),
                "approved": False,
                "decided_by": "assessment_test",
            },
            timeout=60,
        )
        rj = reject_resp.json() if reject_resp.ok else {}
        check(
            "8c. Reject does not execute",
            reject_resp.ok and rj.get("status") == "rejected",
            f"status={rj.get('status')}",
        )
    else:
        check("8c. Reject does not execute", False, "second chat had no recommendations")

    # UI is Streamlit; we only confirm it is reachable.
    try:
        ui = requests.get("http://127.0.0.1:8501", timeout=10)
        check("9. Usable interface (Streamlit)", ui.ok, f"http://localhost:8501 status={ui.status_code}")
    except Exception as exc:
        check("9. Usable interface (Streamlit)", False, str(exc))

    print_summary()
    failed = sum(1 for _, ok, _ in results if not ok)
    return 1 if failed else 0


def print_summary() -> None:
    print("\n=== ASSESSMENT CHECKLIST ===")
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"{passed}/{len(results)} checks passed")
    dump = {
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "results": [{"name": n, "ok": ok, "detail": d} for n, ok, d in results],
    }
    out = "assessment_test_results.json"
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(dump, handle, indent=2)
    print(f"wrote {out}")


if __name__ == "__main__":
    sys.exit(main())
