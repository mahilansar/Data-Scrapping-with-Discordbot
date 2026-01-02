"""
Main Automation Script - Upwork Discord Bot
Runs all processes step by step:
1. Start Discord Bot Server
2. Scrape Upwork Jobs
3. Send Jobs to Discord
"""

import os
import sys
import asyncio
import threading
import time
import json
import requests
from flask import Flask, request, jsonify
import discord
from dotenv import load_dotenv
import scraper  # Import the scraper module

# Load environment variables
load_dotenv()

# ============================================================================
# 🔧 CONFIGURATION
# ============================================================================
# Discord Bot Configuration
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
WEBHOOK_KEY = os.getenv('WEBHOOK_KEY', '12345')
CHANNEL_ID = os.getenv('CHANNEL_ID_WEBDEV')
PORT = int(os.getenv('PORT', 3001))

# Scraper Configuration (loaded from scraper.py)
# Note: scraper.py uses its own configuration
# SEARCH_URL will be set from scraper.py after import

# File Configuration
DATA_FILE = "data.json"  # Scraped jobs file (same as scraper.py)
POSTED_LOG = "posted_jobs.json"  # Tracks posted jobs
SEND_DELAY = 2  # seconds between each send
MAX_RETRIES = 3  # retry times for failed sends

# Server Configuration
WEBHOOK_URL = f"http://127.0.0.1:{PORT}/webhook"

# ============================================================================
# 🧱 DISCORD BOT SERVER SETUP
# ============================================================================

# Initialize Flask app
app = Flask(__name__)
app.config['JSON_AS_ASCII'] = False

# Initialize Discord client
intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.guild_messages = True

client = discord.Client(intents=intents)

# Store channel reference and event loop
discord_channel = None
bot_loop = None
server_ready = False

# ✅ When bot is ready
@client.event
async def on_ready():
    global discord_channel, bot_loop, server_ready
    # Capture the event loop that the bot is using
    bot_loop = asyncio.get_event_loop()
    print(f'🤖 Bot logged in as {client.user}')
    # Fetch the channel
    try:
        discord_channel = client.get_channel(int(CHANNEL_ID))
        if discord_channel is None:
            discord_channel = await client.fetch_channel(int(CHANNEL_ID))
        print(f'✅ Connected to channel: {discord_channel.name if discord_channel else "Unknown"}')
        server_ready = True
    except Exception as e:
        print(f'❌ Error fetching channel: {e}')

# 🧾 Function to format message for Discord
def format_job_message(job):
    return (
        f"**{job.get('title', 'Unknown Job')}**\n"
        f"Posted: {job.get('postedAgo', 'Unknown')}\n"
        f"Experience: {job.get('level', 'N/A')}\n"
        f"Budget: {job.get('budget', 'N/A')}\n\n"
        f"{job.get('descriptionPreview', '')}\n\n"
        f"[View Job]({job.get('fullLink', '#')})"
    )

# 🧵 Function to send job to Discord
async def post_job_to_discord(job):
    try:
        global discord_channel
        if discord_channel is None:
            discord_channel = client.get_channel(int(CHANNEL_ID))
            if discord_channel is None:
                discord_channel = await client.fetch_channel(int(CHANNEL_ID))
        
        if not discord_channel:
            print("❌ Channel not found!")
            return
        
        # Post job summary
        message_content = format_job_message(job)
        message = await discord_channel.send(message_content)
        
        # Create a thread for full job details
        thread_name = f"Details: {job.get('title', 'Job Details')[:80]}"
        await message.create_thread(name=thread_name, auto_archive_duration=1440)  # 24 hours
        
        print(f"✅ Posted: {job.get('title', 'Unknown')}")
    except Exception as err:
        print(f"❌ Error posting job: {err}")

# Helper to run async function from sync context
def run_async_in_loop(coro):
    """Run async function in the bot's event loop"""
    global bot_loop
    if bot_loop is None:
        # Bot not ready yet, wait a bit and retry
        for _ in range(20):  # Wait up to 10 seconds
            time.sleep(0.5)
            if bot_loop is not None:
                break
        if bot_loop is None:
            raise RuntimeError("Bot event loop not available. Bot may not be ready yet.")
    
    # Use the bot's event loop
    future = asyncio.run_coroutine_threadsafe(coro, bot_loop)
    return future.result(timeout=30)

# 🌐 Webhook endpoint for Python scraper
@app.route('/webhook', methods=['POST'])
def webhook():
    key = request.headers.get('x-webhook-key')
    
    if key != WEBHOOK_KEY:
        return jsonify({'error': 'Unauthorized'}), 401
    
    job = request.get_json()
    
    if not job or not job.get('title'):
        return jsonify({'error': 'Invalid job data'}), 400
    
    # Run async function in bot's event loop
    try:
        run_async_in_loop(post_job_to_discord(job))
        return jsonify({'success': True})
    except Exception as e:
        print(f"❌ Error in webhook: {e}")
        return jsonify({'error': 'Failed to post job'}), 500

# Health check endpoint
@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'ready': server_ready})

# ============================================================================
# 🌐 SCRAPER FUNCTIONS (Using scraper.py module)
# ============================================================================

def run_scraper():
    """Run the scraper from scraper.py module"""
    print("\n" + "="*60)
    print("📊 STEP 2: SCRAPING UPWORK JOBS")
    print("="*60)
    
    try:
        # Import and run the scraper
        jobs = scraper.scrape_upwork()
        if jobs:
            print(f"✅ Successfully scraped {len(jobs)} jobs")
        else:
            print("⚠️ No jobs were scraped")
        return jobs
    except Exception as e:
        print(f"❌ Error during scraping: {e}")
        import traceback
        traceback.print_exc()
        return []

# ============================================================================
# 📤 SEND TO DISCORD FUNCTIONS
# ============================================================================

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
    # Get the search URL from scraper module
    search_url = getattr(scraper, 'url', 'https://www.upwork.com/nx/search/jobs/')
    
    payload = {
        "id": job.get("link"),
        "title": job.get("title"),
        "postedAgo": job.get("postedDate"),
        "budget": job.get("budgetOrTime"),
        "level": job.get("experienceLevel"),
        "fullLink": job.get("link"),
        "descriptionPreview": job.get("description", "")[:400],
        "trackedUrl": search_url,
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

def delete_data_file():
    """Delete the data.json file after sending jobs"""
    try:
        if os.path.exists(DATA_FILE):
            os.remove(DATA_FILE)
            print(f"🗑️ Deleted {DATA_FILE} file")
            return True
        else:
            print(f"⚠️ {DATA_FILE} file not found, nothing to delete")
            return False
    except Exception as e:
        print(f"❌ Error deleting {DATA_FILE}: {e}")
        return False

def send_jobs_to_discord():
    """Send all scraped jobs to Discord"""
    print("\n" + "="*60)
    print("📤 STEP 3: SENDING JOBS TO DISCORD")
    print("="*60)
    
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
    
    # Delete data.json file after sending
    print("\n" + "="*60)
    print("🧹 CLEANING UP")
    print("="*60)
    delete_data_file()
    print("\n🎉 All done! Check your Discord channel.")

# ============================================================================
# 🚀 SERVER FUNCTIONS
# ============================================================================

def run_server():
    """Run Flask server"""
    print(f'🌍 Webhook server running on port {PORT}')
    app.run(host='0.0.0.0', port=PORT, debug=False, use_reloader=False)

def run_bot():
    """Run Discord bot"""
    try:
        client.run(DISCORD_TOKEN)
    except Exception as e:
        print(f"❌ Bot error: {e}")

def wait_for_server(max_wait=30):
    """Wait for server to be ready"""
    print("⏳ Waiting for server to be ready...")
    for i in range(max_wait):
        try:
            response = requests.get(f"http://127.0.0.1:{PORT}/health", timeout=2)
            if response.status_code == 200:
                data = response.json()
                if data.get('ready', False):
                    print("✅ Server is ready!")
                    return True
        except:
            pass
        time.sleep(1)
        if i % 5 == 0:
            print(f"   Still waiting... ({i}/{max_wait}s)")
    return False

# ============================================================================
# 🎯 MAIN EXECUTION
# ============================================================================

def main():
    """Main execution function"""
    print("\n" + "="*60)
    print("🚀 UPWORK DISCORD BOT - AUTOMATION SCRIPT")
    print("="*60)
    
    # Validate environment variables
    if not DISCORD_TOKEN or not CHANNEL_ID:
        print("❌ Missing required environment variables in .env file!")
        print("   Required: DISCORD_TOKEN, CHANNEL_ID_WEBDEV")
        sys.exit(1)
    
    # Step 1: Start Discord Bot Server
    print("\n" + "="*60)
    print("🤖 STEP 1: STARTING DISCORD BOT SERVER")
    print("="*60)
    
    # Start Discord bot in a separate thread
    bot_thread = threading.Thread(target=run_bot, daemon=True)
    bot_thread.start()
    
    # Start Flask server in a separate thread
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()
    
    # Wait for server to be ready
    if not wait_for_server():
        print("❌ Server failed to start in time. Exiting.")
        sys.exit(1)
    
    # Small delay to ensure everything is ready
    time.sleep(2)
    
    # Step 2: Scrape Upwork Jobs using scraper.py
    try:
        jobs = run_scraper()
        if not jobs:
            print("⚠️ No jobs were scraped. Skipping Discord sending step.")
        else:
            # Step 3: Send Jobs to Discord
            try:
                send_jobs_to_discord()
            except KeyboardInterrupt:
                print("\n⚠️ Sending interrupted by user.")
            except Exception as e:
                print(f"\n❌ Error during sending: {e}")
                import traceback
                traceback.print_exc()
    except KeyboardInterrupt:
        print("\n⚠️ Scraping interrupted by user.")
    except Exception as e:
        print(f"\n❌ Error during scraping: {e}")
        import traceback
        traceback.print_exc()
    
    # Final message
    print("\n" + "="*60)
    print("✅ AUTOMATION COMPLETE")
    print("="*60)
    print("\n💡 The Discord bot server is still running in the background.")
    print("   Press Ctrl+C to exit and stop the server.")
    print("\n⏳ Keeping server running... (Press Ctrl+C to stop)")
    
    # Keep server running
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n🛑 Shutting down...")
        try:
            asyncio.run(client.close())
        except:
            pass
        sys.exit(0)

if __name__ == '__main__':
    main()

