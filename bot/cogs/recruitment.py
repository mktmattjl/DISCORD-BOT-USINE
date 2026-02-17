 import asyncio
 import logging
 from typing import List
 
 import discord
 from discord.ext import commands
 
 from utils.config import get_config, extract_roles_from_text
 
 logger = logging.getLogger("lol-bot.recruitment")
 
 
 class Recruitment(commands.Cog):
     """Cog for handling role-based recruitment."""
 
     def __init__(self, bot: commands.Bot):
         self.bot = bot
         self.config = get_config()
         # message_id -> {roles, requester, responders}
         self.active_recruitments: dict[int, dict] = {}
 
     @commands.Cog.listener()
     async def on_message(self, message: discord.Message):
         """Listen for recruitment requests when bot is mentioned."""
         # Ignore bot messages and DMs
         if message.author.bot or not message.guild:
             return
 
         # Check if bot is mentioned
         if self.bot.user not in message.mentions:
             return
 
         # Extract roles from message
         content_lower = message.content.lower()
         roles = extract_roles_from_text(content_lower)
 
         if roles:
             await self._start_recruitment(message, roles)
 
     async def _start_recruitment(self, message: discord.Message, roles: List[str]):
         """Start a recruitment for the specified roles."""
         guild = message.guild
         requester = message.author
 
         # Get role objects
         role_mentions: list[str] = []
         for role_name in roles:
             discord_role = discord.utils.get(guild.roles, name=role_name)
             if discord_role:
                 role_mentions.append(discord_role.mention)
 
         if not role_mentions:
             await message.reply("❌ Could not find any of the requested roles.")
             return
 
         # Create recruitment message
         embed = discord.Embed(
             title="🎮 Looking for Players",
             description=f"{requester.mention} is looking for: {', '.join(roles)}",
             color=discord.Color.blue(),
         )
         embed.add_field(
             name="React with ✅ to join!",
             value=f"Timeout: {self.config.recruitment_timeout} seconds",
             inline=False,
         )
 
         recruitment_msg = await message.reply(embed=embed, content=" ".join(role_mentions))
 
         # Add reaction
         await recruitment_msg.add_reaction("✅")
 
         # Store recruitment data
         self.active_recruitments[recruitment_msg.id] = {
             "roles": roles,
             "requester": requester.id,
             "responders": [],
             "message": recruitment_msg,
         }
 
         # Wait for responses
         await asyncio.sleep(self.config.recruitment_timeout)
 
         # Process results
         await self._process_recruitment(recruitment_msg.id)
 
     async def _process_recruitment(self, message_id: int):
         """Process recruitment results and DM requester."""
         if message_id not in self.active_recruitments:
             return
 
         recruitment = self.active_recruitments[message_id]
         requester_id = recruitment["requester"]
         responders = recruitment["responders"]
 
         # Get requester user
         requester = self.bot.get_user(requester_id)
         if not requester:
             return
 
         # Send DM with results
         if responders:
             mentions = [f"<@{r}>" for r in responders]
             content = (
                 "✅ **Recruitment Results**\n\nPlayers who responded:\n"
                 + "\n".join(mentions)
             )
         else:
             content = "❌ No one responded to your recruitment request."
 
         try:
             await requester.send(content)
         except discord.Forbidden:
             logger.warning("Could not DM user %s", requester_id)
 
         # Clean up
         del self.active_recruitments[message_id]
 
     @commands.Cog.listener()
     async def on_reaction_add(self, reaction: discord.Reaction, user: discord.User):
         """Track reactions to recruitment messages."""
         if user.bot:
             return
 
         message_id = reaction.message.id
         if message_id in self.active_recruitments:
             if str(reaction.emoji) == "✅":
                 if user.id not in self.active_recruitments[message_id]["responders"]:
                     self.active_recruitments[message_id]["responders"].append(user.id)
 
 
 async def setup(bot: commands.Bot):
     await bot.add_cog(Recruitment(bot))
 
