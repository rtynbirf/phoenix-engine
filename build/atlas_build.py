# -*- coding: utf-8 -*-
"""Сборщик живого индекса ATLAS (запускается в GitHub Actions).
Обнаружение -> проверка -> снимок -> валидация -> diff с предыдущим -> append-only история."""
import datetime, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atlas_core as C

TOK = os.environ.get("GITHUB_TOKEN") or ""
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.abspath(os.path.join(HERE, "..", "data"))
SKIP_CANON = C.SKIP_CANON

def wave_of(name, created):
    if name in SKIP_CANON: return "штандарты канона (раунды 8–12)"
    return ("r37-ФЕНИКС (живой атлас Универсума)" if (created or "") >= "2026-12-01"
            else "r28+ ПОПОЛНЕНИЕ (смысловые сцены + полное платье)" if (created or "") >= "2026-11-28"
            else "r21b-СМЫСЛ + r22-ОДЕВКА (превью + платье)")

def main():
    repos = C.list_repos(TOK)
    rd = [{"name": x["name"], "description": x.get("description"), "topics": x.get("topics"),
           "created_at": x.get("created_at"), "pushed_at": x.get("pushed_at"),
           "default_branch": x.get("default_branch"), "archived": bool(x.get("archived"))} for x in repos]
    readmes = {r["name"]: C.get_readme(r["name"], r.get("default_branch") or "main", TOK) for r in rd}
    schools = json.load(open(os.path.join(HERE, "schools.json")))
    waves = {r["name"]: wave_of(r["name"], r["created_at"]) for r in rd}
    snap = C.build_snapshot(rd, readmes, schools, waves)
    C.validate_snapshot(snap)
    os.makedirs(DATA, exist_ok=True)
    os.makedirs(os.path.join(DATA, "history"), exist_ok=True)
    prev_path = os.path.join(DATA, "atlas-snapshot.json")
    diff = {"added": [], "removed": [], "edges_delta": 0}
    if os.path.exists(prev_path):
        prev = json.load(open(prev_path))
        before = {r["name"] for r in prev["repos"]}
        after = {r["name"] for r in snap["repos"]}
        diff["added"] = sorted(after - before)
        diff["removed"] = sorted(before - after)
        diff["edges_delta"] = snap["counts"]["edges"] - prev["counts"]["edges"]
        diff["prev_generated"] = prev.get("generated_utc")
    day = datetime.datetime.utcnow().strftime("%Y-%m-%d")
    json.dump(snap, open(prev_path, "w"), ensure_ascii=False, indent=1)
    json.dump({"day": day, "counts": snap["counts"], "diff": diff},
              open(os.path.join(DATA, "history", f"{day}.json"), "w"), ensure_ascii=False, indent=1)
    print(f"ATLAS: тел {snap['counts']['repos']} · связей {snap['counts']['edges']} · "
          f"добавлены {diff['added']} · скрыты {diff['removed']} · дельта связей {diff['edges_delta']}")
    print("валидация схемы пройдена; история дописана (append-only)")

if __name__ == "__main__":
    main()
