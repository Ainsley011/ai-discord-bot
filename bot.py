"""
Discord Bot with Slash Commands
================================
A simple Discord bot using discord.py that demonstrates:
- Slash commands (modern Discord interactions)
- Environment variable configuration
- Basic bot setup with intents
- OpenAI integration for AI-powered responses
- Usage tracking with daily limits per server
"""

import discord
from discord import app_commands
from discord.ext import commands, tasks
import os
from datetime import datetime, time, timezone
from dotenv import load_dotenv
from openai import OpenAI
from database import Database

# ============================================================
# CONFIGURATION
# ============================================================

# Load environment variables from .env file
# This keeps sensitive data like tokens out of the code
load_dotenv()

# Retrieve the bot token from environment variables
# Never hardcode tokens - always use environment variables!
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")

# OpenAI API key for AI-powered commands
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Initialize OpenAI client
# This will be used to make API calls to GPT models
openai_client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

# Usage limits
DAILY_FREE_LIMIT = 20  # Free servers get 20 AI uses per day
PREMIUM_LINK = "https://your-premium-link.com"  # Link to premium upgrade page

# Initialize database for usage tracking
db = Database()

# ============================================================
# BOT SETUP
# ============================================================

# Intents define what events the bot can receive from Discord
# default() gives us basic events without privileged intents
intents = discord.Intents.default()

# Create the bot instance
# - command_prefix is for text commands (we won't use these)
# - intents specifies what events we want to receive
bot = commands.Bot(command_prefix="!", intents=intents)

# ============================================================
# EVENTS
# ============================================================

@bot.event
async def on_ready():
    """
    Called when the bot successfully connects to Discord.
    This is where we sync our slash commands with Discord's servers.
    """
    print(f"✓ Bot is online as: {bot.user}")
    print(f"✓ Bot ID: {bot.user.id}")
    print(f"✓ Connected to {len(bot.guilds)} server(s)")

    # Sync slash commands with Discord
    # This registers our commands so they appear in the Discord UI
    try:
        synced = await bot.tree.sync()
        print(f"✓ Synced {len(synced)} slash command(s)")
    except Exception as e:
        print(f"✗ Failed to sync commands: {e}")

    print("-" * 40)
    print("Bot is ready to receive commands!")

    # Start the daily reset task
    if not daily_reset.is_running():
        daily_reset.start()


# ============================================================
# BACKGROUND TASKS
# ============================================================

@tasks.loop(time=time(hour=0, minute=0, tzinfo=timezone.utc))
async def daily_reset():
    """
    Runs at midnight UTC every day to clean up old usage records.
    The database automatically handles daily resets by tracking dates,
    but this cleans up old data to save storage space.
    """
    print(f"[{datetime.now(timezone.utc)}] Running daily usage cleanup...")
    db.reset_all_usage()
    print("Daily cleanup complete!")


# ============================================================
# SLASH COMMANDS
# ============================================================

@bot.tree.command(name="ping", description="Check if the bot is alive")
async def ping(interaction: discord.Interaction):
    """
    Simple ping command to test if the bot is responding.

    Slash commands use 'interaction' instead of 'ctx' (context).
    We must respond to interactions using interaction.response methods.

    Parameters:
        interaction: The Discord interaction object containing
                    information about who used the command and where.
    """
    # Send a simple response to the user
    # send_message() is the basic way to respond to a slash command
    await interaction.response.send_message("Pong!")


@bot.tree.command(name="ask", description="Ask the AI a question")
@app_commands.describe(question="Your question for the AI")
async def ask(interaction: discord.Interaction, question: str):
    """
    Ask a question to the AI and get a response.

    Uses OpenAI's GPT-3.5-turbo model to generate responses.
    Shows a "thinking..." indicator while waiting for the AI.

    Parameters:
        interaction: The Discord interaction object
        question: The user's question to send to the AI
    """
    # Check if OpenAI is configured
    if not openai_client:
        await interaction.response.send_message(
            embed=discord.Embed(
                title="Configuration Error",
                description="OpenAI API key is not configured. Please add OPENAI_API_KEY to your .env file.",
                color=discord.Color.red()
            )
        )
        return

    # Check usage limits (skip for premium servers)
    if not db.is_premium(interaction.guild_id):
        current_usage = db.get_usage(interaction.guild_id)
        if current_usage >= DAILY_FREE_LIMIT:
            await interaction.response.send_message(
                embed=discord.Embed(
                    title="Daily Limit Reached!",
                    description=(
                        f"This server has used all **{DAILY_FREE_LIMIT}** free AI requests for today.\n\n"
                        f"Upgrade to premium for unlimited access:\n{PREMIUM_LINK}\n\n"
                        "Limits reset at midnight UTC."
                    ),
                    color=discord.Color.orange()
                )
            )
            return

    # Defer the response - this shows "thinking..." to the user
    # Use defer() when your response might take more than 3 seconds
    await interaction.response.defer(thinking=True)

    try:
        # Call OpenAI API
        # Using gpt-3.5-turbo for fast, cost-effective responses
        response = openai_client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {
                    "role": "system",
                    "content": "You are a helpful assistant. Keep responses concise and friendly."
                },
                {
                    "role": "user",
                    "content": question
                }
            ],
            max_tokens=1000  # Limit response length
        )

        # Extract the AI's response text
        ai_response = response.choices[0].message.content

        # Increment usage counter (only for non-premium servers)
        if not db.is_premium(interaction.guild_id):
            db.increment_usage(interaction.guild_id)

        # Create a nice embed for the response
        embed = discord.Embed(
            title="AI Response",
            description=ai_response,
            color=discord.Color.green()
        )
        embed.add_field(name="Your Question", value=question, inline=False)
        embed.set_footer(text="Powered by GPT-3.5-turbo")

        # Send the response using followup (required after defer)
        await interaction.followup.send(embed=embed)

    except Exception as e:
        # Handle any errors gracefully
        # Show a friendly error message instead of crashing
        error_embed = discord.Embed(
            title="Oops! Something went wrong",
            description="I couldn't get a response from the AI. Please try again later.",
            color=discord.Color.red()
        )
        error_embed.add_field(name="Error Details", value=str(e)[:100], inline=False)

        await interaction.followup.send(embed=error_embed)


@bot.tree.command(name="usage", description="Check your server's remaining AI uses for today")
async def usage(interaction: discord.Interaction):
    """
    Shows the server's current usage and remaining AI requests.

    Premium servers get unlimited uses, free servers are limited
    to DAILY_FREE_LIMIT uses per day.
    """
    # Check if server has premium
    if db.is_premium(interaction.guild_id):
        embed = discord.Embed(
            title="Premium Server",
            description="This server has **unlimited** AI uses!",
            color=discord.Color.gold()
        )
        embed.set_footer(text="Thank you for supporting us!")
    else:
        # Get current usage for free servers
        current_usage = db.get_usage(interaction.guild_id)
        remaining = max(0, DAILY_FREE_LIMIT - current_usage)

        # Create progress bar
        filled = int((current_usage / DAILY_FREE_LIMIT) * 10)
        bar = "█" * filled + "░" * (10 - filled)

        embed = discord.Embed(
            title="Daily Usage",
            description=(
                f"**Used today:** {current_usage}/{DAILY_FREE_LIMIT}\n"
                f"**Remaining:** {remaining}\n\n"
                f"[{bar}]\n\n"
                f"Want unlimited? Upgrade to premium:\n{PREMIUM_LINK}"
            ),
            color=discord.Color.blue() if remaining > 5 else discord.Color.orange()
        )
        embed.set_footer(text="Resets at midnight UTC")

    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="premium", description="Check this server's premium status")
async def premium(interaction: discord.Interaction):
    """
    Shows whether the server has premium status.
    Premium servers get unlimited AI uses.
    """
    if db.is_premium(interaction.guild_id):
        embed = discord.Embed(
            title="⭐ Premium Active",
            description=(
                "This server has **premium status**!\n\n"
                "**Benefits:**\n"
                "• Unlimited AI requests\n"
                "• No daily limits\n"
                "• Priority support"
            ),
            color=discord.Color.gold()
        )
        embed.set_footer(text="Thank you for supporting us!")
    else:
        embed = discord.Embed(
            title="Free Tier",
            description=(
                f"This server is on the **free tier**.\n\n"
                f"**Current limits:**\n"
                f"• {DAILY_FREE_LIMIT} AI requests per day\n"
                f"• Resets at midnight UTC\n\n"
                f"**Upgrade to premium:**\n"
                f"{PREMIUM_LINK}\n\n"
                f"Have a key? Use `/activate key:YOUR_KEY`"
            ),
            color=discord.Color.blue()
        )

    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="activate", description="Activate premium with a key")
@app_commands.describe(key="Your premium activation key")
async def activate(interaction: discord.Interaction, key: str):
    """
    Activate premium status for this server using a key.
    Keys are one-time use and tied to a single server.
    """
    # Check if already premium
    if db.is_premium(interaction.guild_id):
        await interaction.response.send_message(
            embed=discord.Embed(
                title="Already Premium",
                description="This server already has premium status!",
                color=discord.Color.gold()
            ),
            ephemeral=True  # Only visible to the user
        )
        return

    # Try to activate the key
    if db.activate_premium(interaction.guild_id, key):
        embed = discord.Embed(
            title="⭐ Premium Activated!",
            description=(
                "Congratulations! This server now has **premium status**!\n\n"
                "**You now have:**\n"
                "• Unlimited AI requests\n"
                "• No daily limits\n"
                "• Priority support\n\n"
                "Thank you for your support!"
            ),
            color=discord.Color.gold()
        )
        await interaction.response.send_message(embed=embed)
    else:
        embed = discord.Embed(
            title="Invalid Key",
            description=(
                "That key is **invalid** or has **already been used**.\n\n"
                "Please check your key and try again.\n\n"
                f"Need a key? Get one here:\n{PREMIUM_LINK}"
            ),
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="summarize", description="Summarize the last 50 messages in this channel")
async def summarize(interaction: discord.Interaction):
    """
    Fetches the last 50 messages and provides an AI summary.
    Useful for catching up on conversations.
    """
    # Check if OpenAI is configured
    if not openai_client:
        await interaction.response.send_message(
            embed=discord.Embed(
                title="Configuration Error",
                description="OpenAI API key is not configured.",
                color=discord.Color.red()
            )
        )
        return

    # Check usage limits (skip for premium servers)
    if not db.is_premium(interaction.guild_id):
        current_usage = db.get_usage(interaction.guild_id)
        if current_usage >= DAILY_FREE_LIMIT:
            await interaction.response.send_message(
                embed=discord.Embed(
                    title="Daily Limit Reached!",
                    description=(
                        f"This server has used all **{DAILY_FREE_LIMIT}** free AI requests for today.\n\n"
                        f"Upgrade to premium for unlimited access:\n{PREMIUM_LINK}"
                    ),
                    color=discord.Color.orange()
                )
            )
            return

    # Defer while fetching and processing
    await interaction.response.defer(thinking=True)

    try:
        # Fetch last 50 messages from the channel
        messages = []
        async for msg in interaction.channel.history(limit=50):
            if not msg.author.bot:  # Skip bot messages
                messages.append(f"{msg.author.display_name}: {msg.content}")

        messages.reverse()  # Put in chronological order

        if not messages:
            await interaction.followup.send(
                embed=discord.Embed(
                    title="No Messages",
                    description="No recent messages found to summarize.",
                    color=discord.Color.orange()
                )
            )
            return

        conversation = "\n".join(messages)

        # Call OpenAI to summarize
        response = openai_client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {
                    "role": "system",
                    "content": "Summarize this Discord conversation concisely. Highlight key points, decisions, and topics discussed. Keep it brief and easy to read."
                },
                {
                    "role": "user",
                    "content": conversation
                }
            ],
            max_tokens=500
        )

        summary = response.choices[0].message.content

        # Increment usage
        if not db.is_premium(interaction.guild_id):
            db.increment_usage(interaction.guild_id)

        embed = discord.Embed(
            title="Channel Summary",
            description=summary,
            color=discord.Color.purple()
        )
        embed.set_footer(text=f"Summarized {len(messages)} messages")

        await interaction.followup.send(embed=embed)

    except Exception as e:
        error_embed = discord.Embed(
            title="Oops! Something went wrong",
            description="I couldn't summarize the messages.",
            color=discord.Color.red()
        )
        error_embed.add_field(name="Error", value=str(e)[:100], inline=False)
        await interaction.followup.send(embed=error_embed)


@bot.tree.command(name="explain", description="Get a simple explanation of any topic")
@app_commands.describe(topic="The topic you want explained simply")
async def explain(interaction: discord.Interaction, topic: str):
    """
    Explains a topic in simple terms, like explaining to a 5-year-old.
    Great for learning complex concepts.
    """
    # Check if OpenAI is configured
    if not openai_client:
        await interaction.response.send_message(
            embed=discord.Embed(
                title="Configuration Error",
                description="OpenAI API key is not configured.",
                color=discord.Color.red()
            )
        )
        return

    # Check usage limits
    if not db.is_premium(interaction.guild_id):
        current_usage = db.get_usage(interaction.guild_id)
        if current_usage >= DAILY_FREE_LIMIT:
            await interaction.response.send_message(
                embed=discord.Embed(
                    title="Daily Limit Reached!",
                    description=(
                        f"This server has used all **{DAILY_FREE_LIMIT}** free AI requests for today.\n\n"
                        f"Upgrade to premium for unlimited access:\n{PREMIUM_LINK}"
                    ),
                    color=discord.Color.orange()
                )
            )
            return

    await interaction.response.defer(thinking=True)

    try:
        response = openai_client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {
                    "role": "system",
                    "content": "Explain this like I'm 5 years old. Use simple words, fun analogies, and make it easy to understand. Keep it friendly and engaging."
                },
                {
                    "role": "user",
                    "content": topic
                }
            ],
            max_tokens=800
        )

        explanation = response.choices[0].message.content

        # Increment usage
        if not db.is_premium(interaction.guild_id):
            db.increment_usage(interaction.guild_id)

        embed = discord.Embed(
            title=f"Explaining: {topic}",
            description=explanation,
            color=discord.Color.teal()
        )
        embed.set_footer(text="Explained simply")

        await interaction.followup.send(embed=embed)

    except Exception as e:
        error_embed = discord.Embed(
            title="Oops! Something went wrong",
            description="I couldn't explain that topic.",
            color=discord.Color.red()
        )
        error_embed.add_field(name="Error", value=str(e)[:100], inline=False)
        await interaction.followup.send(embed=error_embed)


@bot.tree.command(name="translate", description="Translate text to another language (Premium only)")
@app_commands.describe(text="The text to translate", language="Target language (e.g., Spanish, French, Japanese)")
async def translate(interaction: discord.Interaction, text: str, language: str):
    """
    Translates text to a specified language.
    This is a premium-only feature.
    """
    # Premium check first
    if not db.is_premium(interaction.guild_id):
        await interaction.response.send_message(
            embed=discord.Embed(
                title="⭐ Premium Feature",
                description=(
                    "Translation is a **premium-only** feature.\n\n"
                    f"Upgrade to premium to unlock:\n{PREMIUM_LINK}\n\n"
                    f"Have a key? Use `/activate key:YOUR_KEY`"
                ),
                color=discord.Color.gold()
            )
        )
        return

    # Check if OpenAI is configured
    if not openai_client:
        await interaction.response.send_message(
            embed=discord.Embed(
                title="Configuration Error",
                description="OpenAI API key is not configured.",
                color=discord.Color.red()
            )
        )
        return

    await interaction.response.defer(thinking=True)

    try:
        response = openai_client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {
                    "role": "system",
                    "content": f"You are a translator. Translate the following text to {language}. Only respond with the translation, nothing else."
                },
                {
                    "role": "user",
                    "content": text
                }
            ],
            max_tokens=1000
        )

        translation = response.choices[0].message.content

        embed = discord.Embed(
            title=f"Translation to {language}",
            color=discord.Color.blue()
        )
        embed.add_field(name="Original", value=text, inline=False)
        embed.add_field(name="Translation", value=translation, inline=False)
        embed.set_footer(text="⭐ Premium Feature")

        await interaction.followup.send(embed=embed)

    except Exception as e:
        error_embed = discord.Embed(
            title="Oops! Something went wrong",
            description="I couldn't translate that text.",
            color=discord.Color.red()
        )
        error_embed.add_field(name="Error", value=str(e)[:100], inline=False)
        await interaction.followup.send(embed=error_embed)


# ============================================================
# RUN THE BOT
# ============================================================

if __name__ == "__main__":
    # Validate that we have a token before attempting to run
    if not DISCORD_TOKEN:
        print("ERROR: DISCORD_TOKEN not found!")
        print("Make sure you have a .env file with DISCORD_TOKEN=your_token_here")
        exit(1)

    print("Starting bot...")
    print("-" * 40)

    # Start the bot - this blocks until the bot is stopped
    # The bot will automatically reconnect if disconnected
    bot.run(DISCORD_TOKEN)
