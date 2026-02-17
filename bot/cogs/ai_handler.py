 import logging
 
 import discord
 from discord.ext import commands
 
 from utils.config import extract_roles_from_text
 from utils.database import get_database
 
 logger = logging.getLogger("lol-bot.ai_handler")
 

 class AIHandler(commands.Cog):
     """Cog for handling natural language commands using keyword matching."""

     def __init__(self, bot: commands.Bot):
         self.bot = bot
         self.db = get_database()

     @commands.Cog.listener()
     async def on_message(self, message: discord.Message):
         """Process natural language commands."""
         # Ignore bot messages and DMs
         if message.author.bot or not message.guild:
             return

         # Skip if bot is mentioned (handled by recruitment cog)
         if self.bot.user in message.mentions:
             return

         # Skip command messages
         if message.content.startswith(self.bot.command_prefix):
             return

         # Process with keywords
         await self._process_with_keywords(message)

     async def _process_with_keywords(self, message: discord.Message):
         """Process message using simple keyword matching."""
         content_lower = message.content.lower()

         # Check for recruitment keywords
         recruit_keywords = [
             "need",
             "looking for",
             "lf",
             "recruit",
             "want",
             "searching for",
             "cherche",
             "besoin",
         ]
         if any(kw in content_lower for kw in recruit_keywords):
             roles = extract_roles_from_text(content_lower)
             if roles:
                 await self._trigger_recruitment(message, roles)
                 return

         # Check for role query
         if (
             "what role" in content_lower
             or "what does" in content_lower
             or "quel rôle" in content_lower
         ):
             if message.mentions:
                 target = message.mentions[0]
                 await self._handle_get_role(message, target)
             return

         # Check for help
         if any(
             kw in content_lower
             for kw in ["help", "how do i", "how to", "commands", "aide"]
         ):
             await self._send_help(message)
             return

     async def _trigger_recruitment(self, message: discord.Message, roles: list[str]):
         """Trigger a recruitment via the recruitment cog."""
         recruitment_cog = self.bot.get_cog("Recruitment")
         if recruitment_cog:
             await recruitment_cog._start_recruitment(message, roles)  # noqa: SLF001

     async def _handle_get_role(self, message: discord.Message, target: discord.Member):
         """Handle role query."""
         role = self.db.get_member_role(str(message.guild.id), str(target.id))

         if role:
             await message.reply(f"🎮 **{target.display_name}** joue **{role}**.")
         else:
             await message.reply(
                 f"❓ **{target.display_name}** n'a pas encore de rôle assigné."
             )

     async def _send_help(self, message: discord.Message):
         """Send help information."""
         embed = discord.Embed(
             title="🎮 LoL Team Bot - Aide",
             description="Je gère votre équipe League of Legends!",
             color=discord.Color.blue(),
         )

         embed.add_field(
             name="Recrutement",
             value=(
                 "Mentionne-moi avec ce dont tu as besoin:\n"
                 "`@Bot on cherche un top et jungle`"
             ),
             inline=False,
         )

         embed.add_field(
             name="Commandes Admin",
             value=(
                 "`!setrole @user role` - Assigne un rôle\n"
                 "`!getrole @user` - Voir le rôle de quelqu'un"
             ),
             inline=False,
         )

         await message.reply(embed=embed)

     @commands.command(name="ask")
     async def ask_command(self, ctx: commands.Context, *, question: str):
         """Ask a question about the bot."""
         _ = question  # not used, but kept for signature clarity
         embed = discord.Embed(
             title="🎮 LoL Team Bot",
             description=(
                 "Je fonctionne avec des mots-clés! Essaye:\n"
                 "• `@Bot on cherche un top`\n"
                 "• `Quel rôle joue John?`\n"
                 "• `Help`"
             ),
             color=discord.Color.blue(),
         )
         await ctx.send(embed=embed)

     @commands.command(name="ai")
     @commands.has_permissions(administrator=True)
     async def toggle_ai(self, ctx: commands.Context):
         """Check AI status."""
         await ctx.send(
             "✅ Le bot utilise la détection par mots-clés (pas d'IA externe)."
         )


 async def setup(bot: commands.Bot):
     await bot.add_cog(AIHandler(bot))
 
