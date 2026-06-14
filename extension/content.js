console.log("Scholar Scopus Rank loaded");

const API_BASE = "http://127.0.0.1:8000";

function normalizeText(text) {
  return String(text || "")
    .replace(/\u00A0/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function cleanVenue(rawText) {
  if (!rawText) return null;

  let venue = normalizeText(rawText);

  venue = venue.split(",")[0].trim();

  venue = venue.replace(/\s+\d+\s*\(\d+\)\s*$/g, "");
  venue = venue.replace(/\s+\d+$/g, "");

  return venue.trim();
}

function isLikelyJournal(venue) {
  if (!venue) return false;

  const v = venue.toLowerCase();

  if (v.includes("conference")) return false;
  if (v.includes("proceedings")) return false;
  if (v.includes("symposium")) return false;
  if (v.includes("workshop")) return false;
  if (v.includes("university")) return false;
  if (/^\d{4}\s/.test(v)) return false;

  return true;
}

function createBadge(status, text) {
  const badge = document.createElement("span");
  badge.className = "scopus-quality-badge";
  badge.textContent = " " + text;
  badge.style.marginLeft = "8px";
  badge.style.padding = "2px 6px";
  badge.style.borderRadius = "6px";
  badge.style.fontSize = "12px";
  badge.style.fontWeight = "600";

  if (status === "elite") {
    badge.style.background = "#dff5e1";
    badge.style.color = "#137333";
  } else if (status === "good") {
    badge.style.background = "#e8f0fe";
    badge.style.color = "#174ea6";
  } else if (status === "loading") {
    badge.style.background = "#fff4ce";
    badge.style.color = "#8a6d00";
  } else {
    badge.style.background = "#fce8e6";
    badge.style.color = "#a50e0e";
  }

  return badge;
}

function getVenueType(venue) {
  const v = venue.toLowerCase();

  if (
    v.includes("conference") ||
    v.includes("symposium") ||
    v.includes("workshop") ||
    v.includes("congress")
  ) {
    return "conference";
  }

  return "journal";
}

async function lookupVenue(venue) {
  const endpoint =
    getVenueType(venue) === "conference"
      ? "conference"
      : "journal";

  const url =
    `${API_BASE}/${endpoint}?title=${encodeURIComponent(venue)}`;

  const res = await fetch(url);

  if (!res.ok) {
    throw new Error(`Backend error: ${res.status}`);
  }

  return await res.json();
}

function badgeStatus(percentile) {
  const p = Number(percentile);

  if (p >= 90) return "elite";
  if (p >= 75) return "good";
  return "low";
}

function badgeText(data) {

  if (data.type === "conference") {
    return `${data.source || "CORE"} ${data.rank}`;
  }

  const parts = [];

  if (data.percentile != null) {
    parts.push(`P${data.percentile}`);
  }

  if (data.cite_score) {
    parts.push(`CiteScore ${data.cite_score}`);
  }

  if (data.quality) {
    parts.push(data.quality);
  }

  if (data.year) {
    parts.push(data.year);
  }

  return parts.join(" | ");
}
/* Author profile page */
function getAuthorVenue(row) {
  const grayLines = row.querySelectorAll(".gs_gray");
  if (grayLines.length < 2) return null;
  return cleanVenue(grayLines[1].innerText);
}

async function annotateAuthorRow(row) {
  if (row.dataset.scopusAnnotated) return;

  const title = row.querySelector(".gsc_a_at");
  const venue = getAuthorVenue(row);

  if (!title || !venue) return;

  await annotateElement(row, title, venue);
}

/* Scholar search page */
function getSearchVenue(result) {
  const meta = result.querySelector(".gs_a");
  if (!meta) return null;

  const text = normalizeText(meta.innerText);

  // Common Scholar pattern:
  // Authors - Journal Name, 2024 - Publisher
  const parts = text.split(" - ");
  if (parts.length < 2) return null;

  return cleanVenue(parts[1]);
}

async function annotateSearchResult(result) {
  if (result.dataset.scopusAnnotated) return;

  const title = result.querySelector(".gs_rt");
  const venue = getSearchVenue(result);

  if (!title || !venue) return;

  await annotateElement(result, title, venue);
}

async function annotateElement(container, titleElement, venue) {
  container.dataset.scopusAnnotated = "true";

  const badge = createBadge("loading", `Checking ${venue}`);
  titleElement.appendChild(badge);

  try {
    const data = await lookupVenue(venue);

    if (!data.found) {
      badge.remove();
      return;
    }

    badge.textContent = " " + badgeText(data);

    const status = badgeStatus(data.percentile);
    const styled = createBadge(status, badge.textContent.trim());

    badge.replaceWith(styled);

    styled.title = [
      data.title ? `Journal: ${data.title}` : null,
      data.rank ? `Rank: ${data.rank}` : null,
      data.subject_code ? `Subject code: ${data.subject_code}` : null,
      data.year ? `Year: ${data.year}` : null
    ].filter(Boolean).join("\n");

  } catch (err) {
    console.error(err);
    badge.textContent = " Backend not running";
    badge.style.background = "#fce8e6";
    badge.style.color = "#a50e0e";
  }
}

let extensionAlive = true;
let observer = null;
let debounceTimer = null;

async function isEnabledSafe() {
  try {
    if (typeof chrome === "undefined" || !chrome.runtime || !chrome.runtime.id) {
      extensionAlive = false;
      return false;
    }

    const result = await chrome.storage.sync.get({ enabled: false });
    return result.enabled === true;
  } catch (err) {
    extensionAlive = false;

    if (observer) {
      observer.disconnect();
    }

    console.warn("Extension context invalidated. Refresh this Scholar tab.");
    return false;
  }
}

async function runAnnotationsSafe() {
  if (!extensionAlive) return;

  const enabled = await isEnabledSafe();
  if (!enabled) {
    console.log("Scholar Scopus labels disabled");
    return;
  }

  console.log("Scholar Scopus labels enabled");

  document.querySelectorAll(".gsc_a_tr").forEach(row => {
    annotateAuthorRow(row);
  });

  document.querySelectorAll(".gs_r").forEach(result => {
    annotateSearchResult(result);
  });
}

function scheduleRun() {
  if (!extensionAlive) return;

  clearTimeout(debounceTimer);

  debounceTimer = setTimeout(() => {
    runAnnotationsSafe().catch(err => {
      console.warn("Annotation stopped:", err);
      extensionAlive = false;

      if (observer) {
        observer.disconnect();
      }
    });
  }, 300);
}

scheduleRun();

observer = new MutationObserver(() => {
  scheduleRun();
});

observer.observe(document.body, {
  childList: true,
  subtree: true
});