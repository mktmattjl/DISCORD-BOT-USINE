 import os
 import sqlite3
 import logging
 from datetime import datetime
 from typing import Optional, List, Dict, Any
 from contextlib import contextmanager
 
 logger = logging.getLogger("lol-bot.database")
 
 DB_PATH = os.getenv("DB_PATH", "data/bot.db")
 
 
 class Database:
     """SQLite database manager."""
 
     def __init__(self, db_path: str = DB_PATH):
         self.db_path = db_path
         self._ensure_data_dir()
         self._init_tables()
 
     def _ensure_data_dir(self):
         """Ensure data directory exists."""
         directory = os.path.dirname(self.db_path) or "."
         os.makedirs(directory, exist_ok=True)
 
     @contextmanager
     def _get_connection(self):
         """Get database connection."""
         conn = sqlite3.connect(self.db_path)
         conn.row_factory = sqlite3.Row
         try:
             yield conn
             conn.commit()
         except Exception as e:  # noqa: BLE001
             conn.rollback()
             raise e
         finally:
             conn.close()
 
     def _init_tables(self):
         """Initialize database tables."""
         with self._get_connection() as conn:
             # LoL accounts
             conn.execute(
                 """
                 CREATE TABLE IF NOT EXISTS lol_accounts (
                     discord_id TEXT PRIMARY KEY,
                     riot_puuid TEXT UNIQUE,
                     game_name TEXT,
                     tag_line TEXT,
                     region TEXT DEFAULT 'euw',
                     solo_tier TEXT,
                     solo_rank TEXT,
                     solo_lp INTEGER DEFAULT 0,
                     flex_tier TEXT,
                     flex_rank TEXT,
                     flex_lp INTEGER DEFAULT 0,
                     created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                     updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                 )
             """
             )
 
             # Tracked games
             conn.execute(
                 """
                 CREATE TABLE IF NOT EXISTS tracked_games (
                     id INTEGER PRIMARY KEY AUTOINCREMENT,
                     match_id TEXT UNIQUE,
                     discord_id TEXT,
                     champion TEXT,
                     kills INTEGER,
                     deaths INTEGER,
                     assists INTEGER,
                     win BOOLEAN,
                     timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                     posted BOOLEAN DEFAULT 0
                 )
             """
             )
 
             # Player stats
             conn.execute(
                 """
                 CREATE TABLE IF NOT EXISTS player_stats (
                     id INTEGER PRIMARY KEY AUTOINCREMENT,
                     discord_id TEXT,
                     match_id TEXT,
                     champion TEXT,
                     role TEXT,
                     kda REAL,
                     cs_per_min REAL,
                     dmg_per_min REAL,
                     vision_score REAL,
                     kp REAL,
                     gpm REAL,
                     win BOOLEAN,
                     timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                 )
             """
             )
 
             # Role averages
             conn.execute(
                 """
                 CREATE TABLE IF NOT EXISTS role_averages (
                     guild_id TEXT,
                     role TEXT,
                     avg_kda REAL,
                     avg_cs_min REAL,
                     avg_dmg_min REAL,
                     avg_vision REAL,
                     avg_kp REAL,
                     avg_gpm REAL,
                     total_players INTEGER DEFAULT 0,
                     total_games INTEGER DEFAULT 0,
                     updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                     PRIMARY KEY (guild_id, role)
                 )
             """
             )
 
             # Guild settings
             conn.execute(
                 """
                 CREATE TABLE IF NOT EXISTS guild_settings (
                     guild_id TEXT PRIMARY KEY,
                     tracking_channel_id TEXT,
                     updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                 )
             """
             )
 
             # Member roles (for "Quel rôle joue X ?")
             conn.execute(
                 """
                 CREATE TABLE IF NOT EXISTS member_roles (
                     guild_id TEXT,
                     discord_id TEXT,
                     role TEXT,
                     updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                     PRIMARY KEY (guild_id, discord_id)
                 )
             """
             )
 
     # --- LoL account linking ---
 
     def link_lol_account(
         self,
         discord_id: str,
         riot_puuid: str,
         game_name: str,
         tag_line: str,
         region: str = "euw",
     ):
         """Link a LoL account to a Discord user."""
         with self._get_connection() as conn:
             conn.execute(
                 """
                 INSERT OR REPLACE INTO lol_accounts
                 (discord_id, riot_puuid, game_name, tag_line, region, updated_at)
                 VALUES (?, ?, ?, ?, ?, ?)
             """,
                 (discord_id, riot_puuid, game_name, tag_line, region, datetime.now()),
             )
 
     def get_lol_account(self, discord_id: str) -> Optional[dict]:
         """Get linked LoL account for a Discord user."""
         with self._get_connection() as conn:
             row = conn.execute(
                 "SELECT * FROM lol_accounts WHERE discord_id = ?",
                 (discord_id,),
             ).fetchone()
             return dict(row) if row else None
 
     def get_lol_account_by_puuid(self, puuid: str) -> Optional[dict]:
         """Get linked account by Riot PUUID."""
         with self._get_connection() as conn:
             row = conn.execute(
                 "SELECT * FROM lol_accounts WHERE riot_puuid = ?",
                 (puuid,),
             ).fetchone()
             return dict(row) if row else None
 
     def get_all_linked_accounts(self) -> List[dict]:
         """Get all linked accounts."""
         with self._get_connection() as conn:
             rows = conn.execute("SELECT * FROM lol_accounts").fetchall()
             return [dict(row) for row in rows]
 
     # --- Tracked games ---
 
     def track_game(
         self,
         match_id: str,
         discord_id: str,
         champion: str,
         kills: int,
         deaths: int,
         assists: int,
         win: bool,
     ):
         """Track a game."""
         with self._get_connection() as conn:
             conn.execute(
                 """
                 INSERT OR IGNORE INTO tracked_games
                 (match_id, discord_id, champion, kills, deaths, assists, win)
                 VALUES (?, ?, ?, ?, ?, ?, ?)
             """,
                 (match_id, discord_id, champion, kills, deaths, assists, win),
             )
 
     def is_game_tracked(self, match_id: str) -> bool:
         """Check if a game is already tracked."""
         with self._get_connection() as conn:
             row = conn.execute(
                 "SELECT 1 FROM tracked_games WHERE match_id = ?",
                 (match_id,),
             ).fetchone()
             return row is not None
 
     # --- Player stats aggregation ---
 
     def save_player_match_stats(
         self,
         discord_id: str,
         match_id: str,
         champion: str,
         role: str,
         kda: float,
         cs_per_min: float,
         dmg_per_min: float,
         vision_score: float,
         kp: float,
         gpm: float,
         win: bool,
     ):
         """Save detailed player stats for a match."""
         with self._get_connection() as conn:
             conn.execute(
                 """
                 INSERT INTO player_stats
                 (discord_id, match_id, champion, role, kda, cs_per_min,
                  dmg_per_min, vision_score, kp, gpm, win)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
             """,
                 (
                     discord_id,
                     match_id,
                     champion,
                     role,
                     kda,
                     cs_per_min,
                     dmg_per_min,
                     vision_score,
                     kp,
                     gpm,
                     win,
                 ),
             )
 
     def get_player_averages(
         self, discord_id: str, role: str, min_games: int = 5
     ) -> Optional[dict]:
         """Get player averages for a specific role."""
         with self._get_connection() as conn:
             row = conn.execute(
                 """
                 SELECT
                     AVG(kda) as avg_kda,
                     AVG(cs_per_min) as avg_cs_min,
                     AVG(dmg_per_min) as avg_dmg_min,
                     AVG(vision_score) as avg_vision,
                     AVG(kp) as avg_kp,
                     AVG(gpm) as avg_gpm,
                     COUNT(*) as total_games
                 FROM player_stats
                 WHERE discord_id = ? AND role = ?
             """,
                 (discord_id, role),
             ).fetchone()
 
             if row and row["total_games"] >= min_games:
                 return dict(row)
             return None
 
     def get_role_averages(self, guild_id: str, role: str) -> Optional[dict]:
         """Get server-wide averages for a role."""
         with self._get_connection() as conn:
             row = conn.execute(
                 """
                 SELECT * FROM role_averages
                 WHERE guild_id = ? AND role = ?
             """,
                 (guild_id, role),
             ).fetchone()
             return dict(row) if row else None
 
     def update_role_averages(self, guild_id: str, role: str, new_stats: dict):
         """Update role averages incrementally."""
         with self._get_connection() as conn:
             existing = self.get_role_averages(guild_id, role)
 
             if existing:
                 # Calculate new averages
                 total_games = existing["total_games"] + 1
                 new_avg = {
                     "kda": (
                         existing["avg_kda"] * existing["total_games"]
                         + new_stats["kda"]
                     )
                     / total_games,
                     "cs_min": (
                         existing["avg_cs_min"] * existing["total_games"]
                         + new_stats["cs_min"]
                     )
                     / total_games,
                     "dmg_min": (
                         existing["avg_dmg_min"] * existing["total_games"]
                         + new_stats["dmg_min"]
                     )
                     / total_games,
                     "vision": (
                         existing["avg_vision"] * existing["total_games"]
                         + new_stats["vision"]
                     )
                     / total_games,
                     "kp": (
                         existing["avg_kp"] * existing["total_games"]
                         + new_stats["kp"]
                     )
                     / total_games,
                     "gpm": (
                         existing["avg_gpm"] * existing["total_games"]
                         + new_stats["gpm"]
                     )
                     / total_games,
                 }
 
                 conn.execute(
                     """
                     UPDATE role_averages SET
                         avg_kda = ?, avg_cs_min = ?, avg_dmg_min = ?,
                         avg_vision = ?, avg_kp = ?, avg_gpm = ?,
                         total_games = ?, updated_at = ?
                     WHERE guild_id = ? AND role = ?
                 """,
                     (
                         new_avg["kda"],
                         new_avg["cs_min"],
                         new_avg["dmg_min"],
                         new_avg["vision"],
                         new_avg["kp"],
                         new_avg["gpm"],
                         total_games,
                         datetime.now(),
                         guild_id,
                         role,
                     ),
                 )
             else:
                 conn.execute(
                     """
                     INSERT INTO role_averages
                     (guild_id, role, avg_kda, avg_cs_min, avg_dmg_min,
                      avg_vision, avg_kp, avg_gpm, total_games, total_players)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 1)
                 """,
                     (
                         guild_id,
                         role,
                         new_stats["kda"],
                         new_stats["cs_min"],
                         new_stats["dmg_min"],
                         new_stats["vision"],
                         new_stats["kp"],
                         new_stats["gpm"],
                     ),
                 )
 
     def get_player_ranking(
         self, discord_id: str, role: str, stat: str
     ) -> Optional[int]:
         """Get player's ranking for a stat in a role."""
         with self._get_connection() as conn:
             rows = conn.execute(
                 f"""
                 SELECT discord_id, AVG({stat}) as avg_stat
                 FROM player_stats
                 WHERE role = ?
                 GROUP BY discord_id
                 ORDER BY avg_stat DESC
             """,
                 (role,),
             ).fetchall()
 
             for i, row in enumerate(rows, 1):
                 if row["discord_id"] == discord_id:
                     return i
             return None
 
     # --- Member roles (for natural language queries) ---
 
     def set_member_role(self, guild_id: str, discord_id: str, role: str) -> None:
         """Save or update a member's main LoL role."""
         with self._get_connection() as conn:
             conn.execute(
                 """
                 INSERT OR REPLACE INTO member_roles (guild_id, discord_id, role, updated_at)
                 VALUES (?, ?, ?, ?)
             """,
                 (guild_id, discord_id, role, datetime.now()),
             )
 
     def get_member_role(self, guild_id: str, discord_id: str) -> Optional[str]:
         """Get a member's main LoL role."""
         with self._get_connection() as conn:
             row = conn.execute(
                 """
                 SELECT role FROM member_roles
                 WHERE guild_id = ? AND discord_id = ?
             """,
                 (guild_id, discord_id),
             ).fetchone()
             return row["role"] if row else None
 
 
 # Global database instance
 _db: Optional[Database] = None
 
 
 def get_database() -> Database:
     """Get or create database instance."""
     global _db
     if _db is None:
         _db = Database()
     return _db
 
