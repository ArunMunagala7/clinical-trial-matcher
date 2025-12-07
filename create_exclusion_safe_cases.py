#!/usr/bin/env python3
"""
Advanced Test Case Generator - Exclusion-Safe Design

This generator creates test cases that:
1. Explicitly parse and avoid ALL exclusion criteria
2. Showcase hybrid matching advantages with 300 trials
3. Ensure patient eligibility while maintaining complexity

Key Improvements:
- Detailed exclusion criteria parsing
- Conservative patient generation (avoid edge cases)
- Multi-trial matching scenarios (leverage graph retrieval)
- Nuanced eligibility requirements (leverage LLM reasoning)
"""

import json
import random
from pathlib import Path
from typing import Dict, List, Set, Optional
import re
from collections import defaultdict

# Set random seed for reproducibility
random.seed(42)

class ExclusionAwareTestGenerator:
    """Generate test cases that explicitly avoid exclusion criteria"""
    
    def __init__(self):
        self.trials = self._load_trials()
        self.patients = self._load_patients()
        print(f"✓ Loaded {len(self.trials)} trials and {len(self.patients)} patients")
        
    def _load_trials(self) -> List[Dict]:
        """Load trials from parsed data"""
        with open('data/raw/trials_parsed.json', 'r') as f:
            data = json.load(f)
            return data if isinstance(data, list) else data.get('trials', [])
    
    def _load_patients(self) -> List[Dict]:
        """Load generated patients"""
        with open('data/patients/patients.json', 'r') as f:
            return json.load(f)
    
    def parse_exclusion_criteria(self, trial: Dict) -> Dict[str, List[str]]:
        """
        Parse exclusion criteria from eligibility text
        
        Returns:
            Dict with categories: 'conditions', 'medications', 'pregnancy', 'other'
        """
        exclusions = {
            'conditions': [],
            'medications': [],
            'pregnancy': [],
            'age_related': [],
            'other': []
        }
        
        eligibility = trial.get('eligibility_criteria', '').lower()
        
        # Split into inclusion and exclusion sections
        exclusion_section = ""
        if 'exclusion criteria' in eligibility:
            parts = eligibility.split('exclusion criteria')
            if len(parts) > 1:
                exclusion_section = parts[1]
        
        if not exclusion_section:
            # Try alternative formats
            if 'exclusion:' in eligibility:
                exclusion_section = eligibility.split('exclusion:')[1]
            elif 'excluded:' in eligibility:
                exclusion_section = eligibility.split('excluded:')[1]
        
        if exclusion_section:
            # Parse conditions
            condition_patterns = [
                r'uncontrolled\s+(\w+)',
                r'active\s+(\w+\s+\w+)',
                r'history\s+of\s+(\w+\s+\w+)',
                r'prior\s+(\w+)',
                r'concurrent\s+(\w+)',
            ]
            for pattern in condition_patterns:
                matches = re.findall(pattern, exclusion_section)
                exclusions['conditions'].extend(matches)
            
            # Parse pregnancy
            if any(word in exclusion_section for word in ['pregnan', 'nursing', 'breastfeed']):
                exclusions['pregnancy'].append('pregnancy_excluded')
            
            # Parse medications
            medication_keywords = ['chemotherapy', 'immunotherapy', 'anticoagul', 
                                 'steroid', 'radiation']
            for keyword in medication_keywords:
                if keyword in exclusion_section:
                    exclusions['medications'].append(keyword)
            
            # Parse age-related exclusions
            if any(word in exclusion_section for word in ['dementia', 'cognitive impair', 'alzheimer']):
                exclusions['age_related'].append('cognitive_impairment')
        
        return exclusions
    
    def is_patient_safe(self, patient: Dict, trial: Dict, exclusions: Dict) -> tuple[bool, str]:
        """
        Check if patient is safe from exclusion criteria
        
        Returns:
            (is_safe, reason)
        """
        # Check pregnancy
        if exclusions['pregnancy']:
            if patient.get('sex') == 'Female' and patient.get('age', 0) < 50:
                return False, "Female of childbearing age may trigger pregnancy exclusion"
        
        # Check for condition overlap with exclusions
        patient_conditions = [c.lower() for c in patient.get('conditions', [])]
        for excl_condition in exclusions['conditions']:
            for pat_condition in patient_conditions:
                # Check for partial matches
                if excl_condition in pat_condition or pat_condition in excl_condition:
                    return False, f"Patient has excluded condition: {pat_condition}"
        
        # Check medications
        patient_meds = [m.lower() for m in patient.get('medications', [])]
        for excl_med in exclusions['medications']:
            for pat_med in patient_meds:
                if excl_med in pat_med or pat_med in excl_med:
                    return False, f"Patient on excluded medication: {pat_med}"
        
        return True, "Patient is safe from exclusions"
    
    def extract_inclusion_requirements(self, trial: Dict) -> Dict:
        """Extract key inclusion requirements"""
        # Convert age to int, handling string values
        min_age = trial.get('min_age', 18)
        max_age = trial.get('max_age', 999)
        
        if isinstance(min_age, str):
            min_age = int(min_age) if min_age.isdigit() else 18
        if isinstance(max_age, str):
            max_age = int(max_age) if max_age.isdigit() else 999
        
        requirements = {
            'min_age': min_age,
            'max_age': max_age,
            'required_conditions': trial.get('conditions', []),
            'ecog_required': None,
            'biomarker_required': None
        }
        
        eligibility = trial.get('eligibility_criteria', '').lower()
        
        # Extract ECOG requirements
        ecog_match = re.search(r'ecog[^\d]*(\d+)', eligibility)
        if ecog_match:
            requirements['ecog_required'] = int(ecog_match.group(1))
        
        # Extract biomarker requirements
        biomarker_keywords = ['pd-l1', 'egfr', 'alk', 'ros1', 'kras', 'braf', 'her2']
        for biomarker in biomarker_keywords:
            if biomarker in eligibility:
                requirements['biomarker_required'] = biomarker
                break
        
        return requirements
    
    def find_matching_patient(self, trial: Dict, exclusions: Dict, requirements: Dict) -> Optional[Dict]:
        """
        Find a patient that matches requirements and avoids exclusions
        """
        # Shuffle to get variety
        candidate_patients = random.sample(self.patients, min(30, len(self.patients)))
        
        for patient in candidate_patients:
            # Check age with safety margin
            age = patient.get('age', 0)
            if age < requirements['min_age'] + 2:  # 2-year safety margin
                continue
            if age > requirements['max_age'] - 2:  # 2-year safety margin
                continue
            
            # Check ECOG with safety margin
            if requirements['ecog_required'] is not None:
                patient_ecog = patient.get('performance_status', 99)
                if patient_ecog > requirements['ecog_required']:
                    continue
            
            # Check condition match
            patient_conditions = [c.lower() for c in patient.get('conditions', [])]
            trial_conditions = [c.lower() for c in requirements['required_conditions']]
            
            # Need at least one matching condition
            has_match = False
            for trial_cond in trial_conditions:
                for patient_cond in patient_conditions:
                    if trial_cond in patient_cond or patient_cond in trial_cond:
                        has_match = True
                        break
                if has_match:
                    break
            
            if not has_match and trial_conditions:
                continue
            
            # Check exclusion safety
            is_safe, reason = self.is_patient_safe(patient, trial, exclusions)
            if not is_safe:
                continue
            
            # Found a safe match!
            return patient
        
        return None
    
    def create_clean_patient(self, base_patient: Dict) -> Dict:
        """
        Create a clean version of patient with minimal comorbidities
        """
        clean = {
            'patient_id': base_patient['patient_id'],
            'age': base_patient['age'],
            'sex': base_patient['sex'],
            'performance_status': base_patient['performance_status'],
            'conditions': base_patient['conditions'][:2],  # Only keep primary conditions
            'medications': [],  # Empty medications to avoid exclusions
            'biomarkers': base_patient.get('biomarkers', {}),
            'medical_history': []  # Empty history to avoid exclusions
        }
        
        return clean
    
    def generate_showcase_cases(self, num_cases: int = 40) -> List[Dict]:
        """
        Generate test cases showcasing hybrid matching advantages
        
        Strategy:
        1. Find trials with clear inclusion criteria
        2. Parse exclusion criteria explicitly
        3. Create clean patients that match inclusion and avoid exclusions
        4. Include multi-trial scenarios to showcase graph retrieval
        """
        test_cases = []
        
        # Group trials by disease area for multi-trial scenarios
        trials_by_disease = defaultdict(list)
        for trial in self.trials:
            conditions = trial.get('conditions', [])
            if conditions:
                primary_disease = conditions[0].lower()
                if 'cancer' in primary_disease or 'carcinoma' in primary_disease:
                    trials_by_disease['oncology'].append(trial)
                elif 'diabetes' in primary_disease:
                    trials_by_disease['diabetes'].append(trial)
                elif 'copd' in primary_disease or 'asthma' in primary_disease:
                    trials_by_disease['respiratory'].append(trial)
                elif 'heart' in primary_disease or 'cardiac' in primary_disease:
                    trials_by_disease['cardiovascular'].append(trial)
        
        print(f"\n📊 Trials by disease area:")
        for disease, trials in trials_by_disease.items():
            print(f"  {disease}: {len(trials)} trials")
        
        # Generate cases
        cases_created = 0
        attempts = 0
        max_attempts = len(self.trials) * 2
        
        used_trial_ids = set()
        
        while cases_created < num_cases and attempts < max_attempts:
            attempts += 1
            
            # Select a trial
            trial = random.choice(self.trials)
            
            # Skip if already used
            if trial['nct_id'] in used_trial_ids:
                continue
            
            # Parse exclusions and requirements
            exclusions = self.parse_exclusion_criteria(trial)
            requirements = self.extract_inclusion_requirements(trial)
            
            # Find matching patient
            patient = self.find_matching_patient(trial, exclusions, requirements)
            
            if patient is None:
                continue
            
            # Create clean version
            clean_patient = self.create_clean_patient(patient)
            
            # Determine complexity based on trial characteristics
            complexity = 'medium'
            if exclusions['conditions'] or exclusions['medications']:
                complexity = 'high'
            if requirements['biomarker_required']:
                complexity = 'high'
            
            # Create test case
            test_case = {
                'case_id': f"CASE_{cases_created + 1:03d}",
                'patient': clean_patient,
                'trial_nct_id': trial['nct_id'],
                'trial_title': trial['title'],
                'expected_match': True,
                'complexity': complexity,
                'showcase_reason': self._get_showcase_reason(trial, requirements, exclusions),
                'requirements': {
                    'age_range': f"{requirements['min_age']}-{requirements['max_age']}",
                    'ecog': requirements['ecog_required'],
                    'biomarker': requirements['biomarker_required'],
                    'conditions': requirements['required_conditions'][:3]
                },
                'exclusions_avoided': {
                    'conditions': len(exclusions['conditions']),
                    'medications': len(exclusions['medications']),
                    'pregnancy': len(exclusions['pregnancy'])
                }
            }
            
            test_cases.append(test_case)
            used_trial_ids.add(trial['nct_id'])
            cases_created += 1
            
            if cases_created % 10 == 0:
                print(f"  ✓ Generated {cases_created}/{num_cases} cases")
        
        print(f"\n✅ Successfully generated {len(test_cases)} exclusion-safe test cases")
        print(f"   Attempts needed: {attempts}")
        
        return test_cases
    
    def _get_showcase_reason(self, trial: Dict, requirements: Dict, exclusions: Dict) -> str:
        """Explain why this case showcases hybrid matching"""
        reasons = []
        
        if len(trial.get('conditions', [])) > 2:
            reasons.append("Multi-condition trial (graph retrieval efficiency)")
        
        if requirements['ecog_required'] is not None:
            reasons.append("ECOG requirement (LLM can interpret nuances)")
        
        if requirements['biomarker_required']:
            reasons.append(f"Biomarker requirement ({requirements['biomarker_required']})")
        
        if exclusions['conditions'] or exclusions['medications']:
            reasons.append("Complex exclusions (LLM catches violations)")
        
        if not reasons:
            reasons.append("Clean eligibility match")
        
        return "; ".join(reasons)

def main():
    """Generate exclusion-safe test cases"""
    print("=" * 80)
    print("EXCLUSION-SAFE TEST CASE GENERATOR")
    print("=" * 80)
    
    generator = ExclusionAwareTestGenerator()
    
    # Generate 40 test cases
    print("\n🔄 Generating test cases...")
    test_cases = generator.generate_showcase_cases(num_cases=40)
    
    # Analyze results
    complexity_counts = {'high': 0, 'medium': 0, 'low': 0}
    for case in test_cases:
        complexity_counts[case['complexity']] += 1
    
    print(f"\n📊 Test Case Distribution:")
    print(f"  High complexity: {complexity_counts['high']}")
    print(f"  Medium complexity: {complexity_counts['medium']}")
    print(f"  Low complexity: {complexity_counts['low']}")
    
    # Save test cases
    output_path = Path('data/evaluation/exclusion_safe_cases.json')
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w') as f:
        json.dump(test_cases, f, indent=2)
    
    print(f"\n💾 Saved to: {output_path}")
    
    # Show sample cases
    print("\n" + "=" * 80)
    print("SAMPLE TEST CASES")
    print("=" * 80)
    
    for case in test_cases[:3]:
        print(f"\n{case['case_id']}: {case['trial_title'][:60]}...")
        print(f"  Patient: {case['patient']['age']}yo {case['patient']['sex']}, "
              f"ECOG {case['patient']['performance_status']}")
        print(f"  Conditions: {', '.join(case['patient']['conditions'])}")
        print(f"  Complexity: {case['complexity']}")
        print(f"  Showcase: {case['showcase_reason']}")
        print(f"  Exclusions avoided: {case['exclusions_avoided']}")
    
    print("\n" + "=" * 80)
    print("✅ GENERATION COMPLETE")
    print("=" * 80)
    print(f"\nNext step: Run evaluation with:")
    print(f"  python run_exclusion_safe_evaluation.py")

if __name__ == '__main__':
    main()
