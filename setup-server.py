"""
Discord Bot Server - Python Version
Receives webhook requests and posts jobs to Discord with threads
"""

import os
import asyncio
import threading
import time
from flask import Flask, request, jsonify
import discord
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# 🧠 Load from .env
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
WEBHOOK_KEY = os.getenv('WEBHOOK_KEY')
CHANNEL_ID = os.getenv('CHANNEL_ID_WEBDEV')

if not DISCORD_TOKEN or not WEBHOOK_KEY or not CHANNEL_ID:
    print("❌ Missing required environment variables in .env file!")
    exit(1)

# Initialize Flask app
app = Flask(__name__)
app.config['JSON_AS_ASCII'] = False

# 🧱 Initialize Discord client
intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.guild_messages = True

client = discord.Client(intents=intents)

# Store channel reference and event loop
discord_channel = None
bot_loop = None

# ✅ When bot is ready
@client.event
async def on_ready():
    global discord_channel, bot_loop
    # Capture the event loop that the bot is using
    bot_loop = asyncio.get_event_loop()
    print(f'🤖 Bot logged in as {client.user}')
    # Fetch the channel
    try:
        discord_channel = client.get_channel(int(CHANNEL_ID))
        if discord_channel is None:
            discord_channel = await client.fetch_channel(int(CHANNEL_ID))
        print(f'✅ Connected to channel: {discord_channel.name if discord_channel else "Unknown"}')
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
        for _ in range(10):  # Wait up to 5 seconds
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

# 🚀 Start Flask server
def run_server():
    PORT = int(os.getenv('PORT', 3001))
    print(f'🌍 Webhook server running on port {PORT}')
    app.run(host='0.0.0.0', port=PORT, debug=False, use_reloader=False)

# Run bot in a separate thread
def run_bot():
    # client.run() will create and manage its own event loop
    # The loop will be captured in on_ready() event
    try:
        client.run(DISCORD_TOKEN)
    except Exception as e:
        print(f"❌ Bot error: {e}")

# Main function to start both bot and server
def main():
    # Start Discord bot in a separate thread
    bot_thread = threading.Thread(target=run_bot, daemon=True)
    bot_thread.start()
    
    # Give bot a moment to start
    time.sleep(2)
    
    # Start Flask server in main thread
    try:
        run_server()
    except KeyboardInterrupt:
        print("\n🛑 Shutting down...")
        asyncio.run(client.close())

if __name__ == '__main__':
    main()
