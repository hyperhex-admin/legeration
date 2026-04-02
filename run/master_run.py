import logging
import argparse
import subprocess
import os
import sys

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)

def run_script(script_name, args=None):
    cmd = [sys.executable, script_name]
    if args:
        cmd.extend(args)
    
    logger.info(f"Executing: {' '.join(cmd)}")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        logger.error(f"Script failed: {script_name}")
        return False
    return True

def main():
    parser = argparse.ArgumentParser(description="Lead Generation pipeline orchestrator.")
    parser.add_argument("--limit", type=int, default=10, help="Number of new sites to discover")
    parser.add_argument("--output-dir", type=str, default="output", help="Output directory")
    parser.add_argument("--legacy", action="store_true", help="Use legacy batch pipeline")
    args = parser.parse_args()

    if args.legacy:
        logger.info("Using legacy batch pipeline")
        
        logger.info("Stage 1: Discovering new leads")
        if not run_script("leads_generation.py", ["--limit", str(args.limit)]):
            return

        logger.info("Stage 2: Processing leads (validation)")
        if not run_script("process_leads.py"):
            return

        logger.info("Stage 3: Generating personalized emails")
        if not run_script("generate_emails.py"):
            return

        logger.info("Pipeline complete - Check output directory for results")
    else:
        logger.info("Using streaming pipeline")
        run_script("streaming_pipeline.py", ["--limit", str(args.limit), "--output-dir", args.output_dir])
        logger.info(f"Pipeline complete - Output: {args.output_dir}/")

if __name__ == "__main__":
    main()
