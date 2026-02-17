 import logging
 from typing import Dict
 
 import discord
 from discord.ext import commands
 
 from utils.database import get_database
 from utils.config import get_config, normalize_role, VALID_ROLES
 from utils.image_generator import create_radar_chart
 
 logger = logging.getLogger("lol-bot.role_manager")
 
 # Emoji to role mapping
 ROLE_EMOJIS = {
     "🔝": "top",
     "🌿": "jungle",
     "⚔️": "mid",
     "🏹": "adc",
     "🛡️": "support",
 }
 
 
 class RoleManager(commands.Cog):
     """Cog for managing member roles."""
 
     def __init__(self, bot: commands.Bot):
         self.bot = bot
         self.db = get_database()
         self.config = get_config()
         # user_id -> {guild_id, stage}
         self.welcome_state: Dict[int, dict] = {}
         # message_id -> user_id
         self.role_selection_messages: Dict[int, int] = {}
 
     @commands.Cog.listener()
     async def on_member_join(self, member: discord.Member):
         """Send welcome DM when member joins."""
         if member.bot:
             return
 
         # Check if DMs are enabled
         try:
             await member.send(
                 "👋 **Bienvenue !**\n\n"
                 "Je suis le bot LoL de ce serveur.\n"
                 "Quel est ton pseudo League of Legends (avec le tag) ?\n"
                 "Exemple: `ZedMain#EUW`"
             )
             self.welcome_state[member.id] = {
                 "guild_id": member.guild.id,
                 "stage": "waiting_for_riot_id",
             }
             logger.info("Sent welcome DM to %s", member.name)
         except discord.Forbidden:
             # DMs disabled, notify admins
             await self._notify_admins_no_dm(member)
 
     async def _notify_admins_no_dm(self, member: discord.Member):
         """Notify admins when a user has DMs disabled."""
         # Find admin channel or use system channel
         channel = member.guild.system_channel
         if not channel:
             return
 
         embed = discord.Embed(
             title="⚠️ New Member - DMs Disabled",
             description=(
                 f"{member.mention} joined but has DMs disabled.\n"
                 "Please ask them to enable DMs or assign role manually."
             ),
             color=discord.Color.orange(),
         )
         await channel.send(embed=embed)
 
     @commands.Cog.listener()
     async def on_message(self, message: discord.Message):
         """Handle welcome flow responses."""
         # Ignore bot messages and guild messages
         if message.author.bot or message.guild:
             return
 
         user_id = message.author.id
         if user_id not in self.welcome_state:
             return
 
         state = self.welcome_state[user_id]
         if state["stage"] != "waiting_for_riot_id":
             return
 
         # Process Riot ID
         await self._handle_welcome_flow(message, state["guild_id"])
 
     async def _handle_welcome_flow(self, message: discord.Message, guild_id: int):
         """Process welcome flow after receiving Riot ID."""
         user = message.author
         riot_id = message.content.strip()
 
         # Validate Riot ID format
         if "#" not in riot_id:
             await user.send("❌ Format invalide. Utilise: `Pseudo#TAG`")
             return
 
         # Get guild
         guild = self.bot.get_guild(guild_id)
         if not guild:
             return
 
         # Get member in guild
         member = guild.get_member(user.id)
         if not member:
             return
 
         # Fetch stats from Riot API if available
         riot_api_cog = self.bot.get_cog("RiotAPICog")
         if riot_api_cog and riot_api_cog.api:
             try:
                 # Get account info (supports "Game#Tag" format)
                 account = await riot_api_cog.api.get_account_by_riot_id(riot_id)
                 if not account:
                     await user.send("❌ Compte LoL non trouvé. Vérifie ton pseudo.")
                     return
 
                 puuid = account["puuid"]
 
                 # Get detailed stats (simple aggregation over last games)
                 stats = await riot_api_cog.get_player_stats_with_rankings(puuid, "top")
 
                 # Generate radar chart
                 chart_path = create_radar_chart(
                     stats["player_stats"],
                     stats.get("role_averages"),
                     user.display_name,
                     "top",
                     guild.name,
                 )
 
                 # Send stats to admin
                 await self._send_enhanced_stats_to_admin(
                     member, guild, stats, chart_path
                 )
 
                 # Save to database
                 self.db.link_lol_account(
                     str(user.id),
                     puuid,
                     account.get("gameName", ""),
                     account.get("tagLine", ""),
                     "euw",
                 )
 
             except Exception as e:  # noqa: BLE001
                 logger.error("Error fetching stats: %s", e)
                 # Continue with role selection even if stats fail
 
         # Send role selection message
         await self._send_role_selection(user)
         self.welcome_state[user.id]["stage"] = "waiting_for_role"
 
     async def _send_enhanced_stats_to_admin(
         self,
         member: discord.Member,
         guild: discord.Guild,
         stats: dict,
         chart_path: str,
     ):
         """Send enhanced stats embed to server admin/owner."""
         # Find admin/owner
         admin = guild.owner
         if not admin:
             return
 
         # Create embed
         embed = discord.Embed(
             title=f"📊 Stats de {member.display_name}",
             description=f"Nouveau membre: {member.mention}",
             color=discord.Color.green(),
         )
 
         # Add stats fields
         player_stats = stats["player_stats"]
         rankings = stats.get("rankings", {})
 
         embed.add_field(
             name="KDA",
             value=f"{player_stats['kda']:.2f} (Top {rankings.get('kda', 'N/A')}%)",
             inline=True,
         )
         embed.add_field(
             name="CS/min",
             value=f"{player_stats['cs_min']:.1f} (Top {rankings.get('cs_min', 'N/A')}%)",
             inline=True,
         )
         embed.add_field(
             name="DMG/min",
             value=f"{player_stats['dmg_min']:.0f} (Top {rankings.get('dmg_min', 'N/A')}%)",
             inline=True,
         )
 
         # Send with chart
         try:
             with open(chart_path, "rb") as f:
                 file = discord.File(f, filename="radar_chart.png")
                 embed.set_image(url="attachment://radar_chart.png")
                 await admin.send(embed=embed, file=file)
         except Exception as e:  # noqa: BLE001
             logger.error("Could not send stats to admin: %s", e)
 
     async def _send_role_selection(self, user: discord.User):
         """Send role selection message with emojis."""
         embed = discord.Embed(
             title="🎮 Sélectionne ton rôle",
             description="Clique sur l'emoji correspondant à ton rôle principal:",
             color=discord.Color.blue(),
         )
 
         role_text = "\n".join(
             [f"{emoji} {role.capitalize()}" for emoji, role in ROLE_EMOJIS.items()]
         )
         embed.add_field(name="Rôles disponibles:", value=role_text, inline=False)
 
         msg = await user.send(embed=embed)
 
         # Add reactions
         for emoji in ROLE_EMOJIS.keys():
             await msg.add_reaction(emoji)
 
         # Store message for tracking
         self.role_selection_messages[msg.id] = user.id
 
     @commands.Cog.listener()
     async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
         """Handle role selection reactions."""
         if payload.message_id not in self.role_selection_messages:
             return
 
         if payload.user_id == self.bot.user.id:
             return
 
         emoji = str(payload.emoji)
         if emoji not in ROLE_EMOJIS:
             return
 
         # Get user and guild
         user_id = self.role_selection_messages[payload.message_id]
         guild_id = self.welcome_state.get(user_id, {}).get("guild_id")
 
         if not guild_id:
             return
 
         guild = self.bot.get_guild(guild_id)
         if not guild:
             return
 
         member = guild.get_member(user_id)
         if not member:
             return
 
         # Get role
         role_name = ROLE_EMOJIS[emoji]
         role = discord.utils.get(guild.roles, name=role_name)
 
         if not role:
             return
 
         # Assign role
         try:
             await member.add_roles(role)
 
             # Persist in DB for later queries
             self.db.set_member_role(str(guild.id), str(member.id), role_name)
 
             # Get user
             user = self.bot.get_user(user_id)
             if user:
                 await user.send(f"✅ Rôle assigné: **{role_name.capitalize()}**!")
 
             # Clean up
             del self.role_selection_messages[payload.message_id]
             if user_id in self.welcome_state:
                 del self.welcome_state[user_id]
 
         except discord.Forbidden:
             logger.error("Could not assign role to %s", member.name)
 
     # Admin commands
     @commands.command(name="setrole")
     @commands.has_permissions(manage_roles=True)
     async def set_role(
         self, ctx: commands.Context, member: discord.Member, *, role_name: str
     ):
         """Assign a role to a member."""
         role = normalize_role(role_name)
         if not role:
             await ctx.send(f"❌ Rôle invalide. Utilise: {', '.join(VALID_ROLES)}")
             return
 
         discord_role = discord.utils.get(ctx.guild.roles, name=role)
         if not discord_role:
             await ctx.send(f"❌ Rôle Discord `{role}` non trouvé.")
             return
 
         await member.add_roles(discord_role)
 
         # Persist in DB
         self.db.set_member_role(str(ctx.guild.id), str(member.id), role)
 
         await ctx.send(f"✅ {member.mention} est maintenant **{role}**.")
 
 
 async def setup(bot: commands.Bot):
     await bot.add_cog(RoleManager(bot))
 
