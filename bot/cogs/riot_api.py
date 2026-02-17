 import os
 import asyncio
 import logging
 from typing import Optional, Dict, List, Any
 
 from datetime import datetime
 
 import discord
 from discord.ext import commands, tasks
 import requests
 
 from utils.database import get_database
 from utils.config import get_config
 from utils.image_generator import create_game_summary
 
 logger = logging.getLogger("lol-bot.riot_api")
 
 # Riot API URLs
 ACCOUNT_API_URL = "https://europe.api.riotgames.com/riot/account/v1"
 MATCH_API_URL = "https://europe.api.riotgames.com/lol/match/v5"
 SUMMONER_API_URL = "https://euw1.api.riotgames.com/lol/summoner/v4"
 LEAGUE_API_URL = "https://euw1.api.riotgames.com/lol/league/v4"
 MASTERY_API_URL = "https://euw1.api.riotgames.com/lol/champion-mastery/v4"
 
 
 class RiotAPI:
     """Riot API client."""
 
     def __init__(self, api_key: str):
         self.api_key = api_key
         self.headers = {"X-Riot-Token": api_key}
         self.last_request_time = 0.0
         self.min_request_interval = 1.2  # seconds
 
     async def _rate_limited_request(self, url: str) -> Optional[dict]:
         """Make a rate-limited request to Riot API."""
         loop = asyncio.get_event_loop()
         elapsed = loop.time() - self.last_request_time
         if elapsed < self.min_request_interval:
             await asyncio.sleep(self.min_request_interval - elapsed)
 
         try:
             response = requests.get(url, headers=self.headers, timeout=10)
             self.last_request_time = loop.time()
 
             if response.status_code == 200:
                 return response.json()
             if response.status_code == 429:
                 logger.warning("Rate limited by Riot API")
                 await asyncio.sleep(10)
                 return await self._rate_limited_request(url)
 
             logger.error("Riot API error: %s - %s", response.status_code, response.text)
             return None
 
         except Exception as e:  # noqa: BLE001
             logger.error("Request error: %s", e)
             return None
 
     async def get_account_by_riot_id(
         self, game_name: str, tag_line: Optional[str] = None
     ) -> Optional[dict]:
         """Get account by Riot ID.
 
         Supports both:
         - get_account_by_riot_id('GameName', 'TAG')
         - get_account_by_riot_id('GameName#TAG')
         """
         if tag_line is None and "#" in game_name:
             game_name, tag_line = game_name.rsplit("#", 1)
 
         if not tag_line:
             return None
 
         url = f"{ACCOUNT_API_URL}/accounts/by-riot-id/{game_name}/{tag_line}"
         return await self._rate_limited_request(url)
 
     async def get_matches_by_puuid(
         self, puuid: str, queue: int = 440, count: int = 20
     ) -> List[str]:
         """Get match IDs for a player."""
         url = (
             f"{MATCH_API_URL}/matches/by-puuid/{puuid}/ids"
             f"?queue={queue}&start=0&count={count}"
         )
         result = await self._rate_limited_request(url)
         return result if isinstance(result, list) else []
 
     async def get_match_details(self, match_id: str) -> Optional[dict]:
         """Get match details."""
         url = f"{MATCH_API_URL}/matches/{match_id}"
         return await self._rate_limited_request(url)
 
     async def get_summoner_by_puuid(self, puuid: str) -> Optional[dict]:
         """Get summoner info by PUUID."""
         url = f"{SUMMONER_API_URL}/summoners/by-puuid/{puuid}"
         return await self._rate_limited_request(url)
 
     async def get_league_entries(
         self, encrypted_summoner_id: str
     ) -> List[dict]:
         """Get ranked entries for a summoner."""
         url = f"{LEAGUE_API_URL}/entries/by-summoner/{encrypted_summoner_id}"
         result = await self._rate_limited_request(url)
         return result if isinstance(result, list) else []
 
     async def get_champion_mastery(
         self, puuid: str, count: int = 5
     ) -> List[dict]:
         """Get top champion masteries."""
         url = (
             f"{MASTERY_API_URL}/champion-masteries/by-puuid/{puuid}/top"
             f"?count={count}"
         )
         result = await self._rate_limited_request(url)
         return result if isinstance(result, list) else []
 
 
 class RiotAPICog(commands.Cog):
     """Cog for Riot API integration."""
 
     def __init__(self, bot: commands.Bot):
         self.bot = bot
         api_key = os.getenv("RIOT_API_KEY")
         self.api = RiotAPI(api_key) if api_key else None
         self.db = get_database()
         self.config = get_config()
 
         if self.api:
             self.tracking_task.start()
         else:
             logger.warning("RIOT_API_KEY not set, Riot features disabled.")
 
     def cog_unload(self):
         if self.tracking_task.is_running():
             self.tracking_task.cancel()
 
     @tasks.loop(minutes=10)
     async def tracking_task(self):
         """Background task to track new games."""
         await self.bot.wait_until_ready()
 
         # Get all linked accounts
         accounts = self.db.get_all_linked_accounts()
 
         for account in accounts:
             try:
                 await self._check_new_games(account)
             except Exception as e:  # noqa: BLE001
                 logger.error(
                     "Error checking games for %s: %s", account.get("discord_id"), e
                 )
 
     async def _check_new_games(self, account: dict):
         """Check for new ranked flex games."""
         if not self.api:
             return
 
         puuid = account["riot_puuid"]
         discord_id = account["discord_id"]
 
         # Get recent matches
         matches = await self.api.get_matches_by_puuid(puuid, queue=440, count=10)
 
         for match_id in matches:
             # Skip if already tracked
             if self.db.is_game_tracked(match_id):
                 continue
 
             # Get match details
             match = await self.api.get_match_details(match_id)
             if not match:
                 continue
 
             # Check if game is ranked flex
             if match["info"].get("queueId") != 440:
                 continue
 
             # Find participant
             participant: Optional[dict] = None
             for p in match["info"].get("participants", []):
                 if p.get("puuid") == puuid:
                     participant = p
                     break
 
             if not participant:
                 continue
 
             # Check if other Discord members are in this game
             guild_members_in_game = await self._find_guild_members_in_game(
                 match, discord_id
             )
 
             # Only post if at least 2 Discord members (including self)
             if len(guild_members_in_game) >= 2:
                 await self._post_game_result(match, participant, guild_members_in_game)
 
             # Track the game
             self.db.track_game(
                 match_id,
                 discord_id,
                 participant.get("championName", ""),
                 participant.get("kills", 0),
                 participant.get("deaths", 0),
                 participant.get("assists", 0),
                 bool(participant.get("win")),
             )
 
     async def _find_guild_members_in_game(
         self, match: dict, exclude_discord_id: str
     ) -> List[dict]:
         """Find Discord server members who were in this game."""
         members_in_game: List[dict] = []
 
         for participant in match["info"].get("participants", []):
             # Check if this player is linked in our database
             linked = self.db.get_lol_account_by_puuid(participant.get("puuid"))
             if linked and linked["discord_id"] != exclude_discord_id:
                 members_in_game.append(
                     {
                         "discord_id": linked["discord_id"],
                         "champion": participant.get("championName", ""),
                         "win": bool(participant.get("win")),
                     }
                 )
 
         return members_in_game
 
     async def _post_game_result(
         self, match: dict, participant: dict, guild_members: List[dict]
     ):
         """Post game result to tracking channel."""
         # Find a guild where at least one of the members is present
         target_guild: Optional[discord.Guild] = None
         for guild in self.bot.guilds:
             for m in guild_members:
                 if guild.get_member(int(m["discord_id"])):
                     target_guild = guild
                     break
             if target_guild:
                 break
 
         if not target_guild:
             return
 
         channel: Optional[discord.TextChannel] = None
 
         # Prefer configured tracking channel
         if self.config.tracking_channel_id:
             channel = target_guild.get_channel(int(self.config.tracking_channel_id))
 
         # Fallback to system channel
         if channel is None:
             channel = target_guild.system_channel
 
         if channel is None:
             return
 
         # Build summary
         main_win = bool(participant.get("win"))
         summary_data = {
             "champion": participant.get("championName", ""),
             "kills": participant.get("kills", 0),
             "deaths": participant.get("deaths", 0),
             "assists": participant.get("assists", 0),
             "win": main_win,
         }
 
         image_path = create_game_summary(summary_data, "data/game_summary.png")
 
         # Discord mentions
         mentions = [
             f"<@{m['discord_id']}> ({m['champion']})" for m in guild_members
         ]
 
         embed = discord.Embed(
             title="🎮 New Flex Game Finished",
             description="\n".join(mentions),
             color=discord.Color.green() if main_win else discord.Color.red(),
             timestamp=datetime.fromtimestamp(match["info"].get("gameEndTimestamp", 0) / 1000)
             if match["info"].get("gameEndTimestamp")
             else discord.utils.utcnow(),
         )
 
         k = summary_data
         embed.add_field(
             name="KDA",
             value=f"{k['kills']}/{k['deaths']}/{k['assists']}",
             inline=True,
         )
 
         try:
             with open(image_path, "rb") as f:
                 file = discord.File(f, filename="game_summary.png")
                 embed.set_image(url="attachment://game_summary.png")
                 await channel.send(embed=embed, file=file)
         except Exception as e:  # noqa: BLE001
             logger.error("Could not send game summary: %s", e)
 
     async def get_player_stats_with_rankings(
         self, puuid: str, role: str
     ) -> Dict[str, Any]:
         """Compute basic player stats over recent Flex games.
 
         Returns:
             {
               "player_stats": {...},
               "role_averages": None,
               "rankings": {}
             }
         """
         if not self.api:
             # Fallback empty stats
             return {
                 "player_stats": {
                     "kda": 0.0,
                     "cs_min": 0.0,
                     "dmg_min": 0.0,
                     "vision": 0.0,
                     "kp": 0.0,
                     "gpm": 0.0,
                 },
                 "role_averages": None,
                 "rankings": {},
             }
 
         match_ids = await self.api.get_matches_by_puuid(puuid, queue=440, count=10)
         if not match_ids:
             return {
                 "player_stats": {
                     "kda": 0.0,
                     "cs_min": 0.0,
                     "dmg_min": 0.0,
                     "vision": 0.0,
                     "kp": 0.0,
                     "gpm": 0.0,
                 },
                 "role_averages": None,
                 "rankings": {},
             }
 
         total_kills = total_deaths = total_assists = 0
         total_cs = total_dmg = total_vision = total_gold = 0
         total_time_minutes = 0.0
         games = 0
 
         for match_id in match_ids:
             match = await self.api.get_match_details(match_id)
             if not match or match["info"].get("queueId") != 440:
                 continue
 
             info = match["info"]
             part = None
             for p in info.get("participants", []):
                 if p.get("puuid") == puuid:
                     part = p
                     break
 
             if not part:
                 continue
 
             # Aggregate stats
             duration_min = max(info.get("gameDuration", 1) / 60.0, 1)
             total_time_minutes += duration_min
             total_kills += part.get("kills", 0)
             total_deaths += part.get("deaths", 0)
             total_assists += part.get("assists", 0)
             total_cs += part.get("totalMinionsKilled", 0) + part.get(
                 "neutralMinionsKilled", 0
             )
             total_dmg += part.get("totalDamageDealtToChampions", 0)
             total_vision += part.get("visionScore", 0)
             total_gold += part.get("goldEarned", 0)
             games += 1
 
         if games == 0 or total_time_minutes == 0:
             kda = 0.0
             cs_min = dmg_min = vision = gpm = 0.0
         else:
             kda = (total_kills + total_assists) / max(total_deaths, 1)
             cs_min = total_cs / total_time_minutes
             dmg_min = total_dmg / total_time_minutes
             vision = total_vision / games
             gpm = total_gold / total_time_minutes
 
         player_stats = {
             "kda": float(kda),
             "cs_min": float(cs_min),
             "dmg_min": float(dmg_min),
             "vision": float(vision),
             "kp": 50.0,  # Placeholder, needs team data to compute properly
             "gpm": float(gpm),
         }
 
         # For now we don't compute real server-wide averages / rankings
         return {
             "player_stats": player_stats,
             "role_averages": None,
             "rankings": {},
         }
 
     # --- Commands ---
 
     @commands.command(name="linklol")
     async def link_lol(self, ctx: commands.Context, *, riot_id: str):
         """Link your LoL account. Usage: !linklol Pseudo#TAG"""
         if not self.api:
             await ctx.send("❌ Riot API non configurée (clé manquante).")
             return
 
         if "#" not in riot_id:
             await ctx.send("❌ Format invalide. Utilise: `Pseudo#TAG`")
             return
 
         game_name, tag_line = riot_id.rsplit("#", 1)
 
         account = await self.api.get_account_by_riot_id(game_name, tag_line)
         if not account:
             await ctx.send("❌ Compte non trouvé.")
             return
 
         self.db.link_lol_account(
             str(ctx.author.id),
             account["puuid"],
             account.get("gameName", game_name),
             account.get("tagLine", tag_line),
             "euw",
         )
 
         await ctx.send(
             f"✅ Compte lié: **{account.get('gameName', game_name)}"
             f"#{account.get('tagLine', tag_line)}**"
         )
 
     @commands.command(name="mylol")
     async def my_lol(self, ctx: commands.Context):
         """Show your linked LoL account."""
         account = self.db.get_lol_account(str(ctx.author.id))
         if not account:
             await ctx.send("❌ Tu n'as pas encore lié de compte LoL.")
             return
 
         await ctx.send(
             f"🎮 Compte lié: **{account['game_name']}#{account['tag_line']}**"
         )
 
 
 async def setup(bot: commands.Bot):
     await bot.add_cog(RiotAPICog(bot))
 
