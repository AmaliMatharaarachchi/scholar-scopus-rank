import os
import re
import pandas as pd
import requests

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from rapidfuzz import fuzz, process

load_dotenv()

ELSEVIER_API_KEY = os.getenv("ELSEVIER_API_KEY")
CORE_CSV_PATH = os.getenv("CORE_CSV_PATH", "core.csv")

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def as_list(x):
    if x is None:
        return []
    if isinstance(x, list):
        return x
    return [x]


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


def quota_headers(response):
    return {
        "limit": response.headers.get("X-RateLimit-Limit"),
        "remaining": response.headers.get("X-RateLimit-Remaining"),
        "reset": response.headers.get("X-RateLimit-Reset"),
    }


def quality_from_percentile(p):
    if p is None:
        return None

    p = int(float(p))

    if p >= 90:
        return "Elite"
    if p >= 75:
        return "Q1 / Excellent"
    if p >= 50:
        return "Q2 / Good"
    if p >= 25:
        return "Q3 / Moderate"
    return "Q4 / Low"


def exact_match(query, entries):
    q = norm(query)

    for item in entries:
        if norm(item.get("dc:title")) == q:
            return item

    return None


def extract_best_metric(item):
    cs_info = item.get("citeScoreYearInfoList", {})
    years = as_list(cs_info.get("citeScoreYearInfo"))

    candidates = []

    for y in years:
        try:
            year = int(y.get("@year") or y.get("year") or 0)
        except Exception:
            year = 0

        status = str(y.get("@status") or y.get("status") or "").lower()

        # Use 2025 or newest complete year below 2026.
        if status and status != "complete":
            continue

        if year <= 2025:
            candidates.append((year, y))

    if not candidates:
        return {
            "cite_score": None,
            "percentile": None,
            "rank": None,
            "subject_code": None,
            "year": None,
            "quality": None,
        }

    candidates.sort(key=lambda x: x[0], reverse=True)
    year, selected = candidates[0]

    best = {
        "cite_score": None,
        "percentile": None,
        "rank": None,
        "subject_code": None,
        "year": year,
        "quality": None,
    }

    best_percentile = -1

    for info_list in as_list(selected.get("citeScoreInformationList")):
        for info in as_list(info_list.get("citeScoreInfo")):
            if info.get("docType") != "all":
                continue

            cite_score = info.get("citeScore")

            for rank_info in as_list(info.get("citeScoreSubjectRank")):
                try:
                    percentile = int(float(rank_info.get("percentile")))
                except Exception:
                    continue

                if percentile > best_percentile:
                    best_percentile = percentile
                    best = {
                        "cite_score": cite_score,
                        "percentile": percentile,
                        "rank": rank_info.get("rank"),
                        "subject_code": rank_info.get("subjectCode"),
                        "year": year,
                        "quality": quality_from_percentile(percentile),
                    }

    return best


def load_core_data():
    if not os.path.exists(CORE_CSV_PATH):
        return pd.DataFrame(columns=["acronym", "title", "rank", "source"])

    df = pd.read_csv(CORE_CSV_PATH)
    df.columns = [c.strip().lower() for c in df.columns]

    # Handle CORE/ICORE export format
    # Example row:
    # 685,IEEE International Joint Conference on Neural Networks,IJCNN,ICORE2026,B,Yes,4611,,
    possible_title_cols = ["title", "conference title", "name", "conference"]
    possible_acronym_cols = ["acronym", "abbreviation", "short name", "short_title"]
    possible_source_cols = ["source", "ranking", "rank source"]
    possible_rank_cols = ["rank", "rating", "core rank", "classification"]

    def find_col(possible):
        for c in possible:
            if c in df.columns:
                return c
        return None

    title_col = find_col(possible_title_cols)
    acronym_col = find_col(possible_acronym_cols)
    source_col = find_col(possible_source_cols)
    rank_col = find_col(possible_rank_cols)

    # Fallback for unnamed/simple CSV export by position:
    # id,title,acronym,source,rank,...
    if title_col is None and len(df.columns) > 1:
        title_col = df.columns[1]

    if acronym_col is None and len(df.columns) > 2:
        acronym_col = df.columns[2]

    if source_col is None and len(df.columns) > 3:
        source_col = df.columns[3]

    if rank_col is None and len(df.columns) > 4:
        rank_col = df.columns[4]

    out = pd.DataFrame()
    out["title"] = df[title_col].astype(str) if title_col else ""
    out["acronym"] = df[acronym_col].astype(str) if acronym_col else ""
    out["source"] = df[source_col].astype(str) if source_col else "CORE"
    out["rank"] = df[rank_col].astype(str) if rank_col else ""

    out["acronym_norm"] = out["acronym"].map(norm)
    out["title_norm"] = out["title"].map(norm)

    return out

CORE_DF = load_core_data()


def extract_conference_acronym(title):
    # Example: "2019 International Joint Conference on Neural Networks (IJCNN), 1-8"
    matches = re.findall(r"\(([A-Za-z0-9]{2,20})\)", title)

    if matches:
        return matches[-1]

    # Example: "IJCNN 2019 ..."
    tokens = re.findall(r"\b[A-Z][A-Z0-9]{1,19}\b", str(title))

    stopwords = {"IEEE", "ACM", "LNCS", "AAAI"}

    for t in tokens:
        if t not in stopwords:
            return t

    return None

def core_quality(rank):
    r = str(rank or "").upper().strip()

    if r == "A*":
        return "Top conference"
    if r == "A":
        return "Excellent conference"
    if r == "B":
        return "Good conference"
    if r == "C":
        return "Recognised conference"

    return "Conference"


def safe_elsevier_error(response, step, title):
    text = response.text[:1000]

    # Elsevier-side temporary/internal failure.
    temporary = (
        response.status_code >= 500
        or "Error transforming XML with XSL" in text
        or "GENERAL_SYSTEM_ERROR" in text
    )

    return {
        "found": False,
        "type": "journal",
        "query": title,
        "step": step,
        "status_code": response.status_code,
        "temporary": temporary,
        "error": text,
        "quota": quota_headers(response),
        "message": (
            "Elsevier API is currently failing for this endpoint. "
            "The request reached Elsevier, but their service returned an internal error."
            if temporary
            else "Elsevier API request failed."
        ),
    }


@app.get("/")
def health():
    return {
        "status": "running",
        "elsevier_configured": bool(ELSEVIER_API_KEY),
        "core_rows": len(CORE_DF),
    }


@app.get("/journal")
def journal_lookup(title: str = Query(...)):
    if not ELSEVIER_API_KEY:
        return {
            "found": False,
            "type": "journal",
            "query": title,
            "temporary": False,
            "error": "Missing ELSEVIER_API_KEY",
        }

    headers = {
        "X-ELS-APIKey": ELSEVIER_API_KEY,
        "Accept": "application/json",
    }

    # Try direct CiteScore title endpoint first.
    direct_url = "https://api.elsevier.com/content/serial/title"
    direct_params = {
        "title": title,
        "view": "CITESCORE",
        "count": 25,
        "httpAccept": "application/json",
    }

    try:
        direct_response = requests.get(
            direct_url,
            headers=headers,
            params=direct_params,
            timeout=20,
        )
    except Exception as e:
        return {
            "found": False,
            "type": "journal",
            "query": title,
            "temporary": True,
            "step": "direct_citescore_title_lookup",
            "error": str(e),
            "message": "Could not reach Elsevier API.",
        }

    if direct_response.status_code == 200:
        try:
            data = direct_response.json()
        except Exception:
            return {
                "found": False,
                "type": "journal",
                "query": title,
                "temporary": True,
                "step": "direct_citescore_title_lookup",
                "error": direct_response.text[:1000],
                "quota": quota_headers(direct_response),
                "message": "Elsevier returned a non-JSON response.",
            }

        entries = data.get("serial-metadata-response", {}).get("entry", [])

        if not entries:
            return {
                "found": False,
                "type": "journal",
                "query": title,
                "temporary": False,
                "quota": quota_headers(direct_response),
                "error": "No journal entries returned by Elsevier.",
            }

        item = exact_match(title, entries)

        if not item:
            return {
                "found": False,
                "type": "journal",
                "query": title,
                "temporary": False,
                "quota": quota_headers(direct_response),
                "error": "No exact title match",
                "candidates": [e.get("dc:title") for e in entries[:10]],
            }

        metrics = extract_best_metric(item)

        return {
            "found": True,
            "type": "journal",
            "query": title,
            "title": item.get("dc:title"),
            "source_id": item.get("source-id"),
            "issn": item.get("prism:issn") or item.get("prism:eIssn"),
            "quota": quota_headers(direct_response),
            **metrics,
        }

    # If Elsevier direct endpoint has temporary server-side failure,
    # return a graceful response instead of crashing.
    direct_error = safe_elsevier_error(
        direct_response,
        "direct_citescore_title_lookup",
        title,
    )

    # Optional fallback: standard lookup then ISSN CiteScore.
    # If direct endpoint is temporarily failing with XSL errors,
    # this may also fail, but we try it so it works when Elsevier fixes one path.
    standard_params = {
        "title": title,
        "view": "STANDARD",
        "count": 25,
        "httpAccept": "application/json",
    }

    try:
        standard_response = requests.get(
            direct_url,
            headers=headers,
            params=standard_params,
            timeout=20,
        )
    except Exception:
        return direct_error

    if standard_response.status_code != 200:
        fallback_error = safe_elsevier_error(
            standard_response,
            "standard_title_lookup",
            title,
        )

        return {
            **direct_error,
            "fallback": fallback_error,
        }

    try:
        standard_data = standard_response.json()
    except Exception:
        return direct_error

    entries = standard_data.get("serial-metadata-response", {}).get("entry", [])

    if not entries:
        return direct_error

    item = exact_match(title, entries)

    if not item:
        return {
            "found": False,
            "type": "journal",
            "query": title,
            "temporary": False,
            "step": "standard_title_lookup",
            "quota": quota_headers(standard_response),
            "error": "No exact title match",
            "candidates": [e.get("dc:title") for e in entries[:10]],
        }

    issn = item.get("prism:issn") or item.get("prism:eIssn")

    if not issn:
        return {
            "found": False,
            "type": "journal",
            "query": title,
            "temporary": False,
            "step": "standard_title_lookup",
            "title": item.get("dc:title"),
            "source_id": item.get("source-id"),
            "quota": quota_headers(standard_response),
            "error": "Exact journal found, but no ISSN returned.",
        }

    metric_url = f"https://api.elsevier.com/content/serial/title/issn/{issn}"
    metric_params = {
        "view": "CITESCORE",
        "httpAccept": "application/json",
    }

    try:
        metric_response = requests.get(
            metric_url,
            headers=headers,
            params=metric_params,
            timeout=20,
        )
    except Exception:
        return direct_error

    if metric_response.status_code != 200:
        metric_error = safe_elsevier_error(
            metric_response,
            "citescore_by_issn",
            title,
        )

        return {
            **direct_error,
            "fallback": metric_error,
            "issn": issn,
        }

    try:
        metric_data = metric_response.json()
    except Exception:
        return direct_error

    metric_entries = metric_data.get("serial-metadata-response", {}).get("entry", [])

    if not metric_entries:
        return direct_error

    metric_item = metric_entries[0]
    metrics = extract_best_metric(metric_item)

    return {
        "found": True,
        "type": "journal",
        "query": title,
        "title": metric_item.get("dc:title") or item.get("dc:title"),
        "source_id": metric_item.get("source-id") or item.get("source-id"),
        "issn": issn,
        "quota": quota_headers(metric_response),
        **metrics,
    }


@app.get("/conference")
def conference_lookup(title: str = Query(...)):
    if CORE_DF.empty:
        return {
            "found": False,
            "type": "conference",
            "query": title,
            "error": "CORE CSV not loaded",
        }

    acronym = extract_conference_acronym(title)
    q_norm = norm(title)

    if acronym:
        a_norm = norm(acronym)
        matches = CORE_DF[CORE_DF["acronym_norm"] == a_norm]

        if not matches.empty:
            row = matches.iloc[0]
            return {
                "found": True,
                "type": "conference",
                "query": title,
                "match_method": "acronym",
                "acronym": row["acronym"],
                "title": row["title"],
                "rank": row["rank"],
                "source": row["source"] or "CORE",
                "quality": core_quality(row["rank"]),
            }

    matches = CORE_DF[CORE_DF["title_norm"] == q_norm]

    if not matches.empty:
        row = matches.iloc[0]
        return {
            "found": True,
            "type": "conference",
            "query": title,
            "match_method": "exact_title",
            "acronym": row["acronym"],
            "title": row["title"],
            "rank": row["rank"],
            "source": row["source"] or "CORE",
            "quality": core_quality(row["rank"]),
        }

    choices = CORE_DF["title_norm"].tolist()
    match = process.extractOne(q_norm, choices, scorer=fuzz.token_set_ratio)

    if match:
        _, score, idx = match

        if score >= 90:
            row = CORE_DF.iloc[idx]
            return {
                "found": True,
                "type": "conference",
                "query": title,
                "match_method": "fuzzy_title",
                "match_score": score,
                "acronym": row["acronym"],
                "title": row["title"],
                "rank": row["rank"],
                "source": row["source"] or "CORE",
                "quality": core_quality(row["rank"]),
            }

    return {
        "found": False,
        "type": "conference",
        "query": title,
        "acronym_detected": acronym,
        "error": "Conference not found in CORE CSV",
    }