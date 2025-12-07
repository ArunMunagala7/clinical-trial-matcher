# AI-Powered Clinical Trial Matching

An intelligent system that uses Large Language Models (LLMs) and Knowledge Graphs to match patients with relevant clinical trials.

## Overview

This project demonstrates a **hybrid approach** to clinical trial matching that combines:
- **Knowledge Graphs** (Neo4j) for efficient trial retrieval
- **Large Language Models** (OpenAI GPT-4o-mini) for nuanced eligibility reasoning
- **Rule-Based Matching** for fast baseline filtering
- **Hybrid Retrieval** combining graph-based retrieval with LLM re-ranking

## Features

### Core Capabilities
- 🔍 **Automated Trial Acquisition**: Fetch and parse trials from ClinicalTrials.gov API
- 🕸️ **Knowledge Graph**: Neo4j-based graph with 300+ trials, 500+ conditions, 8,600+ relationships
- 🤖 **LLM Reasoning**: GPT-4o-mini interprets complex eligibility criteria
- 👥 **Patient Generation**: Synthetic patient profiles with realistic medical histories
- 📊 **Multi-Matcher Evaluation**: Compare rule-based, LLM-based, and hybrid approaches
- 📈 **Comprehensive Testing**: Multiple test case generators for different scenarios

### Advanced Features
- **Scalable Architecture**: Handles 300+ trials efficiently
- **Exclusion Criteria Parsing**: Advanced parsing to avoid false matches
- **Graph-Based Retrieval**: Leverages Neo4j for fast candidate identification
- **Hybrid Re-ranking**: Combines rule-based scores with LLM confidence
- **Detailed Evaluation**: Confusion matrices, complexity-based analysis, disagreement tracking

## Project Structure

```
clinical-trial-matcher/
├── data/                       # Data storage
├── src/                        # Source code
│   ├── data_acquisition/      # Trial data fetching
│   ├── knowledge_graph/       # Neo4j graph management
│   ├── patient_generation/    # Synthetic patient creation
│   ├── matching/              # Matching algorithms
│   ├── evaluation/            # Metrics and evaluation
│   └── utils/                 # Utilities
├── notebooks/                  # Jupyter notebooks
├── tests/                      # Unit tests
├── visualizations/            # Generated plots
└── logs/                      # Application logs
```

## Quick Setup

### 1. Run Setup Script

```bash
./setup.sh
```

This will:
- Create virtual environment
- Install all dependencies
- Download spaCy model
- Create .env file from template

### 2. Add Your Credentials

Edit `.env` file:
```bash
OPENAI_API_KEY=sk-your-api-key-here
NEO4J_PASSWORD=your-neo4j-password
## Usage

### Complete Pipeline Execution

Run the full pipeline with 300 trials:
```bash
source venv/bin/activate
python run_pipeline.py
```

### Step-by-Step Execution

```bash
source venv/bin/activate

# 1. Fetch trials from ClinicalTrials.gov
python main.py fetch                # ~30 seconds for 300 trials

# 2. Build Neo4j knowledge graph
python main.py build-graph          # ~2-3 minutes

# 3. Generate synthetic patients
python main.py generate-patients    # ~2 minutes for 50 patients

# 4. Run evaluation (optional)
python main.py evaluate             # ~15-20 minutes
```

### Specialized Test Case Evaluations

#### Exclusion-Safe Test Cases
Test cases designed to avoid exclusion criteria violations:
```bash
# Generate 40 clean test cases
python create_exclusion_safe_cases.py

# Run evaluation with all three matchers
python run_exclusion_safe_evaluation.py
```

#### Hybrid Showcase Cases
Test cases optimized for demonstrating hybrid matching advantages:
```bash
# Generate 30 showcase cases
python create_hybrid_showcase_cases.py

# Run comprehensive evaluation
python run_hybrid_showcase_evaluation.py
```

### Individual Matcher Testing

```bash
# Test rule-based matcher only
python -c "from src.matching.rule_matcher import RuleBasedMatcher; ..."

# Test LLM matcher only
python -c "from src.matching.llm_matcher import LLMMatcher; ..."

# Test hybrid matcher
python -c "from src.matching.hybrid_matcher import HybridMatcher; ..."
```

## Components

### Data Acquisition
- Fetches trials from ClinicalTrials.gov API with configurable disease areas
- Parses eligibility criteria, conditions, interventions, locations
- Supports up to 300+ trials per run
- Stores structured trial data in JSON format

### Knowledge Graph (Neo4j)
- **Nodes**: Trial, Condition, Intervention, EligibilityCriterion, Location
- **Relationships**: 
  - HAS_CONDITION (Trial → Condition)
  - REQUIRES_INTERVENTION (Trial → Intervention)
  - HAS_CRITERION (Trial → EligibilityCriterion)
  - LOCATED_AT (Trial → Location)
- **Statistics** (300 trial dataset):
  - 300 trials
  - 505 unique conditions
  - 471 interventions
  - 8,679 total relationships
- Enables efficient graph-based candidate retrieval

### Patient Generation
- Creates realistic synthetic patient profiles using medical ontologies
- **Attributes**: Demographics, conditions, medications, ECOG status, biomarkers
- Draws from pool of 490+ unique medical conditions
- HIPAA-safe (no real patient data)
- Configurable patient count (default: 50)

### Matching Systems

#### 1. Rule-Based Matcher
- Direct parsing of age, sex, condition criteria
- Fast execution (<0.01s per match)
- Good baseline performance (~55% accuracy)
- Limited by rigid rule interpretation

#### 2. LLM-Based Matcher
- Natural language reasoning with GPT-4o-mini
- Interprets complex eligibility criteria
- Detects nuanced exclusions
- Slower (~3s per match) but more conservative
- Can be overly strict (~15-30% accuracy on synthetic cases)

#### 3. Hybrid Matcher (Recommended)
- **Step 1**: Graph-based retrieval (top-K candidates)
- **Step 2**: Rule-based filtering
- **Step 3**: LLM re-ranking with confidence scoring
- **Scoring**: 40% rule-based + 60% LLM confidence
- Balances speed and accuracy (~24s per match, 30% accuracy)

### Evaluation Framework

#### Test Case Generators
1. **create_realistic_test_cases.py**: General purpose test cases
2. **create_hybrid_showcase_cases.py**: Cases highlighting hybrid advantages
3. **create_exclusion_safe_cases.py**: Cases avoiding exclusion criteria

#### Metrics & Analysis
- **Performance Metrics**: Accuracy, True Positives, False Negatives
- **Confusion Matrices**: Per-matcher analysis
- **Complexity Breakdown**: High/Medium/Low complexity cases
- **Disagreement Tracking**: Cases where matchers differ
- **Timing Analysis**: Average time per case
- **Rich Console Output**: Color-coded results with tables

#### Evaluation Results Location
- `data/evaluation/exclusion_safe_results.json`
- `data/evaluation/hybrid_showcase_results.json`
- Includes detailed predictions, reasoning, and error analysis

## Configuration

### config.yaml
```yaml
matching:
  retrieval_top_k: 50      # Graph retrieval candidates (scaled for 300 trials)
  ranking_top_k: 15        # Final ranked results
  
patient_generation:
  num_patients: 50
  
data_acquisition:
  num_test_trials: 300     # Total trials to fetch
```

### .env
```bash
OPENAI_API_KEY=sk-your-key-here
NEO4J_PASSWORD=your-password
MAX_TRIALS=300
DISEASE_AREAS=oncology,diabetes,cardiovascular,respiratory,asthma,COPD
```

## Performance Benchmarks

### Dataset Scale
- **Trials**: 300 across 5 disease areas
- **Patients**: 50 synthetic profiles
- **Graph Size**: 8,679 relationships
- **Test Cases**: 40 exclusion-safe cases

### Matcher Performance (Exclusion-Safe Test Cases)
| Matcher | Accuracy | Avg Time | Strengths |
|---------|----------|----------|-----------|
| Rule-Based | 55% | 0.00s | Fast, good baseline |
| LLM-Based | 15% | 2.98s | Detailed reasoning, overly conservative |
| Hybrid | 30% | 24.17s | Balanced approach, scalable |

### Complexity-Based Performance
| Complexity | Rule | LLM | Hybrid |
|------------|------|-----|--------|
| High (20 cases) | 50% | 10% | 25% |
| Medium (20 cases) | 60% | 20% | 35% |

## Key Findings & Insights

### Challenge: LLM Over-Strictness
- LLM matcher detects nuanced exclusion criteria that rule-based systems miss
- Can result in conservative rejections (15-30% acceptance rate)
- Highlights the complexity of real-world eligibility criteria interpretation

### Hybrid Approach Benefits
- Graph retrieval efficiently narrows 300 trials to top-K candidates
- LLM re-ranking adds nuanced reasoning layer
- Scalable architecture for larger trial databases

### Test Case Design Lessons
- Generating truly eligible synthetic patients is challenging
- Need explicit exclusion criteria parsing to avoid false positives
- Real-world clinical trial criteria are more complex than basic age/condition matching

## Future Enhancements

- [ ] Fine-tune LLM to be less conservative while maintaining accuracy
- [ ] Implement caching for LLM responses to improve speed
- [ ] Add support for biomarker-based matching
- [ ] Incorporate patient preference and geographic location
- [ ] Build web interface for interactive matching
- [ ] Expand to 1000+ trials across more disease areas

## Troubleshooting

### Neo4j Connection Issues
```bash
# Start Neo4j
neo4j start

# Check status
neo4j status

# Set password in .env
NEO4J_PASSWORD=your-password
```

### OpenAI API Errors
```bash
# Verify API key
echo $OPENAI_API_KEY

# Check rate limits - add delays if needed
# Update config.yaml: llm_delay: 1.0
```

### Memory Issues with Large Evaluations
```bash
# Reduce batch size in config.yaml
retrieval_top_k: 20  # Instead of 50
ranking_top_k: 10    # Instead of 15
```

## Project Files

### Main Scripts
- `main.py` - CLI entry point for pipeline steps
- `run_pipeline.py` - Complete automated pipeline
- `create_exclusion_safe_cases.py` - Generate clean test cases
- `run_exclusion_safe_evaluation.py` - Run comprehensive evaluation

### Source Code
- `src/matching/rule_matcher.py` - Rule-based matching logic
- `src/matching/llm_matcher.py` - LLM-based matching with prompts
- `src/matching/hybrid_matcher.py` - Hybrid approach combining both
- `src/knowledge_graph/graph_builder.py` - Neo4j graph construction
- `src/patient_generation/generate_patients.py` - Patient synthesis

## License

MIT License - See LICENSE file for details

## Author

**Arun Munagala**
- GitHub: [@ArunMunagala7](https://github.com/ArunMunagala7)
- Project: [clinical-trial-matcher](https://github.com/ArunMunagala7/clinical-trial-matcher)

## Acknowledgments

- ClinicalTrials.gov for trial data
- OpenAI for GPT-4o-mini API
- Neo4j for graph database technology
- Python medical NLP community

---

**Note**: This is a research/educational project. Not intended for clinical use without proper validation and regulatory approval.
