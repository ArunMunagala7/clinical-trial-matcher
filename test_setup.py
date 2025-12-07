"""
Test script to verify project setup and configuration.
"""
import sys
from pathlib import Path

def test_imports():
    """Test that all required packages can be imported."""
    print("Testing imports...")
    
    required_packages = [
        ('openai', 'OpenAI'),
        ('neo4j', 'Neo4j'),
        ('pandas', 'Pandas'),
        ('numpy', 'NumPy'),
        ('requests', 'Requests'),
        ('spacy', 'spaCy'),
        ('sklearn', 'scikit-learn'),
        ('yaml', 'PyYAML'),
        ('dotenv', 'python-dotenv'),
        ('tqdm', 'tqdm'),
    ]
    
    failed = []
    for package, name in required_packages:
        try:
            __import__(package)
            print(f"  ✓ {name}")
        except ImportError:
            print(f"  ✗ {name} - MISSING")
            failed.append(name)
    
    return len(failed) == 0, failed


def test_spacy_model():
    """Test that spaCy model is downloaded."""
    print("\nTesting spaCy model...")
    try:
        import spacy
        nlp = spacy.load("en_core_web_sm")
        print("  ✓ spaCy model 'en_core_web_sm' loaded")
        return True
    except OSError:
        print("  ✗ spaCy model 'en_core_web_sm' not found")
        print("    Run: python -m spacy download en_core_web_sm")
        return False


def test_environment():
    """Test environment variables."""
    print("\nTesting environment configuration...")
    from src.utils import OPENAI_API_KEY, NEO4J_PASSWORD
    
    issues = []
    
    if not OPENAI_API_KEY:
        print("  ✗ OPENAI_API_KEY not set")
        issues.append("OPENAI_API_KEY")
    else:
        # Mask the key for security
        masked_key = OPENAI_API_KEY[:7] + "..." + OPENAI_API_KEY[-4:]
        print(f"  ✓ OPENAI_API_KEY set ({masked_key})")
    
    if not NEO4J_PASSWORD:
        print("  ✗ NEO4J_PASSWORD not set")
        issues.append("NEO4J_PASSWORD")
    else:
        print(f"  ✓ NEO4J_PASSWORD set (***)")
    
    return len(issues) == 0, issues


def test_neo4j_connection():
    """Test Neo4j database connection."""
    print("\nTesting Neo4j connection...")
    try:
        from src.knowledge_graph.neo4j_client import Neo4jClient
        
        client = Neo4jClient()
        # Simple test query
        result = client.execute_query("RETURN 1 as test")
        client.close()
        
        if result and result[0].get('test') == 1:
            print("  ✓ Neo4j connection successful")
            return True
        else:
            print("  ✗ Neo4j connection failed - unexpected result")
            return False
    except Exception as e:
        print(f"  ✗ Neo4j connection failed: {e}")
        print("    Make sure Neo4j Desktop is running")
        return False


def test_openai_connection():
    """Test OpenAI API connection."""
    print("\nTesting OpenAI API connection...")
    try:
        from openai import OpenAI
        from src.utils import OPENAI_API_KEY
        
        if not OPENAI_API_KEY:
            print("  ⊘ Skipped - OPENAI_API_KEY not set")
            return False
        
        client = OpenAI(api_key=OPENAI_API_KEY)
        
        # Simple test call
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "Say 'test successful'"}],
            max_tokens=10
        )
        
        if response.choices[0].message.content:
            print("  ✓ OpenAI API connection successful")
            return True
        else:
            print("  ✗ OpenAI API connection failed - no response")
            return False
    except Exception as e:
        print(f"  ✗ OpenAI API connection failed: {e}")
        print("    Check your OPENAI_API_KEY in .env")
        return False


def test_directory_structure():
    """Test that required directories exist."""
    print("\nTesting directory structure...")
    
    required_dirs = [
        'data/raw',
        'data/processed',
        'data/patients',
        'data/evaluation',
        'logs',
        'visualizations',
    ]
    
    all_exist = True
    for dir_path in required_dirs:
        path = Path(dir_path)
        if path.exists():
            print(f"  ✓ {dir_path}/")
        else:
            print(f"  ✗ {dir_path}/ - MISSING")
            all_exist = False
    
    return all_exist


def main():
    """Run all tests."""
    print("="*60)
    print("CLINICAL TRIAL MATCHER - SETUP VERIFICATION")
    print("="*60)
    
    results = {}
    
    # Test imports
    results['imports'], failed_imports = test_imports()
    
    # Test spaCy model
    results['spacy'] = test_spacy_model()
    
    # Test environment
    results['env'], env_issues = test_environment()
    
    # Test directories
    results['dirs'] = test_directory_structure()
    
    # Test Neo4j (optional - might not be running yet)
    results['neo4j'] = test_neo4j_connection()
    
    # Test OpenAI (optional - API key might not be set yet)
    results['openai'] = test_openai_connection()
    
    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    
    required_tests = ['imports', 'spacy', 'dirs']
    optional_tests = ['env', 'neo4j', 'openai']
    
    required_passed = all(results.get(test, False) for test in required_tests)
    optional_passed = all(results.get(test, False) for test in optional_tests)
    
    if required_passed and optional_passed:
        print("\n✅ ALL TESTS PASSED!")
        print("\nYou're ready to run the pipeline:")
        print("  python run_pipeline.py")
    elif required_passed:
        print("\n⚠️  CORE SETUP COMPLETE (some optional tests failed)")
        print("\nTo complete setup:")
        if not results.get('env'):
            print("  1. Add credentials to .env file")
        if not results.get('neo4j'):
            print("  2. Start Neo4j Desktop")
        if not results.get('openai'):
            print("  3. Verify OPENAI_API_KEY in .env")
        print("\nYou can still run individual steps that don't require failed components.")
    else:
        print("\n❌ SETUP INCOMPLETE")
        print("\nFix the following issues:")
        if not results.get('imports'):
            print(f"  - Install missing packages: {', '.join(failed_imports)}")
            print("    Run: pip install -r requirements.txt")
        if not results.get('spacy'):
            print("  - Download spaCy model")
            print("    Run: python -m spacy download en_core_web_sm")
        if not results.get('dirs'):
            print("  - Create missing directories")
            print("    They will be created automatically on first run")
    
    print("\n" + "="*60)
    
    return 0 if required_passed else 1


if __name__ == "__main__":
    sys.exit(main())
