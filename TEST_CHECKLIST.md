 # Test Checklist for Discord LoL Bot
 
 ## 1. Bot Startup
 - [ ] Docker is running
 - [ ] `.env` file created with valid tokens
 - [ ] Run `docker-compose up -d` or `start.sh`
 - [ ] Bot appears online in Discord
 
 ## 2. New Member Welcome Flow
 - [ ] New user joins server
 - [ ] User receives DM: "Quel est ton pseudo League of Legends?"
 - [ ] User replies with valid Riot ID (e.g., "ZedMain#EUW")
 - [ ] Bot fetches stats from Riot API
 - [ ] Admin receives DM with stats embed and radar chart
 - [ ] User receives role selection message with emojis
 - [ ] User clicks emoji → role assigned
 
 ## 3. Recruitment
 - [ ] Type: "@Bot on cherche un top et jungle"
 - [ ] Bot ping les rôles correspondants
 - [ ] Users react with ✅
 - [ ] Requester receives DM with who responded
 
 ## 4. Role Management
 - [ ] `!setrole @user top` assigne le rôle top
 - [ ] "Quel rôle joue @user ?" renvoie le rôle
 - [ ] `!linklol Pseudo#TAG` lie un compte LoL
 - [ ] `!mylol` affiche le compte lié
 
 ## 5. Natural Language
 - [ ] "Besoin d'un midlaner" → déclenche un recrutement pour mid
 - [ ] "Quel rôle joue John?" → montre le rôle sauvegardé
 - [ ] "Help" ou "Aide" → affiche l'aide
 
 ## 6. Game Tracking (requires linked accounts)
 - [ ] Linked accounts play ranked flex together
 - [ ] Bot detects finished game (tâche background toutes les 10 min)
 - [ ] Bot poste un résumé de game dans le salon de tracking
 
 ## Troubleshooting
 
 | Issue | Solution |
 |-------|----------|
 | Bot doesn't respond | Check `DISCORD_TOKEN` in `.env` |
 | Riot API errors | Regenerate `RIOT_API_KEY` (expires every 24h) |
 | Can't send DMs | Enable MESSAGE CONTENT INTENT and SERVER MEMBERS INTENT |
 | Roles not found | Ensure role names match in `.env` et dans le serveur Discord |
 
