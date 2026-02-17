 import os
 import logging
 from typing import Optional, Dict
 
 from PIL import Image, ImageDraw, ImageFont
 import matplotlib
 
 matplotlib.use("Agg")
 import matplotlib.pyplot as plt  # noqa: E402
 import numpy as np  # noqa: E402
 
 logger = logging.getLogger("lol-bot.image_generator")
 
 # LoL-themed colors
 COLORS: Dict[str, str] = {
     "background": "#0a0a0a",
     "foreground": "#1a1a1a",
     "accent": "#c9aa6e",  # LoL gold
     "win": "#0ac8b9",  # Cyan for wins
     "loss": "#e84057",  # Red for losses
     "text": "#f0f0f0",
     "grid": "#2a2a2a",
 }
 
 
 def create_game_summary(
     game_data: dict, output_path: str = "data/game_summary.png"
 ) -> str:
     """Create a simple game summary image."""
     width, height = 800, 400
 
     # Create image
     img = Image.new("RGB", (width, height), COLORS["background"])
     draw = ImageDraw.Draw(img)
 
     # Title
     result = "VICTORY" if game_data.get("win") else "DEFEAT"
     color = COLORS["win"] if game_data.get("win") else COLORS["loss"]
 
     try:
         font_large = ImageFont.truetype(
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36
         )
         font_medium = ImageFont.truetype(
             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24
         )
     except Exception:  # noqa: BLE001
         font_large = ImageFont.load_default()
         font_medium = ImageFont.load_default()
 
     # Draw result
     draw.text(
         (width // 2, 30),
         result,
         fill=color,
         font=font_large,
         anchor="mt",
     )
 
     # Draw champion and KDA
     y_pos = 100
     draw.text(
         (50, y_pos),
         f"Champion: {game_data.get('champion', 'Unknown')}",
         fill=COLORS["text"],
         font=font_medium,
     )
     y_pos += 40
     draw.text(
         (50, y_pos),
         f"KDA: {game_data.get('kills', 0)}/"
         f"{game_data.get('deaths', 0)}/"
         f"{game_data.get('assists', 0)}",
         fill=COLORS["text"],
         font=font_medium,
     )
 
     # Save
     os.makedirs(os.path.dirname(output_path), exist_ok=True)
     img.save(output_path)
     return output_path
 
 
 def create_radar_chart(
     player_stats: dict,
     role_averages: Optional[dict],
     player_name: str,
     role: str,
     server_name: str,
     output_path: str = "data/radar_chart.png",
 ) -> str:
     """Create a radar chart comparing player to role averages."""
 
     # Stats to display
     categories = ["KDA", "CS/min", "DMG/min", "Vision", "KP%", "GPM"]
 
     # Player values (normalize to 0-100)
     player_values = [
         min(player_stats.get("kda", 0) / 10 * 100, 100),  # KDA / 10 * 100
         min(player_stats.get("cs_min", 0) / 10 * 100, 100),  # CS/min / 10 * 100
         min(player_stats.get("dmg_min", 0) / 1000 * 100, 100),  # DMG/min / 1000 * 100
         min(player_stats.get("vision", 0) / 2 * 100, 100),  # Vision / 2 * 100
         player_stats.get("kp", 0),  # KP already in %
         min(player_stats.get("gpm", 0) / 500 * 100, 100),  # GPM / 500 * 100
     ]
 
     # Role average values
     if role_averages:
         avg_values = [
             min(role_averages.get("avg_kda", 0) / 10 * 100, 100),
             min(role_averages.get("avg_cs_min", 0) / 10 * 100, 100),
             min(role_averages.get("avg_dmg_min", 0) / 1000 * 100, 100),
             min(role_averages.get("avg_vision", 0) / 2 * 100, 100),
             role_averages.get("avg_kp", 0),
             min(role_averages.get("avg_gpm", 0) / 500 * 100, 100),
         ]
     else:
         avg_values = [50, 50, 50, 50, 50, 50]  # Default if no data
 
     # Number of variables
     n = len(categories)
 
     # Compute angle for each axis
     angles = [i / float(n) * 2 * np.pi for i in range(n)]
     angles += angles[:1]  # Complete the loop
 
     # Add values to complete the loop
     player_values += player_values[:1]
     avg_values += avg_values[:1]
 
     # Create figure
     fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(projection="polar"))
     fig.patch.set_facecolor(COLORS["background"])
     ax.set_facecolor(COLORS["foreground"])
 
     # Draw role averages (dashed red line)
     ax.plot(angles, avg_values, "r--", linewidth=2, label=f"{role.capitalize()} Average")
     ax.fill(angles, avg_values, "r", alpha=0.1)
 
     # Draw player stats (solid gold line)
     ax.plot(
         angles,
         player_values,
         color=COLORS["accent"],
         linewidth=3,
         label=player_name,
     )
     ax.fill(angles, player_values, color=COLORS["accent"], alpha=0.25)
 
     # Add category labels
     ax.set_xticks(angles[:-1])
     ax.set_xticklabels(categories, color=COLORS["text"], size=12)
 
     # Styling
     ax.set_ylim(0, 100)
     ax.tick_params(colors=COLORS["text"])
     ax.grid(color=COLORS["grid"])
 
     # Title and legend
     plt.title(
         f"{player_name} vs {role.capitalize()} Average\n{server_name}",
         color=COLORS["text"],
         size=14,
         pad=20,
     )
     ax.legend(
         loc="upper right",
         bbox_to_anchor=(1.3, 1.1),
         facecolor=COLORS["foreground"],
         edgecolor=COLORS["accent"],
         labelcolor=COLORS["text"],
     )
 
     # Save
     os.makedirs(os.path.dirname(output_path), exist_ok=True)
     plt.tight_layout()
     plt.savefig(output_path, facecolor=COLORS["background"], dpi=100)
     plt.close()
 
     return output_path
 
