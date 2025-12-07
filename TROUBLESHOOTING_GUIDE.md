# Clinical Trial Matcher - Troubleshooting Guide

## LLM Matching Issues - Detailed Analysis

### ✅ What's Working

1. **OpenAI API Connection**: Working perfectly
   - API key is valid
   - Model: `gpt-4o-mini`
   - Successfully making API calls
   - Response time: ~5-10 seconds per evaluation

2. **LLM Response Format**: Correct
   ```json
   {
     "eligible": true/false,
     "confidence": 0.0-1.0,
     "reasoning": "Detailed medical explanation",
     "matched_criteria": ["list of satisfied criteria"],
     "failed_criteria": ["list of failed criteria"],
     "uncertain_criteria": ["list of unclear criteria"]
   }
   ```

3. **Medical Reasoning**: Accurate
   - Example: Correctly rejected PAT_00001 (ECOG 3) for lung cancer trial requiring ECOG 0-2
   - Reasoning: "The patient is ineligible due to an ECOG performance status of 3, which does not meet the required status of 0-2."

### ❌ What's NOT Working

#### Issue 1: Field Name Mismatch in Evaluation Display

**Problem**: The test script looks for `explanation` but LLM returns `reasoning`

**Location**: `generate_matching_cases.py` line ~370
```python
explanation = llm_result.get('explanation', 'No explanation provided')  # ❌ WRONG
```

**Fix**: Should be:
```python
explanation = llm_result.get('reasoning', 'No explanation provided')  # ✅ CORRECT
```

**Impact**: Users see "No explanation provided" even though LLM gave detailed reasoning

#### Issue 2: LLM Being Overly Strict

**Problem**: LLM correctly interprets strict eligibility criteria, which leads to many rejections

**Why This Happens**:
1. **Real clinical trials are very strict** - Most trials have 10-20 exclusion criteria
2. **LLM reads ALL criteria** - Including subtle requirements humans might miss
3. **Missing information treated as exclusion** - If patient data doesn't mention something required, LLM says no

**Example from Test Results**:
- **Case 2** (NSCLC patient): REJECTED
  - Patient has NSCLC Stage IV, ECOG 1 ✓
  - Trial requires NSCLC, ECOG ≤1 ✓
  - **BUT** trial also requires:
    - "Measurable disease per RECIST v1.1" - patient data doesn't explicitly confirm
    - "No prior treatment" - patient is "treatment-naive" but LLM wanted explicit confirmation
    - "Adequate organ function" - patient has normal labs but criteria lists specific thresholds

- **Case 3** (Breast cancer): REJECTED
  - Patient has breast cancer ✓
  - Trial is for breast cancer exercise program ✓
  - **BUT** patient data says "completed lumpectomy" and trial might require specific treatment status

**This is actually CORRECT behavior** - the LLM is being medically accurate!

### 🔧 How to Fix/Improve LLM Matching

#### Option 1: Fix Field Name Mismatch (Easy)
```python
# In generate_matching_cases.py
explanation = llm_result.get('reasoning', llm_result.get('explanation', 'No reasoning provided'))
```

#### Option 2: Improve Patient Data Completeness (Medium)
Add more detailed patient data to match trial requirements:
```python
{
  "patient_id": "MATCH_NSCLC_001",
  "measurable_disease": true,  # Add this
  "recist_measurable": true,   # Add this
  "prior_lines_of_therapy": 0,  # Add this
  "organ_function_adequate": true,  # Add this
  "specific_mutation_status": {
    "egfr": "negative",
    "alk": "negative"
  }
}
```

#### Option 3: Adjust LLM Prompt to be More Lenient (Easy)
Modify `src/matching/prompts.py`:
```python
ELIGIBILITY_ASSESSMENT_PROMPT = """...

**Instructions:**
1. Carefully review each inclusion and exclusion criterion
2. Compare the patient's information against each criterion
3. If information is missing but not explicitly excluded, assume it may be acceptable (LENIENT MODE)
4. Determine if the patient is ELIGIBLE, INELIGIBLE, or UNCERTAIN
...
"""
```

#### Option 4: Use Confidence Threshold Instead of Binary (Recommended)
```python
# Consider patients with confidence > 0.5 as "potentially eligible"
llm_match = llm_result.get('eligible', False) or llm_result.get('confidence', 0) > 0.5
```

### 📊 Current Performance Analysis

**From Test Results** (`generate_matching_cases.py` output):

| Matcher | Accuracy | Behavior |
|---------|----------|----------|
| Rule-Based | 66.7% (4/6) | Too strict on ECOG and conditions |
| LLM-Based | 16.7% (1/6) | Very strict, reads all criteria literally |

**Why Low Accuracy?**
- Not because matchers are broken
- Because **matching DESIGNED patients to REAL trials is hard**
- Real trials have 10-20 complex criteria
- Our synthetic patients don't have all required data points

**What This Tells Us**:
1. LLM is working correctly but being medically conservative
2. Need better test case design with complete patient data
3. OR need to adjust matching strategy (use confidence scores)

---

## 🗄️ Neo4j Knowledge Graph Access Guide

### Method 1: Neo4j Desktop Browser (Easiest)

1. **Open Neo4j Desktop**
   - Should already be running on your Mac

2. **Start Your Database**
   - Find your clinical trials database
   - Click "Start" if not running

3. **Open Neo4j Browser**
   - Click "Open" → "Neo4j Browser"
   - Or go to: http://localhost:7474

4. **Login Credentials**
   ```
   Username: neo4j
   Password: #Faster52!
   ```

5. **Run Your First Query**
   ```cypher
   // See how many nodes you have
   MATCH (n) RETURN count(n) as total_nodes
   
   // See node types
   MATCH (n) RETURN DISTINCT labels(n) as node_type, count(*) as count
   
   // Sample some trials
   MATCH (t:Trial) RETURN t LIMIT 10
   
   // Sample some conditions
   MATCH (c:Condition) RETURN c LIMIT 10
   ```

### Method 2: Python Script Access

Create a file `inspect_knowledge_graph.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from src.knowledge_graph.neo4j_client import Neo4jClient

# Connect to Neo4j
neo4j = Neo4jClient()

print("="*80)
print("KNOWLEDGE GRAPH INSPECTION")
print("="*80)

# 1. Count nodes by type
print("\n📊 Node Counts:")
print("-"*80)
with neo4j.driver.session() as session:
    result = session.run("""
        MATCH (n)
        RETURN DISTINCT labels(n)[0] as type, count(*) as count
        ORDER BY count DESC
    """)
    for record in result:
        print(f"  {record['type']:20} {record['count']:>6} nodes")

# 2. Count relationships
print("\n🔗 Relationship Counts:")
print("-"*80)
with neo4j.driver.session() as session:
    result = session.run("""
        MATCH ()-[r]->()
        RETURN type(r) as relationship, count(*) as count
        ORDER BY count DESC
    """)
    for record in result:
        print(f"  {record['relationship']:30} {record['count']:>6} relationships")

# 3. Sample trials
print("\n🏥 Sample Trials:")
print("-"*80)
with neo4j.driver.session() as session:
    result = session.run("""
        MATCH (t:Trial)
        RETURN t.nct_id as nct_id, t.title as title
        LIMIT 5
    """)
    for i, record in enumerate(result, 1):
        print(f"\n  {i}. {record['nct_id']}")
        print(f"     {record['title'][:70]}...")

# 4. Find trials connected to conditions
print("\n🔍 Trial-Condition Network:")
print("-"*80)
with neo4j.driver.session() as session:
    result = session.run("""
        MATCH (t:Trial)-[:STUDIES]->(c:Condition)
        RETURN t.nct_id as trial, c.name as condition
        LIMIT 10
    """)
    for record in result:
        print(f"  {record['trial']} → {record['condition']}")

# 5. Most common conditions
print("\n📈 Most Common Conditions:")
print("-"*80)
with neo4j.driver.session() as session:
    result = session.run("""
        MATCH (c:Condition)<-[:STUDIES]-(t:Trial)
        RETURN c.name as condition, count(t) as trial_count
        ORDER BY trial_count DESC
        LIMIT 10
    """)
    for i, record in enumerate(result, 1):
        print(f"  {i}. {record['condition']:40} ({record['trial_count']} trials)")

# 6. Find patient-trial matches (if patients are in graph)
print("\n👥 Sample Patient-Trial Connections:")
print("-"*80)
with neo4j.driver.session() as session:
    result = session.run("""
        MATCH (p:Patient)-[r]->(t:Trial)
        RETURN p.patient_id as patient, type(r) as relationship, t.nct_id as trial
        LIMIT 5
    """)
    count = 0
    for record in result:
        print(f"  {record['patient']} --[{record['relationship']}]--> {record['trial']}")
        count += 1
    if count == 0:
        print("  (No patient nodes found - patients not added to graph yet)")

neo4j.close()
print("\n✅ Done!")
```

Run it:
```bash
cd /Users/arunmunagala/clinical-trial-matcher
source venv/bin/activate
python inspect_knowledge_graph.py
```

### Method 3: Useful Cypher Queries

#### Find All Trials for a Specific Condition
```cypher
MATCH (t:Trial)-[:STUDIES]->(c:Condition)
WHERE c.name CONTAINS 'Diabetes'
RETURN t.nct_id, t.title, c.name
LIMIT 20
```

#### Find Trials with Multiple Conditions
```cypher
MATCH (t:Trial)-[:STUDIES]->(c:Condition)
WITH t, count(c) as condition_count, collect(c.name) as conditions
WHERE condition_count > 3
RETURN t.nct_id, t.title, condition_count, conditions
LIMIT 10
```

#### Find Intervention Patterns
```cypher
MATCH (t:Trial)-[:USES_INTERVENTION]->(i:Intervention)
RETURN i.name as intervention, count(t) as trial_count
ORDER BY trial_count DESC
LIMIT 20
```

#### Visualize Trial Network
```cypher
// Visualize connections for a specific trial
MATCH (t:Trial {nct_id: 'NCT06518018'})-[r]-(n)
RETURN t, r, n
LIMIT 50
```

#### Find Trials by Age Range
```cypher
MATCH (t:Trial)
WHERE t.min_age IS NOT NULL
RETURN t.nct_id, t.title, t.min_age, t.max_age
ORDER BY t.min_age
LIMIT 20
```

### Method 4: Neo4j Browser Visualization Tips

1. **Click on nodes** to see their properties
2. **Double-click nodes** to expand their connections
3. **Use filters** on the left sidebar to show/hide node types
4. **Change layout**:
   - Click the graph icon (bottom right)
   - Try "Hierarchical" or "Force-directed" layouts

5. **Export data**:
   - Click download icon
   - Export as CSV, JSON, or PNG

### Common Neo4j Graph Patterns in Your System

```cypher
// Pattern 1: Trial studies multiple conditions
(Trial)-[:STUDIES]->(Condition)

// Pattern 2: Trial uses interventions
(Trial)-[:USES_INTERVENTION]->(Intervention)

// Pattern 3: Trials in same phase
(Trial)-[:SAME_PHASE]->(Trial)

// Pattern 4: Similar trials
(Trial)-[:SIMILAR_TO]->(Trial)
```

### Debugging Connection Issues

If you can't connect to Neo4j:

```bash
# Check if Neo4j is running
lsof -i :7687

# Test connection with Python
python -c "
from neo4j import GraphDatabase
driver = GraphDatabase.driver('neo4j://127.0.0.1:7687', auth=('neo4j', '#Faster52!'))
driver.verify_connectivity()
print('✅ Connected!')
driver.close()
"
```

---

## 🎯 Recommended Next Steps

1. **Fix the field name mismatch** (5 minutes)
   - Update `generate_matching_cases.py` to use `reasoning` instead of `explanation`

2. **Inspect your knowledge graph** (10 minutes)
   - Use Neo4j Browser to see what data you have
   - Run the inspection script to get statistics

3. **Improve test cases** (30 minutes)
   - Add more complete patient data
   - Match patients to trials with simpler eligibility criteria
   - Or generate patients FROM trial criteria

4. **Adjust matching strategy** (15 minutes)
   - Consider using confidence thresholds
   - Implement "UNCERTAIN" as a third category
   - Weight LLM reasoning more than binary yes/no

5. **Generate better ground truth** (20 minutes)
   - Use LLM to create patient profiles that match specific trials
   - This ensures you have "known good" test cases
