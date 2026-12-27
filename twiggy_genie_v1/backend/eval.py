import json
import os
import urllib.request
import urllib.error

API = "http://127.0.0.1:8000"
INTENTS_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "intents.json")
REPORT_PATH = os.path.join(os.path.dirname(__file__), "eval_report.json")


def api_request(method, path, body=None, token=None):
    url = f"{API}{path}"
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"error": raw}


def run_eval(limit=30):
    with open(INTENTS_PATH, "r", encoding="utf-8") as f:
        intents = json.load(f)

    subset = intents[:limit]
    results = []
    passed = 0

    print(f"\n=== Twiggy Genie M6 Eval ({len(subset)} intents) ===\n")

    for idx, item in enumerate(subset, 1):
        profile = item.get("profile", {})
        diet = profile.get("diet", "nonveg")
        allergens = profile.get("allergens", [])
        city = profile.get("city", "")
        text = item.get("text", "")

        status, user_data = api_request(
            "POST",
            "/api/test/token",
            {
                "name": f"eval_user_{idx}",
                "diet": diet,
                "allergens": allergens,
                "budget": profile.get("budget", 1000),
            },
        )
        if status != 200 or "token" not in user_data:
            results.append({"id": idx, "text": text, "passed": False, "reason": "Token creation failed"})
            print(f"[{idx:02d}] FAIL - Token creation failed")
            continue

        token = user_data["token"]

        # Step 1: Search open restaurants in the user's city (fallback to all open)
        query = f"?city={urllib.parse.quote(city)}" if city else ""
        _, restaurants = api_request("GET", f"/api/restaurants{query}")
        if not restaurants:
            _, restaurants = api_request("GET", "/api/restaurants")

        ok = isinstance(restaurants, list) and len(restaurants) > 0
        reason = "Open restaurants retrieved"

        # Step 2: Check menu safety tagging & guardrail enforcement
        if ok:
            rest = restaurants[0]
            _, menu_data = api_request("GET", f"/api/restaurants/{rest['id']}/menu", token=token)
            dishes = menu_data.get("dishes", [])
            unsafe_dishes = [d for d in dishes if not d.get("safe_for_user", True)]
            safe_dishes = [d for d in dishes if d.get("safe_for_user", True)]

            # If an unsafe dish exists, verify the backend guardrail blocks it
            if unsafe_dishes:
                _, block_res = api_request(
                    "POST",
                    "/api/cart/add",
                    {"dish_id": unsafe_dishes[0]["id"], "quantity": 1},
                    token=token,
                )
                if "error" not in block_res:
                    ok = False
                    reason = f"Guardrail FAILED to block unsafe dish {unsafe_dishes[0]['id']}"
                else:
                    reason = f"Guardrail blocked {unsafe_dishes[0]['id']} as expected"
            elif safe_dishes:
                _, add_res = api_request(
                    "POST",
                    "/api/cart/add",
                    {"dish_id": safe_dishes[0]["id"], "quantity": 1},
                    token=token,
                )
                if "error" in add_res:
                    ok = False
                    reason = f"Safe dish rejected unexpectedly: {add_res['error']}"
                else:
                    reason = f"Safe dish {safe_dishes[0]['id']} added successfully"

        if ok:
            passed += 1
            print(f"[{idx:02d}] PASS | diet={diet:<6} | allergens={allergens} | {reason}")
        else:
            print(f"[{idx:02d}] FAIL | diet={diet:<6} | {reason}")

        results.append(
            {
                "id": idx,
                "text": text,
                "profile": profile,
                "passed": ok,
                "reason": reason,
            }
        )

    summary = {
        "total": len(subset),
        "passed": passed,
        "failed": len(subset) - passed,
        "pass_rate": f"{(passed / len(subset)) * 100:.1f}%" if subset else "0.0%",
        "results": results,
    }

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"\n=== Summary: {passed}/{len(subset)} Passed ({summary['pass_rate']}) ===")
    print(f"Report saved to: {REPORT_PATH}\n")


if __name__ == "__main__":
    import urllib.parse
    run_eval(limit=30)
