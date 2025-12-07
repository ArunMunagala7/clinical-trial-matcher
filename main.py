"""
Main entry point for the clinical trial matcher project.
"""
import sys
import argparse
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.utils import setup_logger

logger = setup_logger(__name__)


def setup_environment():
    """Initial setup and environment check."""
    from src.utils import OPENAI_API_KEY, NEO4J_PASSWORD
    
    issues = []
    
    if not OPENAI_API_KEY:
        issues.append("⚠️  OPENAI_API_KEY not set in .env file")
    
    if not NEO4J_PASSWORD:
        issues.append("⚠️  NEO4J_PASSWORD not set in .env file")
    
    if issues:
        print("\n" + "="*60)
        print("SETUP ISSUES DETECTED:")
        print("="*60)
        for issue in issues:
            print(issue)
        print("\nPlease create a .env file based on .env.example")
        print("and set the required credentials.")
        print("="*60 + "\n")
        return False
    
    print("✓ Environment configured correctly\n")
    return True


def fetch_trials():
    """Fetch clinical trials from ClinicalTrials.gov."""
    from src.data_acquisition.fetch_trials import main
    logger.info("Fetching clinical trials...")
    main()


def build_graph():
    """Build Neo4j knowledge graph."""
    from src.knowledge_graph.graph_builder import main
    logger.info("Building knowledge graph...")
    main()


def generate_patients():
    """Generate synthetic patients."""
    from src.patient_generation.generate_patients import main
    logger.info("Generating synthetic patients...")
    main()


def generate_ground_truth():
    """Generate ground truth labels."""
    from src.evaluation.ground_truth import main
    logger.info("Generating ground truth...")
    main()


def run_evaluation():
    """Run evaluation."""
    from src.evaluation.run_evaluation import main
    logger.info("Running evaluation...")
    main()


def run_full_pipeline():
    """Run the complete pipeline."""
    print("\n" + "="*60)
    print("CLINICAL TRIAL MATCHER - FULL PIPELINE")
    print("="*60 + "\n")
    
    steps = [
        ("1. Fetching clinical trials", fetch_trials),
        ("2. Building knowledge graph", build_graph),
        ("3. Generating synthetic patients", generate_patients),
        ("4. Generating ground truth", generate_ground_truth),
        ("5. Running evaluation", run_evaluation)
    ]
    
    for step_name, step_func in steps:
        print(f"\n{'='*60}")
        print(f"STEP: {step_name}")
        print(f"{'='*60}\n")
        
        try:
            step_func()
            print(f"\n✓ {step_name} completed successfully\n")
        except Exception as e:
            print(f"\n✗ {step_name} failed: {e}\n")
            logger.error(f"Pipeline failed at {step_name}: {e}", exc_info=True)
            return False
    
    print("\n" + "="*60)
    print("PIPELINE COMPLETED SUCCESSFULLY!")
    print("="*60 + "\n")
    return True


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="AI-Powered Clinical Trial Matching System"
    )
    
    parser.add_argument(
        'command',
        choices=['setup', 'fetch', 'build-graph', 'generate-patients', 
                'ground-truth', 'evaluate', 'full-pipeline'],
        help='Command to execute'
    )
    
    parser.add_argument(
        '--check-env',
        action='store_true',
        help='Check environment configuration'
    )
    
    args = parser.parse_args()
    
    # Check environment if requested
    if args.check_env or args.command == 'setup':
        setup_environment()
        if args.command == 'setup':
            return
    
    # Execute command
    commands = {
        'fetch': fetch_trials,
        'build-graph': build_graph,
        'generate-patients': generate_patients,
        'ground-truth': generate_ground_truth,
        'evaluate': run_evaluation,
        'full-pipeline': run_full_pipeline
    }
    
    if args.command in commands:
        commands[args.command]()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
