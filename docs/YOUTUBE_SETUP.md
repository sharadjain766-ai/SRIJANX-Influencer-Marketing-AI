# YouTube Data API v3 — Setup Guide & Compliance Warning

> **Important Round 1 Decision:**  
> **YouTube Data API v3 is NOT our primary Round 1 ML training dataset.** Our primary dataset candidate is **YouNiverse (Zenodo `10.5281/zenodo.4650046`, CC-BY-4.0)**.  
> Keep this guide for optional future/live read-only exploration only — **after** understanding the policy restrictions below.

---

## 1. Critical Policy Restrictions (Section III.E.4)

Review Google's official **YouTube API Services Developer Policies** (`https://developers.google.com/youtube/terms/developer-policies`) before storing or processing any API data:

1. **30-Calendar-Day Storage Limit:** Non-authorized public data fetched via an API key (including titles, descriptions, `viewCount`, `subscriberCount`) **may not be stored for more than 30 calendar days** without refreshing from the live API or permanently deleting it.
2. **Derived Metrics & Extended Retention:** Standard API keys do not allow storing custom derived metrics long-term or replacing raw YouTube metrics. Extended storage (up to 36 calendar months for approved analytics metrics) requires a formal YouTube audit/policy addendum.
3. **Cross-Channel Aggregation Limits:** Combining API metrics across unrelated channels into unified cross-channel leaderboards or analytics dashboards is restricted unless covered by an approved exemption.
4. **AI / ML Training Restrictions:** Using raw YouTube API metadata or statistics to train or fine-tune ML models without explicit authorization carries compliance/revocation risk.
5. **No Historical Per-Video Snapshots:** The Data API returns only *current cumulative* `viewCount` at query time, not historical view counts from past dates.
6. **Deletion Obligations:** User-authorized data requires deletion within **7 calendar days** on direct user request and within **30 calendar days** of revocation.

---

## 2. Setup Steps (If Needed for Optional Non-Persistent Demos Later)

1. Go to **Google Cloud Console** (`https://console.cloud.google.com/`) and create a project (e.g., `spend-it-right-encode27`).
2. Open **APIs & Services → Library**, search for **YouTube Data API v3**, and click **Enable**.
3. Open **APIs & Services → Credentials → Create Credentials → API Key**.
4. Immediately click **Edit / Restrict key** → restrict API access to **YouTube Data API v3** only.
5. Copy the key into your local `.env` file (`YOUTUBE_API_KEY=...`). **Never commit `.env` to GitHub.**
6. Check **APIs & Services → Dashboard → YouTube Data API v3 → Quotas** to verify your project's actual daily quota limit before running any script.
7. Implement a refresh/purge policy so no cached non-authorized YouTube API data persists beyond 30 calendar days.
