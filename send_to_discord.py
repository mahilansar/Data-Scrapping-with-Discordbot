import json
import requests
import time
import os

# -----------------------------
# 🔧 CONFIGURATION
# -----------------------------
WEBHOOK_URL = "http://127.0.0.1:3001/webhook"  # Local webhook endpoint (your Node bot)
WEBHOOK_KEY = "12345"  # Same key as in .env
SEARCH_URL = "https://www.upwork.com/nx/search/jobs/?q=web%20developer"
DATA_FILE = "data1.json"          # Your scraped jobs
POSTED_LOG = "posted_jobs.json"   # Tracks which jobs were already sent
SEND_DELAY = 2                    # seconds between each send
MAX_RETRIES = 3                   # retry times for failed sends

# -----------------------------
# ⚙️ HELPER FUNCTIONS
# -----------------------------

def load_json_file(filename):
    """Load JSON safely (return empty list if not found)"""
    if os.path.exists(filename):
        try:
            with open(filename, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"⚠️ Error reading {filename}: {e}")
    return []

def save_json_file(filename, data):
    """Save JSON safely"""
    try:
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"⚠️ Error saving {filename}: {e}")

def send_to_discord(job):
    """Send one job to Discord webhook"""
    payload = {
        "id": job.get("link"),
        "title": job.get("title"),
        "postedAgo": job.get("postedDate"),
        "budget": job.get("budgetOrTime"),
        "level": job.get("experienceLevel"),
        "fullLink": job.get("link"),
        "descriptionPreview": job.get("description", "")[:400],
        "trackedUrl": SEARCH_URL,
    }

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            res = requests.post(
                WEBHOOK_URL,
                headers={
                    "x-webhook-key": WEBHOOK_KEY,
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=20,
            )

            # 200 = success
            if res.status_code == 200:
                print(f"✅ Sent: {job['title']}")
                return True

            # 429 = rate limited by Discord
            elif res.status_code == 429:
                retry_after = res.headers.get("Retry-After", 5)
                print(f"⚠️ Rate limited. Waiting {retry_after} seconds...")
                time.sleep(float(retry_after) + 2)
                continue

            else:
                print(f"⚠️ Discord returned {res.status_code}: {res.text}")
                time.sleep(3)

        except requests.exceptions.RequestException as e:
            print(f"❌ Attempt {attempt} failed: {e}")
            time.sleep(5)

    print(f"❌ Failed to send: {job['title']} after {MAX_RETRIES} retries.")
    return False

# -----------------------------
# 🚀 MAIN SCRIPT
# -----------------------------
def main():
    # Load all scraped jobs
    jobs = load_json_file(DATA_FILE)
    if not jobs:
        print(f"❌ No jobs found in {DATA_FILE}")
        return
    print(f"📂 Loaded {len(jobs)} jobs from {DATA_FILE}")

    # Load posted jobs log
    posted_links = set(load_json_file(POSTED_LOG))
    print(f"📘 Already posted: {len(posted_links)} jobs")

    sent_count = 0
    skipped_count = 0

    # Loop through and send only new jobs
    for i, job in enumerate(jobs, start=1):
        job_link = job.get("link")
        if not job_link:
            print(f"⚠️ Skipping job with no link (#{i})")
            continue

        if job_link in posted_links:
            skipped_count += 1
            continue

        print(f"\n📤 ({i}/{len(jobs)}) Sending: {job.get('title')}")
        success = send_to_discord(job)

        if success:
            sent_count += 1
            posted_links.add(job_link)
            save_json_file(POSTED_LOG, list(posted_links))
        else:
            print(f"⚠️ Skipped after failure: {job.get('title')}")

        # ⏳ Delay between sends to respect Discord limits
        time.sleep(SEND_DELAY)

    print("\n🎯 Summary:")
    print(f"   ✅ Sent: {sent_count}")
    print(f"   ⏭️ Skipped (already posted): {skipped_count}")
    print(f"   💾 Saved {len(posted_links)} total posted jobs in {POSTED_LOG}")
    print("\n🎉 All done! Check your Discord channel.")

# -----------------------------
# 🧠 RUN
# -----------------------------
if __name__ == "__main__":
    main()
