#!/usr/bin/env python3
"""
Script to clean up stuck Laozhang video tasks after routing fix.
Updates status to 'failed' for tasks stuck in 'queued', 'starting' or 'processing' states.
"""
import asyncio
import os
import sys
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from tortoise import Tortoise
from apps.api.src.domain.models import MiniAppVideoPrediction

# ANSI color codes for terminal output
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

# Laozhang models to clean up
LAOZHANG_MODELS = ['sora-2-enhanced', 'veo-3.1-fast-fl']
STUCK_STATUSES = ['queued', 'starting', 'processing']
HOURS_AGO = 1

async def cleanup_stuck_tasks(dry_run: bool = False):
    """Finds and updates stuck Laozhang video tasks."""
    
    print(f"{Colors.HEADER}{Colors.BOLD}=== Laozhang Stuck Tasks Cleanup ==={Colors.ENDC}\n")
    
    print(f"{Colors.CYAN}Connecting to database...{Colors.ENDC}")
    
    # Connect to DB
    await Tortoise.init(
        db_url=os.getenv("DATABASE_URL", "postgres://user:pass@localhost:5432/mitai_bot"),
        modules={"models": ["apps.api.src.domain.models"]}
    )
    
    print(f"{Colors.GREEN}✓ Connected{Colors.ENDC}\n")
    
    # Calculate the time threshold (1 hour ago)
    time_threshold = datetime.utcnow() - timedelta(hours=HOURS_AGO)
    
    print(f"{Colors.CYAN}Searching for stuck Laozhang tasks...{Colors.ENDC}")
    print(f"  Models: {Colors.YELLOW}{', '.join(LAOZHANG_MODELS)}{Colors.ENDC}")
    print(f"  Statuses: {Colors.YELLOW}{', '.join(STUCK_STATUSES)}{Colors.ENDC}")
    print(f"  Created before: {Colors.YELLOW}{time_threshold.strftime('%Y-%m-%d %H:%M:%S UTC')}{Colors.ENDC}\n")
    
    # Find stuck Laozhang tasks
    stuck_tasks = await MiniAppVideoPrediction.filter(
        status__in=STUCK_STATUSES,
        model_id__in=LAOZHANG_MODELS,
        queued_at__lt=time_threshold
    ).all()
    
    count = len(stuck_tasks)
    
    if count == 0:
        print(f"{Colors.GREEN}✨ No stuck Laozhang tasks found. System is clean.{Colors.ENDC}")
        await Tortoise.close_connections()
        return
    
    print(f"{Colors.BOLD}Found {Colors.RED}{count}{Colors.ENDC}{Colors.BOLD} stuck task(s):{Colors.ENDC}\n")
    
    # Display task information
    print(f"{Colors.BOLD}{'ID':<40} {'Model':<20} {'Status':<12} {'Created At':<20}{Colors.ENDC}")
    print("-" * 95)
    
    for task in stuck_tasks:
        created_str = task.queued_at.strftime('%Y-%m-%d %H:%M:%S') if task.queued_at else 'N/A'
        # Color coding: CYAN for queued, YELLOW for starting, RED for processing
        if task.status == 'queued':
            status_color = Colors.CYAN
        elif task.status == 'starting':
            status_color = Colors.YELLOW
        else:
            status_color = Colors.RED
        print(f"{task.prediction_id:<40} {task.model_id:<20} {status_color}{task.status:<12}{Colors.ENDC} {created_str:<20}")
    
    print()
    
    if dry_run:
        print(f"{Colors.YELLOW}🔍 DRY RUN MODE - No changes will be made{Colors.ENDC}")
        await Tortoise.close_connections()
        return
    
    # Ask for confirmation
    print(f"{Colors.YELLOW}⚠️  This will update all {count} task(s) to status='failed'{Colors.ENDC}")
    print(f"{Colors.YELLOW}   Error message: 'Task stuck after Laozhang integration issue, cleaned up after routing fix'{Colors.ENDC}\n")
    
    try:
        confirmation = input(f"{Colors.BOLD}Continue? (yes/no): {Colors.ENDC}").strip().lower()
    except KeyboardInterrupt:
        print(f"\n{Colors.YELLOW}Operation cancelled by user.{Colors.ENDC}")
        await Tortoise.close_connections()
        return
    
    if confirmation not in ['yes', 'y']:
        print(f"{Colors.YELLOW}Operation cancelled.{Colors.ENDC}")
        await Tortoise.close_connections()
        return
    
    print(f"\n{Colors.CYAN}Updating tasks...{Colors.ENDC}\n")
    
    # Update tasks to failed status
    updated_count = 0
    error_message = "Task stuck after Laozhang integration issue, cleaned up after routing fix"
    
    for task in stuck_tasks:
        try:
            task.status = 'failed'
            task.error_message = error_message
            task.completed_at = datetime.utcnow()
            await task.save()
            
            print(f"{Colors.GREEN}✓{Colors.ENDC} Updated {task.prediction_id} (was: {task.model_id}/{STUCK_STATUSES[0] if task.status == 'failed' else STUCK_STATUSES[1]})")
            updated_count += 1
        except Exception as e:
            print(f"{Colors.RED}✗{Colors.ENDC} Failed to update {task.prediction_id}: {e}")
    
    print(f"\n{Colors.GREEN}{Colors.BOLD}✅ Successfully updated {updated_count}/{count} task(s){Colors.ENDC}")
    
    # Close connections
    await Tortoise.close_connections()

def main():
    """Main entry point."""
    # Check for dry-run flag
    dry_run = '--dry-run' in sys.argv
    
    if dry_run:
        print(f"{Colors.CYAN}Running in DRY RUN mode...{Colors.ENDC}\n")
    
    try:
        asyncio.run(cleanup_stuck_tasks(dry_run=dry_run))
    except KeyboardInterrupt:
        print(f"\n{Colors.YELLOW}Operation interrupted by user.{Colors.ENDC}")
        sys.exit(1)
    except Exception as e:
        print(f"{Colors.RED}❌ Error executing cleanup script: {e}{Colors.ENDC}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()