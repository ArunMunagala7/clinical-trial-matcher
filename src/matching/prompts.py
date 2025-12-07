"""
Prompt templates for LLM-based eligibility matching.
"""

ELIGIBILITY_ASSESSMENT_PROMPT = """You are a clinical trial eligibility expert. Your task is to determine if a patient is eligible for a clinical trial based on the eligibility criteria.

**Clinical Trial Information:**
Title: {trial_title}
NCT ID: {nct_id}
Conditions: {conditions}

**Eligibility Criteria:**
{eligibility_criteria}

**Patient Information:**
- Age: {patient_age} years
- Sex: {patient_sex}
- Medical Conditions: {patient_conditions}
- Current Medications: {patient_medications}
- Lab Values:
{lab_values}
- Vital Signs:
{vital_signs}
- Performance Status: ECOG {performance_status}
- Medical History: {medical_history}

**Instructions:**
1. Carefully review each inclusion and exclusion criterion
2. Compare the patient's information against each criterion
3. **IMPORTANT INTERPRETATION RULES**:
   - If specific test results or measurements are not provided but the patient has no contraindications, assume they may be acceptable (mark as UNCERTAIN, not INELIGIBLE)
   - If the patient's condition matches the trial's target disease, prioritize that match over minor technical criteria
   - Only mark as INELIGIBLE if there is a clear, explicit contradiction (e.g., wrong disease, pregnancy when excluded, critical lab values out of range)
4. Determine if the patient is ELIGIBLE, INELIGIBLE, or UNCERTAIN
5. Provide specific reasons for your decision
6. When in doubt between UNCERTAIN and INELIGIBLE, choose UNCERTAIN

**Output Format (JSON only):**
{{
  "eligible": true/false/null,
  "confidence": 0.0-1.0,
  "reasoning": "Brief explanation of the decision",
  "matched_criteria": ["list of criteria the patient satisfies"],
  "failed_criteria": ["list of criteria the patient fails"],
  "uncertain_criteria": ["list of criteria where eligibility is unclear"]
}}

Respond with only the JSON object, no additional text."""


CRITERION_EVALUATION_PROMPT = """Evaluate if a patient meets a specific eligibility criterion.

**Criterion:**
Type: {criterion_type} (inclusion/exclusion)
Text: {criterion_text}

**Patient Information:**
- Age: {patient_age}
- Sex: {patient_sex}
- Conditions: {patient_conditions}
- Medications: {patient_medications}
- Lab Values: {lab_values}

**Task:**
Determine if the patient MEETS or DOES NOT MEET this criterion.

**Output (JSON only):**
{{
  "meets_criterion": true/false/null,
  "confidence": 0.0-1.0,
  "explanation": "Brief explanation"
}}"""


TRIAL_RANKING_PROMPT = """Rank clinical trials for a patient based on relevance and eligibility likelihood.

**Patient Profile:**
{patient_summary}

**Candidate Trials:**
{trials_list}

**Instructions:**
1. Consider disease relevance, eligibility criteria match, and overall suitability
2. Rank trials from most to least suitable
3. Provide match scores (0-100) and brief justifications

**Output Format (JSON only):**
{{
  "ranked_trials": [
    {{
      "nct_id": "NCT12345678",
      "rank": 1,
      "match_score": 85,
      "justification": "Brief reason for ranking"
    }},
    ...
  ]
}}

Respond with only the JSON object."""


EXPLANATION_GENERATION_PROMPT = """Generate a patient-friendly explanation for why they are eligible or ineligible for a clinical trial.

**Trial:** {trial_title}
**Eligibility Decision:** {decision}
**Technical Reasoning:** {technical_reasoning}

**Instructions:**
Create a clear, compassionate explanation in 2-3 sentences that:
- Uses simple language (avoid medical jargon)
- Explains the main reason for eligibility/ineligibility
- Is encouraging and supportive

**Output:**
Plain text explanation only (no JSON)."""


CONDITION_MATCHING_PROMPT = """Determine if two medical conditions are semantically equivalent or related.

**Condition 1:** {condition_1}
**Condition 2:** {condition_2}

**Task:**
Determine the relationship between these conditions.

**Output (JSON only):**
{{
  "relationship": "exact_match" | "related" | "unrelated",
  "confidence": 0.0-1.0,
  "explanation": "Brief explanation"
}}"""
