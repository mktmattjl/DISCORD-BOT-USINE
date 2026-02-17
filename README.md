 # Discord LoL Flex Bot
 
 Bot Discord pour gérer votre équipe League of Legends : recrutement, rôles et suivi des games Flex.
 
 ## Fonctionnalités principales
 
 - Recrutement par rôles via mention du bot (`@Bot on cherche un top et jungle`)
 - Attribution de rôle via réactions en DM pour les nouveaux membres
 - Liaison de compte LoL (`!linklol Pseudo#TAG`) et rappel (`!mylol`)
 - Récupération basique de stats LoL via l’API Riot
 - Génération d’un radar chart comparant le joueur à une moyenne de rôle
 - Tâche en arrière-plan pour détecter et logger les ranked Flex récentes
 
 ## Installation & Lancement rapide
 
 1. **Cloner le projet**  
 2. **Créer un fichier `.env`** à partir de `.env.example` et remplir :
    - `DISCORD_TOKEN`
    - `RIOT_API_KEY`
    - `TRACKING_CHANNEL_ID` (ID du salon où poster les résultats de game, optionnel)
 3. Lancer avec Docker :
 
 ```bash
 docker-compose up -d --build
 ```
 
 Le bot va s’enregistrer, charger les cogs et commencer à suivre les comptes LoL liés.
 
 ## Commandes utiles
 
 - `!linklol Pseudo#TAG` : lie ton compte LoL
 - `!mylol` : affiche le compte LoL lié
 - `!setrole @user role` : (admin) assigne un rôle LoL
 - `!ask` : explique comment utiliser le bot
 
