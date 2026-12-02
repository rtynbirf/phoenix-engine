# -*- coding: utf-8 -*-
"""ATLAS CORE · stdlib-only ядро живого атласа Полимат-Универсума.
Один и тот же код работает локально и внутри GitHub Actions (без pip-зависимостей).
Принципы: связи только с доказательствами (цитата из README), provenance в каждом
снапшоте, валидация схемы, никаких выдуманных отношений."""
import base64, json, re, urllib.request

OWNER = "rtynbirf"
API = "https://api.github.com"
SCHEMA = "atlas-snapshot/v1"
SKIP_CANON = {"universal-agent", "singulyar-llm", "global-video-platforms-registry"}
ROW_RE = re.compile(r"\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*([\d-]+)\s*\|\s*(\d+)\s*\|")


def api(url, token=None, accept="application/vnd.github+json"):
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "atlas-core/polimat-universe"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def list_repos(token=None):
    out, page = [], 1
    while True:
        b = api(f"{API}/users/{OWNER}/repos?per_page=100&type=public&page={page}", token)
        if not isinstance(b, list) or not b:
            break
        out += b
        page += 1
    return out


def get_tree(repo, branch, token=None):
    try:
        return api(f"{API}/repos/{OWNER}/{repo}/git/trees/{branch}?recursive=1", token)
    except Exception:
        return {}


def get_readme(repo, branch, token=None):
    try:
        d = api(f"{API}/repos/{OWNER}/{repo}/contents/README.md?ref={branch}", token)
        return base64.b64decode(d["content"]).decode("utf-8", "replace")
    except Exception:
        return ""


def edge_quote(text, name, span=90):
    """первое вхождение имени тела в README с контекстом — доказательство связи"""
    m = re.search(r"(?<![A-Za-z0-9_./-])" + re.escape(name) + r"(?![A-Za-z0-9_])", text)
    if not m:
        return ""
    s = max(0, m.start() - span)
    e = min(len(text), m.end() + span)
    return re.sub(r"\s+", " ", text[s:e]).strip()


def extract_edges(names, readmes):
    """связи = реальные упоминания тел друг в друге, каждое с цитатой-доказательством"""
    edges = []
    for a, txt in readmes.items():
        if not txt:
            continue
        for b in names:
            if b == a:
                continue
            hits = re.findall(r"(?<![A-Za-z0-9_./-])" + re.escape(b) + r"(?![A-Za-z0-9_])", txt)
            if hits:
                edges.append({"a": a, "b": b, "kind": "mention", "weight": len(hits),
                              "evidence": {"quote": edge_quote(txt, b), "occurrences": len(hits)}})
    edges.sort(key=lambda e: (-e["weight"], e["a"], e["b"]))
    return edges


def parse_stats(readme):
    """самоотчёт тела: строка таблицы паспорта README (поддерживается автопилотом РЕВО)"""
    m = ROW_RE.search(readme or "")
    if not m:
        return None
    return {"files": int(m.group(1)), "dirs": int(m.group(2)), "commits": int(m.group(3)),
            "updated": m.group(4), "releases": int(m.group(5))}


def build_snapshot(repo_dicts, readmes, schools, waves=None):
    names = [r["name"] for r in repo_dicts]
    name_set = set(names)
    readmes = {k: v for k, v in readmes.items() if k in name_set}
    edges = extract_edges(names, readmes)
    repos = []
    for r in repo_dicts:
        n = r["name"]
        txt = readmes.get(n, "")
        repos.append({
            "name": n,
            "desc": (r.get("description") or "").strip(),
            "topics": r.get("topics") or [],
            "created": (r.get("created_at") or "")[:10],
            "pushed": (r.get("pushed_at") or "")[:10],
            "branch": r.get("default_branch") or "main",
            "archived": bool(r.get("archived")),
            "school": schools.get(n) or "КУЗНЯ ПОЛИМАТ",
            "wave": (waves or {}).get(n, "канон раундов 8–12"),
            "stats": parse_stats(txt),
            "url": f"https://github.com/{OWNER}/{n}",
            "preview": f"https://cdn.jsdelivr.net/gh/{OWNER}/{n}@main/.github/social-preview.png",
        })
    snap = {
        "schema": SCHEMA,
        "owner": OWNER,
        "generated_utc": __import__("datetime").datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "GitHub REST API v3 · данные собраны в доверенном процессе, без секретов в браузере",
        "edge_rule": "связь = упоминание имени тела в README другого тела; каждая связь несёт цитату-доказательство",
        "counts": {"repos": len(repos), "edges": len(edges), "archived": sum(r["archived"] for r in repos)},
        "schools": sorted({r["school"] for r in repos}),
        "created_range": [min((r["created"] for r in repos if r["created"]), default=""),
                          max((r["created"] for r in repos if r["created"]), default="")],
        "repos": repos,
        "edges": edges,
        "gaps": [f"{n}: нет README" for n, t in readmes.items() if not t] +
                [f"{n}: нет таблицы паспорта (самоотчёт недоступен)" for r in repos
                 for n in [r["name"]] if r["stats"] is None],
    }
    return snap


def validate_snapshot(snap):
    assert snap.get("schema") == SCHEMA, "schema tag"
    assert snap["counts"]["repos"] == len(snap["repos"]), "counts.repos"
    assert snap["counts"]["edges"] == len(snap["edges"]), "counts.edges"
    names = {r["name"] for r in snap["repos"]}
    for e in snap["edges"]:
        assert e["a"] in names and e["b"] in names, f"edge ref {e.get('a')}→{e.get('b')}"
        assert e.get("evidence", {}).get("quote"), f"edge без доказательства: {e['a']}→{e['b']}"
    for r in snap["repos"]:
        assert r["url"].startswith("https://github.com/"), "repo url"
    assert "generated_utc" in snap and "gaps" in snap, "provenance"
    return True
