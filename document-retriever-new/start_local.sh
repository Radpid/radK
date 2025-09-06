#!/bin/bash

# Document Loading API - Local Development Startup Script

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

# Function to show usage
show_usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  --app-only          Start only the FastAPI app on port 8000"
    echo "  --worker-only       Start only the Celery worker"
    echo "  --beat-only         Start only the Celery beat scheduler"
    echo "  --all               Start app, worker, and beat (default)"
    echo "  --clean-db          Clean/reset the database to empty state"
    echo "  --clean-db-and-start Clean database and start all services"
    echo "  --help              Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0                 # Start all services (app on port 8000)"
    echo "  $0 --app-only      # Start only the FastAPI app"
    echo "  $0 --worker-only   # Start only the Celery worker"
    echo "  $0 --clean-db      # Clean the database and start fresh"
    echo "  $0 --clean-db-and-start # Clean DB and start all services"
}

# Function to clean/reset the database
clean_database() {
    local no_exit=${1:-false}
    
    print_info "Cleaning database..."
    
    # Check if alembic is available
    if ! command -v alembic &> /dev/null; then
        print_error "Alembic not found. Please install it: pip install alembic"
        exit 1
    fi
    
    # Confirm with user
    print_warning "This will delete ALL data in the database and reset it to empty state."
    echo "   Are you sure you want to continue? (y/N)"
    read -r response
    if [[ ! "$response" =~ ^[Yy]$ ]]; then
        print_info "Database cleaning cancelled."
        if [ "$no_exit" = "false" ]; then
            exit 0
        fi
        return 1
    fi
    
    # Stop any running services first
    print_info "Stopping any running services..."
    if [ -f .celery/app.pid ]; then
        APP_PID=$(cat .celery/app.pid)
        if ps -p $APP_PID > /dev/null; then
            kill $APP_PID 2>/dev/null || true
            print_status "Stopped FastAPI app"
        fi
        rm -f .celery/app.pid
    fi
    
    if [ -f .celery/worker.pid ]; then
        WORKER_PID=$(cat .celery/worker.pid)
        if ps -p $WORKER_PID > /dev/null; then
            kill $WORKER_PID 2>/dev/null || true
            print_status "Stopped Celery worker"
        fi
        rm -f .celery/worker.pid
    fi
    
    if [ -f .celery/beat.pid ]; then
        BEAT_PID=$(cat .celery/beat.pid)
        if ps -p $BEAT_PID > /dev/null; then
            kill $BEAT_PID 2>/dev/null || true
            print_status "Stopped Celery beat"
        fi
        rm -f .celery/beat.pid
    fi
    
    # Reset database using Alembic
    print_info "Resetting database to base state..."
    if alembic downgrade base; then
        print_status "Database reset to base state"
    else
        print_error "Failed to reset database to base state"
        exit 1
    fi
    
    # Run migrations to create fresh tables
    print_info "Running migrations to create fresh tables..."
    if alembic upgrade head; then
        print_status "Database cleaned and migrated successfully"
    else
        print_error "Failed to run migrations"
        exit 1
    fi
    
    print_status "Database cleaning completed successfully!"
    if [ "$no_exit" = "false" ]; then
        print_info "You can now start the services with: $0 --all"
    fi
}

# Function to activate conda environment
activate_conda_env() {
    print_info "Activating conda environment..."
    
    # Check if conda is available
    if ! command -v conda &> /dev/null; then
        print_warning "Conda not found. Skipping environment activation."
        return 0
    fi
    
    # Try to activate the environment
    if conda activate document-retriever-api 2>/dev/null; then
        print_status "Activated conda environment: document-retriever-api"
    else
        print_warning "Could not activate conda environment 'document-retriever-api'"
        print_info "Make sure the environment exists: conda create -n document-retriever-api python=3.12"
        print_info "Or activate it manually: conda activate document-retriever-api"
        echo "   Press Enter to continue anyway..."
        read
    fi
}

# Function to check if .env file exists and create if needed
setup_env() {
    if [ ! -f .env ]; then
        print_warning "Creating .env file from template..."
        if [ -f env.example ]; then
            cp env.example .env
            print_status "Created .env file from template"
            print_warning "Please edit .env file with your configuration before continuing"
            echo "   Press Enter when ready to continue..."
            read
        else
            print_error "env.example file not found. Please create a .env file manually."
            exit 1
        fi
    fi
}

# Function to start FastAPI app on port 8000
start_app() {
    print_info "Starting FastAPI app on port 8000..."
    
    # Check if port 8000 is available
    if lsof -Pi :8000 -sTCP:LISTEN -t >/dev/null 2>&1; then
        print_warning "Port 8000 is already in use. Stopping existing process..."
        lsof -ti:8000 | xargs kill -9 2>/dev/null || true
        sleep 2
    fi
    
    # Start the app using uvicorn
    print_status "Starting app with uvicorn..."
    uvicorn document_retriever_api.main:app --host 0.0.0.0 --port 8000 --reload &
    APP_PID=$!
    
    # Wait for the app to start (give it more time)
    print_info "Waiting for app to start up..."
    sleep 5
    
    # Check if app started successfully with retries
    print_info "Checking if app is ready..."
    for i in {1..3}; do
        if curl -s http://localhost:8000/health/live >/dev/null 2>&1; then
            print_status "FastAPI app is running at: http://localhost:8000"
            print_status "API documentation: http://localhost:8000/docs"
            echo $APP_PID > .celery/app.pid
            return 0
        elif curl -s http://localhost:8000/health/ready >/dev/null 2>&1; then
            print_status "FastAPI app is running at: http://localhost:8000"
            print_status "API documentation: http://localhost:8000/docs"
            echo $APP_PID > .celery/app.pid
            return 0
        else
            if [ $i -lt 3 ]; then
                print_warning "Health check attempt $i failed, retrying in 2 seconds..."
                sleep 2
            fi
        fi
    done
    
    print_error "Failed to start FastAPI app - health checks failed after 3 attempts"
    print_info "The app might still be starting up. Check manually at: http://localhost:8000/docs"
    print_info "You can also check the logs to see what's happening."
    exit 1
}

# Function to start Celery worker
start_worker() {
    print_info "Starting Celery worker..."
    
    # Start the worker
    celery -A document_retriever_api.workers.worker.celery_app worker -Q documents --loglevel=INFO &
    WORKER_PID=$!
    
    # Wait a moment for the worker to start
    sleep 2
    
    # Check if worker started successfully
    if ps -p $WORKER_PID > /dev/null; then
        print_status "Celery worker is running (PID: $WORKER_PID)"
        echo $WORKER_PID > .celery/worker.pid
    else
        print_error "Failed to start Celery worker"
        exit 1
    fi
}

# Function to start Celery beat
start_beat() {
    print_info "Starting Celery beat scheduler..."
    
    # Clean up any corrupted Celery beat files
    if [ -f .celery/celerybeat-schedule.dat ] && [ ! -s .celery/celerybeat-schedule.dat ]; then
        print_warning "Found empty/corrupted Celery beat schedule file. Cleaning up..."
        rm -f .celery/celerybeat-schedule.*
        print_status "Cleaned up corrupted Celery beat files"
    fi
    
    # Start the beat scheduler
    celery -A document_retriever_api.workers.worker.celery_app beat --loglevel=INFO &
    BEAT_PID=$!
    
    # Wait a moment for the beat to start
    sleep 2
    
    # Check if beat started successfully
    if ps -p $BEAT_PID > /dev/null; then
        print_status "Celery beat scheduler is running (PID: $BEAT_PID)"
        echo $BEAT_PID > .celery/beat.pid
    else
        print_error "Failed to start Celery beat scheduler"
        exit 1
    fi
}

# Function to cleanup processes
cleanup() {
    print_info "Stopping services..."
    
    # Stop app
    if [ -f .celery/app.pid ]; then
        APP_PID=$(cat .celery/app.pid)
        if ps -p $APP_PID > /dev/null; then
            kill $APP_PID 2>/dev/null || true
            print_status "Stopped FastAPI app"
        fi
        rm -f .celery/app.pid
    fi
    
    # Stop worker
    if [ -f .celery/worker.pid ]; then
        WORKER_PID=$(cat .celery/worker.pid)
        if ps -p $WORKER_PID > /dev/null; then
            kill $WORKER_PID 2>/dev/null || true
            print_status "Stopped Celery worker"
        fi
        rm -f .celery/worker.pid
    fi
    
    # Stop beat
    if [ -f .celery/beat.pid ]; then
        BEAT_PID=$(cat .celery/beat.pid)
        if ps -p $BEAT_PID > /dev/null; then
            kill $BEAT_PID 2>/dev/null || true
            print_status "Stopped Celery beat"
        fi
        rm -f .celery/beat.pid
    fi
    
    print_status "All services stopped"
    exit 0
}

# Main script logic
case "${1:---all}" in
    --app-only)
        #activate_conda_env
        setup_env
        start_app
        print_info "Press Ctrl+C to stop the app"
        trap 'cleanup' INT
        wait
        ;;
    --worker-only)
        #activate_conda_env
        setup_env
        start_worker
        print_info "Press Ctrl+C to stop the worker"
        trap 'cleanup' INT
        wait
        ;;
    --beat-only)
        #activate_conda_env
        setup_env
        start_beat
        print_info "Press Ctrl+C to stop the beat scheduler"
        trap 'cleanup' INT
        wait
        ;;
    --all)
        #activate_conda_env
        setup_env
        start_app
        start_worker
        start_beat
        
        print_status "Local development environment is ready!"
        print_status "FastAPI app: http://localhost:8000"
        print_status "API docs: http://localhost:8000/docs"
        print_status "Celery worker: Running"
        print_status "Celery beat: Running"
        print_info "Press Ctrl+C to stop all services"
        
        # Wait for interrupt
        trap 'cleanup' INT
        wait
        ;;
    --clean-db)
        clean_database
        ;;
    --clean-db-and-start)
        if clean_database "true"; then
            setup_env
            start_app
            start_worker
            start_beat
            print_status "Local development environment is ready!"
            print_status "FastAPI app: http://localhost:8000"
            print_status "API docs: http://localhost:8000/docs"
            print_status "Celery worker: Running"
            print_status "Celery beat: Running"
            print_info "Press Ctrl+C to stop all services"
            trap 'cleanup' INT
            wait
        else
            print_info "Database cleaning was cancelled. Exiting."
            exit 0
        fi
        ;;
    --help)
        show_usage
        ;;
    *)
        print_error "Unknown option: $1"
        show_usage
        exit 1
        ;;
esac
