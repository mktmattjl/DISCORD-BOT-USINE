 import os
 import asyncio
 import logging
 
 from pathlib import Path
 
 import discord
 from discord.ext import commands
 from dotenv import load_dotenv
 
 # Load environment variables
 load_dotenv()
 
 # Setup logging
 logging.basicConfig(
     level=logging.INFO,
     format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
 )
 logger = logging.getLogger("lol-bot")
 
 # Bot configuration
 COMMAND_PREFIX = os.getenv("COMMAND_PREFIX", "!")
 DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
 
 if not DISCORD_TOKEN:
     raise RuntimeError("DISCORD_TOKEN is not set in environment (.env)")
 
 # Intents
 intents = discord.Intents.default()
 intents.message_content = True
 intents.members = True
 intents.reactions = True
 
 # Create bot
 bot = commands.Bot(
     command_prefix=COMMAND_PREFIX,
     intents=intents,
     help_command=None,
 )
 
 # Cogs to load
 COGS = [
     "cogs.recruitment",
     "cogs.role_manager",
     "cogs.ai_handler",
     "cogs.riot_api",
 ]
 
 
 @bot.event
 async def on_ready() -> None:
     """Called when bot is ready."""
     logger.info("%s has connected to Discord!", bot.user)
     logger.info("Bot is in %s guilds", len(bot.guilds))
 
     # Set bot status
     await bot.change_presence(
         activity=discord.Activity(
             type=discord.ActivityType.watching,
             name="for @ mentions",
         )
     )
 
 
 async def load_cogs() -> None:
     """Load all cogs."""
     for cog in COGS:
         try:
             await bot.load_extension(cog)
             logger.info("Loaded cog: %s", cog)
         except Exception as e:  # noqa: BLE001
             logger.error("Failed to load cog %s: %s", cog, e)
 
 
 async def main() -> None:
     """Main entry point."""
     async with bot:
         await load_cogs()
         await bot.start(DISCORD_TOKEN)
 
 
 if __name__ == "__main__":
     asyncio.run(main())
 
