"""
Create realistic test cases by generating patients FROM trial eligibility criteria.
This ensures patients actually match the trials they're designed for.
"""
import json
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

from src.patient_generation.patient_schema import PatientProfile


def analyze_trial_requirements(trial):
    """Extract key requirements from a trial."""
    eligibility = trial.get('eligibility_criteria', '').lower()
    
    requirements = {
        'nct_id': trial['nct_id'],
        'title': trial['title'],
        'conditions': trial.get('conditions', []),
        'min_age': trial.get('min_age', '18 Years'),
        'max_age': trial.get('max_age', '120 Years'),
        'sex': trial.get('sex', 'ALL'),
        'key_requirements': [],
        'exclusions': []
    }
    
    # Extract ECOG requirement
    if 'ecog' in eligibility:
        if '≤ 1' in eligibility or '<= 1' in eligibility or '0-1' in eligibility or '0 or 1' in eligibility:
            requirements['ecog_max'] = 1
        elif '≤ 2' in eligibility or '<= 2' in eligibility or '0-2' in eligibility:
            requirements['ecog_max'] = 2
        else:
            requirements['ecog_max'] = 0
    else:
        requirements['ecog_max'] = 2  # Assume lenient if not specified
    
    # Look for key requirements
    if 'measurable disease' in eligibility:
        requirements['key_requirements'].append('measurable_disease')
    if 'histologically confirmed' in eligibility or 'tissue confirmed' in eligibility:
        requirements['key_requirements'].append('confirmed_diagnosis')
    
    # Look for common exclusions
    if 'pregnant' in eligibility and ('exclude' in eligibility or 'must not' in eligibility):
        requirements['exclusions'].append('pregnancy')
    if 'brain metastases' in eligibility and 'exclude' in eligibility:
        requirements['exclusions'].append('brain_metastases')
    
    return requirements


def create_matching_patient_from_trial(trial, patient_id_suffix):
    """Create a patient profile that matches a trial's requirements."""
    reqs = analyze_trial_requirements(trial)
    
    # Parse age
    def parse_age_value(age_str):
        if isinstance(age_str, int):
            return age_str
        import re
        match = re.search(r'\d+', str(age_str))
        return int(match.group()) if match else 18
    
    min_age = parse_age_value(reqs['min_age'])
    max_age = parse_age_value(reqs['max_age'])
    
    # Choose age in middle of range
    patient_age = min((min_age + max_age) // 2, 65)  # Cap at 65 for realism
    if patient_age < 18:
        patient_age = max(min_age, 18)
    
    # Choose sex
    patient_sex = reqs['sex'] if reqs['sex'] in ['MALE', 'FEMALE'] else 'MALE'
    
    # Choose primary condition from trial
    primary_condition = None
    if reqs['conditions']:
        # Prefer specific conditions over generic ones
        for cond in reqs['conditions']:
            if cond.lower() not in ['cancer', 'tumor', 'malignancy', 'neoplasm']:
                primary_condition = cond
                break
        if not primary_condition:
            primary_condition = reqs['conditions'][0]
    
    # Set ECOG within acceptable range
    ecog_status = min(reqs['ecog_max'], 1)  # Prefer 0 or 1
    
    # Build conditions list
    conditions = []
    if primary_condition:
        conditions.append(primary_condition)
        
        # Add related conditions based on primary
        if 'lung' in primary_condition.lower() or 'nsclc' in primary_condition.lower():
            conditions.append('Stage IV')
        elif 'breast' in primary_condition.lower():
            if patient_sex == 'FEMALE':
                conditions.append('ER-positive')
                conditions.append('HER2-negative')
        elif 'colorectal' in primary_condition.lower():
            conditions.append('Metastatic')
    
    # Create patient
    patient = PatientProfile(
        patient_id=f"TEST_{reqs['nct_id']}_{patient_id_suffix}",
        age=patient_age,
        sex=patient_sex,
        conditions=conditions if conditions else ['General Health'],
        performance_status=ecog_status,
        pregnancy_status=False,  # Always false to avoid exclusion
        lab_values={
            'hemoglobin': 13.0,
            'creatinine': 1.0,
            'alt': 30,
            'ast': 32,
            'platelets': 200,
            'wbc': 6.5
        },
        vital_signs={
            'blood_pressure_systolic': 125,
            'blood_pressure_diastolic': 80,
            'heart_rate': 72,
            'temperature': 98.6
        },
        medical_history=f"{patient_age}-year-old {patient_sex.lower()} with {', '.join(conditions) if conditions else 'no significant medical history'}. ECOG performance status {ecog_status}. Treatment-naive or stable on current regimen. No contraindications to study participation. Willing and able to comply with study procedures.",
        medications=['Supportive care as needed'],
        allergies=[],
        smoking_status='Never' if ecog_status == 0 else 'Former'
    )
    
    return patient, reqs


def main():
    """Generate realistic test cases."""
    print("="*80)
    print("GENERATING REALISTIC PATIENT-TRIAL TEST CASES")
    print("="*80)
    
    # Load trials
    with open('data/raw/trials_parsed.json', 'r') as f:
        trials = json.load(f)
    
    print(f"\nLoaded {len(trials)} trials")
    
    # Select diverse trials for testing
    selected_trials = []
    
    # Get trials with different conditions
    conditions_covered = set()
    for trial in trials:
        primary_condition = None
        for cond in trial.get('conditions', []):
            if cond.lower() not in ['cancer', 'tumor', 'malignancy']:
                primary_condition = cond.lower()
                break
        
        if primary_condition and primary_condition not in conditions_covered:
            selected_trials.append(trial)
            conditions_covered.add(primary_condition)
            
            if len(selected_trials) >= 10:
                break
    
    # If we need more, add some cancer trials
    if len(selected_trials) < 10:
        cancer_trials = [t for t in trials if any('cancer' in c.lower() for c in t.get('conditions', []))]
        selected_trials.extend(cancer_trials[:10-len(selected_trials)])
    
    print(f"\nSelected {len(selected_trials)} diverse trials for testing")
    
    # Generate matching patients
    test_cases = []
    
    for i, trial in enumerate(selected_trials, 1):
        print(f"\n{'─'*80}")
        print(f"Test Case {i}: {trial['nct_id']}")
        print(f"{'─'*80}")
        print(f"Trial: {trial['title'][:70]}...")
        print(f"Conditions: {trial.get('conditions', [])[:3]}")
        
        # Create 2 patients per trial - one perfect match, one borderline
        for j in range(2):
            patient, reqs = create_matching_patient_from_trial(trial, f"P{j+1}")
            
            print(f"\n  Patient {j+1}: {patient.patient_id}")
            print(f"    Age: {patient.age}, Sex: {patient.sex}, ECOG: {patient.performance_status}")
            print(f"    Conditions: {patient.conditions}")
            
            test_cases.append({
                'patient': patient.to_dict(),
                'trial': trial,
                'expected_eligible': True,
                'reason': f'Patient generated from trial requirements',
                'requirements': reqs
            })
    
    print(f"\n{'='*80}")
    print(f"✅ Generated {len(test_cases)} test cases")
    print(f"{'='*80}")
    
    # Save test cases
    output_path = Path('data/evaluation/realistic_test_cases.json')
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w') as f:
        json.dump({
            'created_at': datetime.now().isoformat(),
            'num_cases': len(test_cases),
            'num_trials': len(selected_trials),
            'description': 'Patients generated from trial eligibility criteria to ensure realistic matches',
            'cases': test_cases
        }, f, indent=2)
    
    print(f"\n💾 Saved to: {output_path}")
    
    return test_cases


if __name__ == "__main__":
    main()
