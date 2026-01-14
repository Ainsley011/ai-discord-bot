"""
Discord Bot with Slash Commands
================================
A simple Discord bot using discord.py that demonstrates:
- Slash commands (modern Discord interactions)
- Environment variable configuration
- Basic bot setup with intents
- OpenAI integration for AI-powered responses
"""

import discord
from discord import app_commands
from discord.ext import commands
import os
from dotenv import load_dotenv
from openai import OpenAI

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
