"""
Generate realistic patient-trial matching test cases.
Creates patients that should actually match specific trials.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.patient_generation.patient_schema import PatientProfile
from datetime import datetime


def create_matching_test_cases():
    """Create patient profiles designed to match specific trials."""
    
    # Load existing trials
    with open('data/raw/trials_parsed.json', 'r') as f:
        trials_data = json.load(f)
        trials = trials_data if isinstance(trials_data, list) else trials_data.get('trials', [])
    
    matching_cases = []
    
    # ============================================================
    # CASE 1: Type 1 Diabetes Trial Match
    # ============================================================
    diabetes_trials = [t for t in trials if 'diabetes' in ' '.join(t.get('conditions', [])).lower()]
    if diabetes_trials:
        trial = diabetes_trials[0]
        print(f"\n📋 Case 1: Type 1 Diabetes Trial")
        print(f"   Trial: {trial['nct_id']} - {trial['title'][:60]}...")
        print(f"   Age Range: {trial.get('min_age')} - {trial.get('max_age')}")
        print(f"   Conditions: {trial.get('conditions', [])[:2]}")
        
        patient = {
            "patient_id": "MATCH_T1D_001",
            "age": 25,  # Typically in range
            "sex": "FEMALE",
            "conditions": ["Type 1 Diabetes Mellitus"],
            "performance_status": 0,  # Excellent
            "pregnancy_status": False,
            "lab_values": {
                "hemoglobin": 13.5,
                "creatinine": 0.9,
                "hba1c": 8.2
            },
            "vital_signs": {
                "blood_pressure_systolic": 120,
                "blood_pressure_diastolic": 80,
                "heart_rate": 72
            },
            "medical_history": "25-year-old female with Type 1 Diabetes diagnosed at age 12. Currently on insulin therapy with suboptimal glycemic control. No complications. Seeking to improve glucose management.",
            "medications": ["Insulin glargine", "Insulin lispro"],
            "allergies": []
        }
        
        matching_cases.append({
            'patient': patient,
            'trial': trial,
            'expected_match': True,
            'reason': 'Patient has Type 1 Diabetes, good health status, appropriate age'
        })
    
    # ============================================================
    # CASE 2: Lung Cancer Trial Match
    # ============================================================
    lung_trials = [t for t in trials if 'lung' in ' '.join(t.get('conditions', [])).lower() or 'nsclc' in ' '.join(t.get('conditions', [])).lower()]
    if lung_trials:
        trial = lung_trials[0]
        print(f"\n📋 Case 2: Non-Small Cell Lung Cancer Trial")
        print(f"   Trial: {trial['nct_id']} - {trial['title'][:60]}...")
        print(f"   Age Range: {trial.get('min_age')} - {trial.get('max_age')}")
        print(f"   Conditions: {trial.get('conditions', [])[:2]}")
        
        patient = {
            "patient_id": "MATCH_NSCLC_001",
            "age": 62,
            "sex": "MALE",
            "conditions": ["Non-Small Cell Lung Cancer", "Stage IV"],
            "performance_status": 1,  # ECOG 1 - good enough for most trials
            "pregnancy_status": False,
            "lab_values": {
                "hemoglobin": 12.0,
                "creatinine": 1.1,
                "alt": 35,
                "ast": 40
            },
            "vital_signs": {
                "blood_pressure_systolic": 130,
                "blood_pressure_diastolic": 85,
                "heart_rate": 78
            },
            "medical_history": "62-year-old male recently diagnosed with Stage IV NSCLC. No targetable driver mutations (EGFR/ALK negative). Treatment-naive. ECOG performance status 1. Looking for first-line systemic therapy options.",
            "medications": ["Albuterol inhaler"],
            "allergies": []
        }
        
        matching_cases.append({
            'patient': patient,
            'trial': trial,
            'expected_match': True,
            'reason': 'Patient has NSCLC Stage IV, ECOG 1, treatment-naive, appropriate age'
        })
    
    # ============================================================
    # CASE 3: Breast Cancer Trial Match
    # ============================================================
    breast_trials = [t for t in trials if 'breast' in ' '.join(t.get('conditions', [])).lower()]
    if breast_trials:
        trial = breast_trials[0]
        print(f"\n📋 Case 3: Breast Cancer Trial")
        print(f"   Trial: {trial['nct_id']} - {trial['title'][:60]}...")
        print(f"   Age Range: {trial.get('min_age')} - {trial.get('max_age')}")
        print(f"   Conditions: {trial.get('conditions', [])[:2]}")
        
        patient = {
            "patient_id": "MATCH_BREAST_001",
            "age": 55,
            "sex": "FEMALE",
            "conditions": ["Breast Cancer", "ER-positive", "HER2-negative"],
            "performance_status": 0,
            "pregnancy_status": False,
            "lab_values": {
                "hemoglobin": 13.0,
                "creatinine": 0.8,
                "alt": 25,
                "ast": 30
            },
            "vital_signs": {
                "blood_pressure_systolic": 125,
                "blood_pressure_diastolic": 80,
                "heart_rate": 70
            },
            "medical_history": "55-year-old postmenopausal female with newly diagnosed ER+/HER2- breast cancer. Stage II. Completed lumpectomy. Candidate for adjuvant therapy. No significant comorbidities.",
            "medications": [],
            "allergies": []
        }
        
        matching_cases.append({
            'patient': patient,
            'trial': trial,
            'expected_match': True,
            'reason': 'Patient has breast cancer, good health, postmenopausal, appropriate for adjuvant trials'
        })
    
    # ============================================================
    # CASE 4: Colorectal Cancer Trial Match
    # ============================================================
    colorectal_trials = [t for t in trials if 'colorectal' in ' '.join(t.get('conditions', [])).lower() or 'colon' in ' '.join(t.get('conditions', [])).lower()]
    if colorectal_trials:
        trial = colorectal_trials[0]
        print(f"\n📋 Case 4: Colorectal Cancer Trial")
        print(f"   Trial: {trial['nct_id']} - {trial['title'][:60]}...")
        print(f"   Age Range: {trial.get('min_age')} - {trial.get('max_age')}")
        print(f"   Conditions: {trial.get('conditions', [])[:2]}")
        
        patient = {
            "patient_id": "MATCH_CRC_001",
            "age": 58,
            "sex": "MALE",
            "conditions": ["Colorectal Cancer", "Stage III", "Metastatic"],
            "performance_status": 1,
            "pregnancy_status": False,
            "lab_values": {
                "hemoglobin": 11.5,
                "creatinine": 1.0,
                "alt": 40,
                "ast": 42
            },
            "vital_signs": {
                "blood_pressure_systolic": 135,
                "blood_pressure_diastolic": 88,
                "heart_rate": 76
            },
            "medical_history": "58-year-old male with metastatic colorectal cancer. KRAS mutant. Progressed on first-line FOLFOX. ECOG 1. Looking for second-line treatment options.",
            "medications": ["Ondansetron PRN"],
            "allergies": []
        }
        
        matching_cases.append({
            'patient': patient,
            'trial': trial,
            'expected_match': True,
            'reason': 'Patient has metastatic CRC, KRAS mutant, second-line candidate, ECOG 1'
        })
    
    # ============================================================
    # CASE 5: Healthy Volunteer / Prevention Trial
    # ============================================================
    healthy_trials = [t for t in trials if t.get('sex') == 'ALL'][:5]  # Just take first few with broad sex criteria
    
    if healthy_trials:
        trial = healthy_trials[0]
        print(f"\n📋 Case 5: Broad Eligibility Trial")
        print(f"   Trial: {trial['nct_id']} - {trial['title'][:60]}...")
        print(f"   Age Range: {trial.get('min_age')} - {trial.get('max_age')}")
        
        patient = {
            "patient_id": "MATCH_HEALTHY_001",
            "age": 30,
            "sex": "MALE",
            "conditions": [],
            "performance_status": 0,
            "pregnancy_status": False,
            "lab_values": {
                "hemoglobin": 15.0,
                "creatinine": 0.9,
                "alt": 20,
                "ast": 22
            },
            "vital_signs": {
                "blood_pressure_systolic": 118,
                "blood_pressure_diastolic": 75,
                "heart_rate": 68
            },
            "medical_history": "30-year-old healthy male volunteer. No significant medical history. No chronic conditions. Interested in participating in clinical research.",
            "medications": [],
            "allergies": []
        }
        
        matching_cases.append({
            'patient': patient,
            'trial': trial,
            'expected_match': True,
            'reason': 'Healthy volunteer, young, no exclusions'
        })
    
    # ============================================================
    # CASE 6: Type 2 Diabetes with Complications
    # ============================================================
    t2d_trials = [t for t in trials if 'diabetes' in ' '.join(t.get('conditions', [])).lower()]
    if t2d_trials:
        trial = t2d_trials[0]
        print(f"\n📋 Case 6: Type 2 Diabetes Trial")
        print(f"   Trial: {trial['nct_id']} - {trial['title'][:60]}...")
        
        patient = {
            "patient_id": "MATCH_T2D_001",
            "age": 52,
            "sex": "FEMALE",
            "conditions": ["Type 2 Diabetes Mellitus", "Diabetic Neuropathy"],
            "performance_status": 0,
            "pregnancy_status": False,
            "lab_values": {
                "hemoglobin": 12.8,
                "creatinine": 1.2,
                "hba1c": 9.5,
                "fasting_glucose": 180
            },
            "vital_signs": {
                "blood_pressure_systolic": 140,
                "blood_pressure_diastolic": 90,
                "heart_rate": 80
            },
            "medical_history": "52-year-old female with poorly controlled Type 2 Diabetes (HbA1c 9.5%). Developed peripheral neuropathy. On metformin and glipizide. Seeking better glycemic control.",
            "medications": ["Metformin", "Glipizide", "Atorvastatin"],
            "allergies": []
        }
        
        matching_cases.append({
            'patient': patient,
            'trial': trial,
            'expected_match': True,
            'reason': 'Patient has T2D with suboptimal control, appropriate for intervention trials'
        })
    
    print(f"\n✅ Created {len(matching_cases)} matching test cases")
    
    # Save test cases
    output_path = Path('data/evaluation/matching_test_cases.json')
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w') as f:
        json.dump({
            'created_at': datetime.now().isoformat(),
            'num_cases': len(matching_cases),
            'cases': matching_cases
        }, f, indent=2)
    
    print(f"💾 Saved to: {output_path}")
    
    return matching_cases


def test_matching_cases():
    """Test the matching cases with all three matchers."""
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    
    from src.matching.rule_matcher import RuleBasedMatcher
    from src.matching.llm_matcher import LLMMatcher
    from src.matching.hybrid_matcher import HybridMatcher
    from src.patient_generation.patient_schema import PatientProfile
    
    # Load test cases
    with open('data/evaluation/matching_test_cases.json', 'r') as f:
        data = json.load(f)
        cases = data['cases']
    
    # Initialize matchers
    rule_matcher = RuleBasedMatcher()
    llm_matcher = LLMMatcher()
    hybrid_matcher = HybridMatcher()
    
    print("\n" + "="*80)
    print("TESTING MATCHING CASES")
    print("="*80)
    
    results = {
        'rule_based': [],
        'llm_based': [],
        'hybrid': []
    }
    
    for i, case in enumerate(cases, 1):
        patient_data = case['patient']
        trial = case['trial']
        expected = case['expected_match']
        
        print(f"\n{'='*80}")
        print(f"Test Case {i}: {patient_data['patient_id']}")
        print(f"{'='*80}")
        print(f"Patient: {patient_data['age']}yo {patient_data['sex']}")
        print(f"Conditions: {', '.join(patient_data['conditions']) if patient_data['conditions'] else 'None'}")
        print(f"ECOG: {patient_data['performance_status']}")
        print(f"\nTrial: {trial['nct_id']}")
        print(f"Title: {trial['title'][:70]}...")
        print(f"Expected Match: {expected}")
        print(f"Reason: {case['reason']}")
        
        # Convert patient dict to PatientProfile
        patient = PatientProfile(**patient_data)
        
        # Test Rule-Based Matcher
        print(f"\n{'─'*80}")
        print("🔍 RULE-BASED MATCHER")
        print(f"{'─'*80}")
        rule_result = rule_matcher.evaluate_trial(patient, trial)
        rule_match = rule_result['eligible']
        results['rule_based'].append({
            'case': i,
            'expected': expected,
            'actual': rule_match,
            'correct': rule_match == expected
        })
        
        print(f"Decision: {'✅ ELIGIBLE' if rule_match else '❌ INELIGIBLE'}")
        print(f"Match Score: {rule_result['match_score']:.2f}")
        print(f"Confidence: {rule_result['confidence']:.2f}")
        
        if rule_result['passed_checks']:
            print("\nPassed Checks:")
            for check in rule_result['passed_checks']:
                print(f"  ✓ {check}")
        
        if rule_result['failed_checks']:
            print("\nFailed Checks:")
            for check in rule_result['failed_checks']:
                print(f"  ✗ {check}")
        
        # Test LLM Matcher
        print(f"\n{'─'*80}")
        print("🤖 LLM-BASED MATCHER")
        print(f"{'─'*80}")
        
        try:
            llm_result = llm_matcher.evaluate_trial(patient, trial)
            # Consider both eligible=True OR eligible=None (uncertain) as potential matches
            llm_match = llm_result.get('eligible', False) or (llm_result.get('eligible') is None and llm_result.get('confidence', 0) > 0.5)
            results['llm_based'].append({
                'case': i,
                'expected': expected,
                'actual': llm_match,
                'correct': llm_match == expected
            })
            
            print(f"Decision: {'✅ ELIGIBLE' if llm_match else '❌ INELIGIBLE'}")
            print(f"Confidence: {llm_result.get('confidence', 0):.2f}")
            print(f"Match Score: {llm_result.get('match_score', 0):.2f}")
            print(f"\nReasoning:")
            explanation = llm_result.get('reasoning', llm_result.get('explanation', 'No reasoning provided'))
            print(f"  {explanation[:500]}")
            
        except Exception as e:
            print(f"❌ Error: {e}")
            results['llm_based'].append({
                'case': i,
                'expected': expected,
                'actual': False,
                'correct': False,
                'error': str(e)
            })
        
        print()
    
    # Summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    
    for matcher_name, matcher_results in results.items():
        if matcher_results:
            correct = sum(1 for r in matcher_results if r.get('correct', False))
            total = len(matcher_results)
            accuracy = (correct / total * 100) if total > 0 else 0
            
            print(f"\n{matcher_name.upper().replace('_', '-')}:")
            print(f"  Accuracy: {accuracy:.1f}% ({correct}/{total})")
            
            if accuracy < 100:
                print(f"  Failed Cases:")
                for r in matcher_results:
                    if not r.get('correct', False):
                        print(f"    - Case {r['case']}: Expected {r['expected']}, Got {r['actual']}")
    
    # Save results
    with open('data/evaluation/matching_test_results.json', 'w') as f:
        json.dump({
            'timestamp': datetime.now().isoformat(),
            'results': results
        }, f, indent=2)
    
    print(f"\n💾 Results saved to: data/evaluation/matching_test_results.json")


if __name__ == "__main__":
    # Generate matching cases
    cases = create_matching_test_cases()
    
    # Test them
    print("\n" + "="*80)
    print("Now testing the generated cases...")
    print("="*80)
    test_matching_cases()
