# Clinical Trial Matcher - Quick Start Guide

## 🚀 Quick Setup (5 minutes)

### 1. Install Dependencies

```bash
# Run the setup script
./setup.sh

# Or manually:
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

### 2. Configure Environment

Edit `.env` file and add your credentials:

```bash
# Required
OPENAI_API_KEY=sk-your-api-key-here
NEO4J_PASSWORD=your-neo4j-password

# Optional (defaults provided)
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
```

**Get your OpenAI API key**: https://platform.openai.com/api-keys

### 3. Start Neo4j

Open Neo4j Desktop and start your database. Default connection:
- URI: `bolt://localhost:7687`
- Username: `neo4j`
- Password: (set in .env)

### 4. Run the Pipeline

```bash
# Activate virtual environment
source venv/bin/activate

# Run full pipeline
python run_pipeline.py

# Or run individual steps:
python main.py fetch                # 1. Fetch trials (~5 min)
python main.py build-graph          # 2. Build graph (~10 min)
python main.py generate-patients    # 3. Generate patients (~5 min)
python main.py ground-truth         # 4. Create labels (~2 min)
python main.py evaluate             # 5. Run evaluation (~15 min)
```

## 📁 Project Structure

```
clinical-trial-matcher/
├── src/
│   ├── data_acquisition/      # Fetch trials from ClinicalTrials.gov
│   ├── knowledge_graph/        # Neo4j graph construction
│   ├── patient_generation/     # Synthetic patient profiles
│   ├── matching/               # Rule-based, LLM, Hybrid matchers
│   ├── evaluation/             # Metrics and evaluation
│   └── utils/                  # Configuration and logging
├── data/                       # Data storage
├── notebooks/                  # Analysis notebooks
├── visualizations/             # Generated plots
├── main.py                     # Main CLI
├── run_pipeline.py            # Quick run script
└── config.yaml                # Configuration
```

## 🎯 What Each Step Does

### Step 1: Fetch Trials (~5 min)
- Downloads ~250 clinical trials from ClinicalTrials.gov
- Covers: cancer, diabetes, cardiovascular, asthma, COPD
- Parses eligibility criteria, conditions, interventions
- Output: `data/raw/trials_parsed.json`

### Step 2: Build Graph (~10 min)
- Creates Neo4j knowledge graph
- Nodes: Trial, Condition, Intervention, Criterion, Location
- Relationships: HAS_CONDITION, REQUIRES_INTERVENTION, etc.
- Extracts entities using NLP

### Step 3: Generate Patients (~5 min)
- Creates 200 synthetic patient profiles
- Realistic demographics, conditions, medications, lab values
- Uses LLM for medical history generation
- Output: `data/patients/patients.json`

### Step 4: Ground Truth (~2 min)
- Generates ~300 patient-trial pairs
- Rule-based eligibility labels (ground truth)
- Output: `data/evaluation/ground_truth.json`

### Step 5: Evaluate (~15 min)
- Compares 3 matching systems:
  1. **Rule-Based**: Fast, deterministic
  2. **LLM-Based**: Accurate, natural language reasoning
  3. **Hybrid**: Best of both (Graph retrieval + LLM ranking)
- Metrics: Accuracy, Precision, Recall, F1, ROC-AUC
- Output: `data/evaluation/evaluation_results.json`

## 📊 View Results

### Command Line Summary
Results are printed after evaluation showing metrics comparison.

### Detailed Analysis
Open `notebooks/analysis.md` and run cells to generate:
- Performance comparison plots
- Confusion matrices
- Trade-off analysis (accuracy vs speed)
- Detailed evaluation report

### Files
- `data/evaluation/evaluation_results.json` - Full results
- `visualizations/` - Generated plots
- `logs/clinical_trial_matcher.log` - Execution logs

## 🔧 Troubleshooting

### Neo4j Connection Error
```
Error: Failed to connect to Neo4j
```
**Fix**: Ensure Neo4j Desktop is running and credentials in `.env` are correct.

### OpenAI API Error
```
Error: OpenAI client not initialized
```
**Fix**: Add valid `OPENAI_API_KEY` to `.env` file.

### spaCy Model Missing
```
OSError: Can't find model 'en_core_web_sm'
```
**Fix**: Run `python -m spacy download en_core_web_sm`

### Import Errors
```
ModuleNotFoundError: No module named 'openai'
```
**Fix**: Activate venv and reinstall: `pip install -r requirements.txt`

## 💡 Tips

### Cost Optimization
- LLM evaluation uses `gpt-4o-mini` (cheap)
- Estimated cost for full pipeline: ~$0.50-$1.00
- Adjust number of patients in `config.yaml` to control cost

### Performance
- Rule-based matcher: Instant (~0.1s per patient)
- LLM matcher: Slower (~5s per patient)
- Hybrid: Balanced (~2s per patient)

### Customization
Edit `config.yaml` to:
- Change disease areas
- Adjust number of trials/patients
- Configure matching parameters

## 📝 Example Usage

### Match a Single Patient
```python
from src.patient_generation.generate_patients import load_patients
from src.matching.hybrid_matcher import HybridMatcher
from src.knowledge_graph.neo4j_client import Neo4jClient

# Load patient
patients = load_patients()
patient = patients[0]

# Find matches
client = Neo4jClient()
matcher = HybridMatcher(neo4j_client=client)
matches = matcher.find_matching_trials(patient, top_k=5)

for match in matches:
    print(f"{match['nct_id']}: {match['trial_title']}")
    print(f"  Score: {match['combined_score']:.2f}")
    print(f"  Eligible: {match['eligible']}\n")
```

### Query Knowledge Graph
```python
from src.knowledge_graph.neo4j_client import Neo4jClient

client = Neo4jClient()

# Find trials for a condition
trials = client.find_trials_by_condition("diabetes", limit=5)
for trial in trials:
    print(f"{trial['nct_id']}: {trial['title']}")

# Get database stats
stats = client.get_database_stats()
print(stats)
```

## 🎓 Expected Results

After running the full pipeline, you should see:

**Data Collected:**
- 250 clinical trials
- 200 synthetic patients
- ~2000 graph nodes
- ~5000 graph relationships

**Evaluation Metrics (approximate):**
- Rule-Based: Accuracy ~0.70-0.75, F1 ~0.65-0.70
- LLM-Based: Accuracy ~0.80-0.85, F1 ~0.75-0.80
- Hybrid: Accuracy ~0.85-0.90, F1 ~0.80-0.85

The hybrid approach should show the best overall performance, combining graph-based retrieval efficiency with LLM reasoning accuracy.

## 📚 Next Steps

1. **Explore the code** - Well-documented, modular design
2. **Customize for your use case** - Add disease areas, modify matching logic
3. **Scale up** - Process more trials, use larger LLMs
4. **Add features** - Patient similarity, trial recommendations, explanations
5. **Deploy** - Build API, web interface, or integration

## 🆘 Support

For issues or questions:
1. Check logs in `logs/clinical_trial_matcher.log`
2. Review error messages carefully
3. Ensure all dependencies are installed
4. Verify Neo4j and OpenAI credentials

## 📄 License

MIT License - Free to use and modify for your projects!
