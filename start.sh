 #!/bin/bash
 
 echo "========================================"
 echo "   Discord LoL Bot - Launcher"
 echo "========================================"
 echo
 
 # Check if Docker is running
 if ! docker info > /dev/null 2>&1; then
     echo "[ERROR] Docker is not running!"
     echo "Please start Docker first."
     exit 1
 fi
 
 # Check if .env exists
 if [ ! -f .env ]; then
     echo "[ERROR] .env file not found!"
     echo "Please copy .env.example to .env and fill in your tokens."
     exit 1
 fi
 
 echo "[INFO] Starting Discord LoL Bot..."
 docker-compose up -d
 
 if [ $? -ne 0 ]; then
     echo "[ERROR] Failed to start bot!"
     exit 1
 fi
 
 echo "[SUCCESS] Bot started successfully!"
 echo
 echo "To view logs: docker-compose logs -f"
 echo "To stop: ./stop.sh"
 
