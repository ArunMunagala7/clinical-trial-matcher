"""
Quick start script to run the entire pipeline.
"""
from main import run_full_pipeline

if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════════╗
    ║   AI-Powered Clinical Trial Matching System             ║
    ║   Using LLMs + Knowledge Graphs                          ║
    ╚══════════════════════════════════════════════════════════╝
    """)
    
    print("\nThis will run the complete pipeline:")
    print("  1. Fetch clinical trials from ClinicalTrials.gov")
    print("  2. Build Neo4j knowledge graph")
    print("  3. Generate synthetic patient profiles")
    print("  4. Create ground truth labels")
    print("  5. Evaluate matching systems\n")
    
    response = input("Continue? (y/n): ")
    
    if response.lower() == 'y':
        run_full_pipeline()
    else:
        print("Aborted.")
