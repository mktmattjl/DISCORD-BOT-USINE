 import os
 from typing import List, Optional
 
 # Valid LoL roles
 VALID_ROLES = ["top", "jungle", "mid", "adc", "support"]
 
 # Role name variations for detection
 ROLE_ALIASES = {
     "top": ["top", "toplaner", "toplane", "top lane"],
     "jungle": ["jungle", "jungler", "jgl", "jg"],
     "mid": ["mid", "midlaner", "midlane", "mid lane"],
     "adc": ["adc", "bot", "botlaner", "botlane", "marksman", "ad carry"],
     "support": ["support", "supp", "sup", "supporting"],
 }
 
 
 class Config:
     """Bot configuration."""
 
     def __init__(self):
         self.command_prefix = os.getenv("COMMAND_PREFIX", "!")
         self.recruitment_timeout = int(os.getenv("RECRUITMENT_TIMEOUT", "300"))
 
         # Load role names from env
         self.roles = {
             "top": os.getenv("ROLE_TOP", "top"),
             "jungle": os.getenv("ROLE_JUNGLE", "jungle"),
             "mid": os.getenv("ROLE_MID", "mid"),
             "adc": os.getenv("ROLE_ADC", "adc"),
             "support": os.getenv("ROLE_SUPPORT", "support"),
         }
 
         # Optional tracking channel
         self.tracking_channel_id = os.getenv("TRACKING_CHANNEL_ID") or None
 
     def get_role_name(self, role: str) -> Optional[str]:
         """Get Discord role name for a role key."""
         return self.roles.get(role.lower())
 
     def is_valid_role(self, role: str) -> bool:
         """Check if a role is valid."""
         return role.lower() in VALID_ROLES
 
 
 # Global config instance
 _config: Optional[Config] = None
 
 
 def get_config() -> Config:
     """Get or create config instance."""
     global _config
     if _config is None:
         _config = Config()
     return _config
 
 
 def extract_roles_from_text(text: str) -> List[str]:
     """Extract role mentions from text."""
     text_lower = text.lower()
     found_roles: List[str] = []
 
     for role, aliases in ROLE_ALIASES.items():
         for alias in aliases:
             if alias in text_lower:
                 found_roles.append(role)
                 break
 
     return found_roles
 
 
 def normalize_role(role_text: str) -> Optional[str]:
     """Normalize a role string to standard role name."""
     role_lower = role_text.lower().strip()
 
     for role, aliases in ROLE_ALIASES.items():
         if role_lower in aliases or role_lower == role:
             return role
 
     return None
 
