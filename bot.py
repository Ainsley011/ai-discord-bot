import discord
from discord import app_commands
from discord.ext import commands
import openai
import os
from dotenv import load_dotenv
from database import Database

# Load environment variables from .env file
load_dotenv()

# Get tokens from environment
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Set up OpenAI
openai.api_key = OPENAI_API_KEY

# Bot setup with required intents
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# Initialize database
db = Database()

# ----- Configuration -----
FREE_DAILY_LIMIT = 20
PREMIUM_LINK = "https://your-patreon-or-kofi-link.com"


# ----- Helper Functions -----
async def check_usage(guild_id: int) -> tuple[bool, int]:
    """Check if server can use AI commands. Returns (can_use, remaining)."""
    if db.is_premium(guild_id):
        return True, -1  # -1 means unlimited

    usage = db.get_usage(guild_id)
    remaining = FREE_DAILY_LIMIT - usage
    return remaining > 0, remaining


async def call_ai(prompt: str, system_prompt: str = "You are a helpful assistant.") -> str:
    """Call OpenAI API and return response."""
    try:
        response = openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            max_tokens=1000
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error calling AI: {str(e)}"


def create_embed(title: str, description: str, color: discord.Color = discord.Color.blue()) -> discord.Embed:
    """Create a nice looking embed."""
    embed = discord.Embed(title=title, description=description, color=color)
    embed.set_footer(text="AI Assistant Bot")
    return embed


# ----- Events -----
@bot.event
async def on_ready():
    """Called when bot is ready and connected."""
    print(f"Bot is online as {bot.user}")
    print(f"Connected to {len(bot.guilds)} servers")

    # Sync slash commands with Discord
    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} slash commands")
    except Exception as e:
        print(f"Failed to sync commands: {e}")


# ----- Slash Commands -----
@bot.tree.command(name="ping", description="Check if the bot is alive")
async def ping(interaction: discord.Interaction):
    """Simple ping command to test the bot."""
    await interaction.response.send_message(
        embed=create_embed("Pong!", f"Latency: {round(bot.latency * 1000)}ms", discord.Color.green())
    )


@bot.tree.command(name="ask", description="Ask the AI a question")
@app_commands.describe(question="Your question for the AI")
async def ask(interaction: discord.Interaction, question: str):
    """Ask the AI any question."""
    # Check usage limits
    can_use, remaining = await check_usage(interaction.guild_id)
    if not can_use:
        await interaction.response.send_message(
            embed=create_embed(
                "Daily Limit Reached",
                f"You've used all {FREE_DAILY_LIMIT} free questions today.\n\n"
                f"Upgrade to premium for unlimited access:\n{PREMIUM_LINK}",
                discord.Color.red()
            )
        )
        return

    # Show thinking message
    await interaction.response.defer(thinking=True)

    # Call AI
    response = await call_ai(question)

    # Increment usage
    db.increment_usage(interaction.guild_id)

    # Build response
    embed = create_embed("AI Response", response)
    if remaining > 0:
        embed.set_footer(text=f"Uses remaining today: {remaining - 1}")
    else:
        embed.set_footer(text="Premium - Unlimited uses")

    await interaction.followup.send(embed=embed)


@bot.tree.command(name="explain", description="Get a simple explanation of a topic")
@app_commands.describe(topic="The topic you want explained simply")
async def explain(interaction: discord.Interaction, topic: str):
    """Explain a topic in simple terms."""
    can_use, remaining = await check_usage(interaction.guild_id)
    if not can_use:
        await interaction.response.send_message(
            embed=create_embed(
                "Daily Limit Reached",
                f"Upgrade to premium for unlimited access:\n{PREMIUM_LINK}",
                discord.Color.red()
            )
        )
        return

    await interaction.response.defer(thinking=True)

    response = await call_ai(
        topic,
        system_prompt="Explain the following topic like I'm 5 years old. Keep it simple, friendly, and use analogies."
    )

    db.increment_usage(interaction.guild_id)

    embed = create_embed(f"Explaining: {topic}", response, discord.Color.purple())
    await interaction.followup.send(embed=embed)


@bot.tree.command(name="summarize", description="Summarize the last 50 messages in this channel")
async def summarize(interaction: discord.Interaction):
    """Summarize recent chat messages."""
    can_use, remaining = await check_usage(interaction.guild_id)
    if not can_use:
        await interaction.response.send_message(
            embed=create_embed(
                "Daily Limit Reached",
                f"Upgrade to premium for unlimited access:\n{PREMIUM_LINK}",
                discord.Color.red()
            )
        )
        return

    await interaction.response.defer(thinking=True)

    # Fetch last 50 messages
    messages = []
    async for msg in interaction.channel.history(limit=50):
        if not msg.author.bot:  # Skip bot messages
            messages.append(f"{msg.author.display_name}: {msg.content}")

    messages.reverse()  # Put in chronological order
    conversation = "\n".join(messages)

    if not conversation.strip():
        await interaction.followup.send(
            embed=create_embed("No Messages", "No recent messages to summarize.", discord.Color.orange())
        )
        return

    response = await call_ai(
        conversation,
        system_prompt="Summarize this Discord conversation concisely. Highlight key points and decisions made. Keep it brief."
    )

    db.increment_usage(interaction.guild_id)

    embed = create_embed("Channel Summary", response, discord.Color.gold())
    await interaction.followup.send(embed=embed)


@bot.tree.command(name="translate", description="Translate text to another language (Premium)")
@app_commands.describe(text="Text to translate", language="Target language (e.g., Spanish, French, Japanese)")
async def translate(interaction: discord.Interaction, text: str, language: str):
    """Translate text - Premium only."""
    # Premium check
    if not db.is_premium(interaction.guild_id):
        await interaction.response.send_message(
            embed=create_embed(
                "Premium Feature",
                f"Translation is a premium feature.\n\nUpgrade here:\n{PREMIUM_LINK}",
                discord.Color.red()
            )
        )
        return

    await interaction.response.defer(thinking=True)

    response = await call_ai(
        f"Translate this to {language}: {text}",
        system_prompt=f"You are a translator. Translate the user's text to {language}. Only respond with the translation, nothing else."
    )

    embed = create_embed(f"Translation to {language}", response, discord.Color.teal())
    embed.add_field(name="Original", value=text, inline=False)
    await interaction.followup.send(embed=embed)


# ----- Usage & Premium Commands -----
@bot.tree.command(name="usage", description="Check your server's daily usage")
async def usage(interaction: discord.Interaction):
    """Check remaining daily uses."""
    if db.is_premium(interaction.guild_id):
        await interaction.response.send_message(
            embed=create_embed(
                "Premium Server",
                "This server has unlimited AI uses!",
                discord.Color.gold()
            )
        )
        return

    used = db.get_usage(interaction.guild_id)
    remaining = FREE_DAILY_LIMIT - used

    embed = create_embed(
        "Daily Usage",
        f"**Used today:** {used}/{FREE_DAILY_LIMIT}\n"
        f"**Remaining:** {remaining}\n\n"
        f"Want unlimited? Upgrade to premium:\n{PREMIUM_LINK}",
        discord.Color.blue()
    )
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="premium", description="Check premium status or activate a key")
@app_commands.describe(key="Your premium activation key (optional)")
async def premium(interaction: discord.Interaction, key: str = None):
    """Check or activate premium."""
    if key:
        # Try to activate key
        if db.activate_premium(interaction.guild_id, key):
            await interaction.response.send_message(
                embed=create_embed(
                    "Premium Activated!",
                    "This server now has unlimited AI access.\n\nThank you for your support!",
                    discord.Color.gold()
                )
            )
        else:
            await interaction.response.send_message(
                embed=create_embed(
                    "Invalid Key",
                    "That key is invalid or already used.\n\n"
                    f"Get a key here:\n{PREMIUM_LINK}",
                    discord.Color.red()
                ),
                ephemeral=True  # Only visible to the user
            )
    else:
        # Check status
        if db.is_premium(interaction.guild_id):
            await interaction.response.send_message(
                embed=create_embed(
                    "Premium Active",
                    "This server has premium access with unlimited AI uses!",
                    discord.Color.gold()
                )
            )
        else:
            await interaction.response.send_message(
                embed=create_embed(
                    "Free Tier",
                    f"This server is on the free tier ({FREE_DAILY_LIMIT} uses/day).\n\n"
                    f"Get premium for unlimited access:\n{PREMIUM_LINK}\n\n"
                    f"Have a key? Use `/premium key:YOUR_KEY`",
                    discord.Color.blue()
                )
            )


@bot.tree.command(name="help", description="Show all available commands")
async def help_command(interaction: discord.Interaction):
    """Show help information."""
    embed = discord.Embed(
        title="AI Assistant Bot - Commands",
        description="Here are all available commands:",
        color=discord.Color.blue()
    )

    embed.add_field(
        name="Free Commands",
        value=(
            "**/ask** - Ask the AI any question\n"
            "**/explain** - Get simple explanations\n"
            "**/summarize** - Summarize recent chat\n"
            "**/usage** - Check daily usage\n"
            "**/premium** - Check/activate premium\n"
            "**/ping** - Test bot latency"
        ),
        inline=False
    )

    embed.add_field(
        name="Premium Commands",
        value=(
            "**/translate** - Translate text to any language"
        ),
        inline=False
    )

    embed.add_field(
        name="Limits",
        value=f"Free: {FREE_DAILY_LIMIT} uses/day\nPremium: Unlimited",
        inline=False
    )

    await interaction.response.send_message(embed=embed)


# ----- Run the bot -----
if __name__ == "__main__":
    if not DISCORD_TOKEN:
        print("ERROR: DISCORD_TOKEN not found in .env file")
        exit(1)
    if not OPENAI_API_KEY:
        print("ERROR: OPENAI_API_KEY not found in .env file")
        exit(1)

    print("Starting bot...")
    bot.run(DISCORD_TOKEN)
