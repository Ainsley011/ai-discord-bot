# AI Discord Bot

A monetizable AI-powered Discord bot with usage limits and premium features.

## Features

### Free Commands
- `/ask` - Ask the AI any question
- `/explain` - Get simple explanations of topics
- `/summarize` - Summarize last 50 messages in channel
- `/usage` - Check daily usage remaining
- `/premium` - Check or activate premium
- `/ping` - Test bot latency
- `/help` - Show all commands

### Premium Commands
- `/translate` - Translate text to any language

### Limits
- Free: 20 AI uses per day per server
- Premium: Unlimited

## Setup

### 1. Create a Discord Bot

1. Go to https://discord.com/developers/applications
2. Click **"New Application"** and name it
3. Go to **"Bot"** tab on the left
4. Click **"Reset Token"** and copy it (save this!)
5. Scroll down and enable **"Message Content Intent"**
6. Go to **"OAuth2" > "URL Generator"**
7. Check **"bot"** and **"applications.commands"**
8. Under Bot Permissions, check:
   - Send Messages
   - Embed Links
   - Read Message History
9. Copy the generated URL and open it to add the bot to your server

### 2. Get an OpenAI API Key

1. Go to https://platform.openai.com
2. Sign up / Log in
3. Go to **"API Keys"** in settings
4. Click **"Create new secret key"** and copy it
5. Add billing (minimum $5)

### 3. Configure the Bot

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` and add your tokens:
   ```
   DISCORD_TOKEN=your_actual_token
   OPENAI_API_KEY=your_actual_key
   ```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Run the Bot

```bash
python bot.py
```

You should see:
```
Starting bot...
Bot is online as YourBotName#1234
Connected to 1 servers
Synced 7 slash commands
```

## Managing Premium

### Add a premium key manually:
```bash
python database.py add-key SUPER-SECRET-KEY-123
```

### Add premium directly to a server:
```bash
python database.py add-premium 123456789012345678
```
(Get server ID by right-clicking server with Developer Mode on)

### Check stats:
```bash
python database.py stats
```

## Deploying to Railway

1. Push code to GitHub
2. Go to https://railway.app
3. Click **"New Project" > "Deploy from GitHub repo"**
4. Select your repository
5. Go to **"Variables"** tab
6. Add `DISCORD_TOKEN` and `OPENAI_API_KEY`
7. Deploy!

## Monetization

1. Create a Patreon or Ko-fi page
2. Set up tiers ($5/mo, $10/mo)
3. When someone subscribes:
   - Ask for their server ID
   - Run: `python database.py add-premium SERVER_ID`
   - Or generate a key: `python database.py add-key UNIQUE-KEY`
   - Give them the key to use with `/premium key:UNIQUE-KEY`

## Customization

Edit `bot.py` to change:
- `FREE_DAILY_LIMIT` - Number of free uses per day (default: 20)
- `PREMIUM_LINK` - Your payment page URL
- AI model - Change `gpt-3.5-turbo` to `gpt-4` for better responses (more expensive)

## Costs

- **OpenAI API**: ~$0.002 per request with gpt-3.5-turbo
- **Railway hosting**: $5/month
- **Break even**: 2-3 premium servers at $5/month

## Support

Having issues? Common fixes:
- Make sure Message Content Intent is enabled in Discord Developer Portal
- Wait a few minutes for slash commands to sync
- Check that your tokens are correct in `.env`
