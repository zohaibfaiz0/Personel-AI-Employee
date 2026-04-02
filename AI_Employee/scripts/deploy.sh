#!/bin/bash
# AI Employee Cloud Deployment Script
# Usage: ./scripts/deploy.sh [up|down|logs|status|restart] [service]
#
# This script manages the AI Employee Docker deployment.
# It handles building, starting, stopping, and monitoring the containers.

set -e

COMPOSE_FILE="docker-compose.yml"
ACTION=${1:-up}
SERVICE=${2:-}

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

print_header() {
    echo -e "${BLUE}============================================${NC}"
    echo -e "${BLUE}  AI Employee Deployment Manager${NC}"
    echo -e "${BLUE}============================================${NC}"
}

case $ACTION in
    up)
        print_header
        echo -e "${GREEN}Starting AI Employee Cloud...${NC}"
        docker compose -f $COMPOSE_FILE up -d --build
        echo ""
        echo -e "${GREEN}Services started!${NC}"
        echo ""
        echo "Access points:"
        echo -e "  Dashboard: ${YELLOW}http://localhost:8501${NC}"
        echo -e "  Odoo:      ${YELLOW}http://localhost:8069${NC}"
        echo ""
        echo "Container status:"
        docker compose -f $COMPOSE_FILE ps
        ;;

    down)
        print_header
        echo -e "${YELLOW}Stopping AI Employee Cloud...${NC}"
        docker compose -f $COMPOSE_FILE down
        echo -e "${GREEN}All services stopped.${NC}"
        ;;

    logs)
        docker compose -f $COMPOSE_FILE logs -f ${SERVICE:-ai-employee-cloud}
        ;;

    status)
        print_header
        echo -e "${BLUE}Container Status:${NC}"
        docker compose -f $COMPOSE_FILE ps
        echo ""
        echo -e "${BLUE}Health Checks:${NC}"
        for container in $(docker compose -f $COMPOSE_FILE ps -q 2>/dev/null); do
            name=$(docker inspect --format='{{.Name}}' $container | sed 's/\///')
            status=$(docker inspect --format='{{.State.Health.Status}}' $container 2>/dev/null || echo "no health check")
            if [ "$status" = "healthy" ]; then
                echo -e "  ${GREEN}$name: $status${NC}"
            elif [ "$status" = "unhealthy" ]; then
                echo -e "  ${RED}$name: $status${NC}"
            else
                echo -e "  ${YELLOW}$name: $status${NC}"
            fi
        done
        ;;

    restart)
        print_header
        echo -e "${YELLOW}Restarting ${SERVICE:-all services}...${NC}"
        docker compose -f $COMPOSE_FILE restart ${SERVICE:-}
        echo -e "${GREEN}Restart complete.${NC}"
        docker compose -f $COMPOSE_FILE ps
        ;;

    build)
        print_header
        echo -e "${BLUE}Building AI Employee images...${NC}"
        docker compose -f $COMPOSE_FILE build
        echo -e "${GREEN}Build complete.${NC}"
        ;;

    pull)
        print_header
        echo -e "${BLUE}Pulling latest images...${NC}"
        docker compose -f $COMPOSE_FILE pull
        echo -e "${GREEN}Pull complete.${NC}"
        ;;

    local)
        print_header
        echo -e "${GREEN}Starting AI Employee with Local Agent...${NC}"
        docker compose -f docker-compose.yml -f docker-compose.local.yml up -d --build
        echo ""
        echo -e "${GREEN}Services started!${NC}"
        echo ""
        echo "Access points:"
        echo -e "  Cloud Dashboard:  ${YELLOW}http://localhost:8501${NC}"
        echo -e "  Local Dashboard:  ${YELLOW}http://localhost:8502${NC}"
        echo -e "  Odoo:             ${YELLOW}http://localhost:8069${NC}"
        echo ""
        docker compose -f docker-compose.yml -f docker-compose.local.yml ps
        ;;

    *)
        print_header
        echo "Usage: $0 [COMMAND] [SERVICE]"
        echo ""
        echo "Commands:"
        echo "  up       Start all services (default)"
        echo "  down     Stop all services"
        echo "  logs     View logs (optionally specify service)"
        echo "  status   Show container status and health"
        echo "  restart  Restart services"
        echo "  build    Build images without starting"
        echo "  pull     Pull latest base images"
        echo "  local    Start with local agent (multi-agent mode)"
        echo ""
        echo "Services: ai-employee-cloud, ai-employee-local, odoo, db"
        echo ""
        echo "Examples:"
        echo "  $0 up              # Start cloud agent"
        echo "  $0 local           # Start cloud + local agents"
        echo "  $0 logs odoo       # View Odoo logs"
        echo "  $0 restart ai-employee-cloud"
        exit 1
        ;;
esac
