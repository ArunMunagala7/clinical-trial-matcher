"""
Generate synthetic patient profiles using LLMs.
"""
import random
import json
from typing import List, Dict, Any
from pathlib import Path
from tqdm import tqdm
from openai import OpenAI

from .patient_schema import (
    PatientProfile,
    LAB_REFERENCE_RANGES,
    VITAL_SIGNS_RANGES,
    MEDICATION_CATEGORIES
)
from ..utils import (
    setup_logger,
    OPENAI_API_KEY,
    LLM_MODEL,
    LLM_TEMPERATURE,
    PATIENTS_DIR,
    RAW_DATA_DIR,
    CONFIG
)

logger = setup_logger(__name__)

# Initialize OpenAI client
client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None


class PatientGenerator:
    """Generate realistic synthetic patient profiles."""
    
    def __init__(self, conditions_pool: List[str] = None):
        """
        Initialize patient generator.
        
        Args:
            conditions_pool: Pool of medical conditions to use
        """
        self.client = client
        self.conditions_pool = conditions_pool or []
        random.seed(42)  # For reproducibility
    
    def generate_demographics(self) -> Dict[str, Any]:
        """Generate basic demographics."""
        age = random.randint(18, 85)
        sex = random.choice(['MALE', 'FEMALE'])
        
        return {
            'age': age,
            'sex': sex,
            'smoking_status': random.choice(['never', 'former', 'current', None]),
            'pregnancy_status': (random.random() < 0.05) if sex == 'FEMALE' and age < 50 else False
        }
    
    def generate_lab_values(self, sex: str, has_diabetes: bool = False, has_kidney_disease: bool = False) -> Dict[str, float]:
        """
        Generate realistic lab values.
        
        Args:
            sex: Patient sex
            has_diabetes: Whether patient has diabetes
            has_kidney_disease: Whether patient has kidney disease
            
        Returns:
            Dictionary of lab test results
        """
        lab_values = {}
        
        # Hemoglobin
        hgb_range = LAB_REFERENCE_RANGES['hemoglobin'][sex]
        lab_values['hemoglobin'] = round(random.uniform(*hgb_range) + random.uniform(-1, 1), 1)
        
        # WBC
        wbc_range = LAB_REFERENCE_RANGES['wbc']['normal']
        lab_values['wbc'] = round(random.uniform(*wbc_range) + random.uniform(-1, 2), 1)
        
        # Platelets
        plt_range = LAB_REFERENCE_RANGES['platelets']['normal']
        lab_values['platelets'] = int(random.uniform(*plt_range) + random.uniform(-20, 20))
        
        # Creatinine (higher if kidney disease)
        creat_range = LAB_REFERENCE_RANGES['creatinine'][sex]
        if has_kidney_disease:
            lab_values['creatinine'] = round(random.uniform(creat_range[1], creat_range[1] * 2), 2)
        else:
            lab_values['creatinine'] = round(random.uniform(*creat_range), 2)
        
        # Glucose and HbA1c (higher if diabetes)
        if has_diabetes:
            lab_values['glucose'] = int(random.uniform(140, 250))
            lab_values['hba1c'] = round(random.uniform(6.5, 9.0), 1)
        else:
            glucose_range = LAB_REFERENCE_RANGES['glucose']['normal']
            lab_values['glucose'] = int(random.uniform(*glucose_range))
            hba1c_range = LAB_REFERENCE_RANGES['hba1c']['normal']
            lab_values['hba1c'] = round(random.uniform(*hba1c_range), 1)
        
        # Liver enzymes
        alt_range = LAB_REFERENCE_RANGES['alt']['normal']
        lab_values['alt'] = int(random.uniform(*alt_range) + random.uniform(-5, 10))
        
        ast_range = LAB_REFERENCE_RANGES['ast']['normal']
        lab_values['ast'] = int(random.uniform(*ast_range) + random.uniform(-5, 10))
        
        return lab_values
    
    def generate_vital_signs(self, has_hypertension: bool = False) -> Dict[str, float]:
        """
        Generate vital signs.
        
        Args:
            has_hypertension: Whether patient has hypertension
            
        Returns:
            Dictionary of vital signs
        """
        vital_signs = {}
        
        # Blood pressure
        if has_hypertension:
            vital_signs['systolic_bp'] = int(random.uniform(130, 160))
            vital_signs['diastolic_bp'] = int(random.uniform(85, 100))
        else:
            systolic_range = VITAL_SIGNS_RANGES['systolic_bp']['normal']
            vital_signs['systolic_bp'] = int(random.uniform(*systolic_range))
            diastolic_range = VITAL_SIGNS_RANGES['diastolic_bp']['normal']
            vital_signs['diastolic_bp'] = int(random.uniform(*diastolic_range))
        
        # Heart rate
        hr_range = VITAL_SIGNS_RANGES['heart_rate']['normal']
        vital_signs['heart_rate'] = int(random.uniform(*hr_range))
        
        # Temperature
        temp_range = VITAL_SIGNS_RANGES['temperature']['normal']
        vital_signs['temperature'] = round(random.uniform(*temp_range), 1)
        
        # Respiratory rate
        rr_range = VITAL_SIGNS_RANGES['respiratory_rate']['normal']
        vital_signs['respiratory_rate'] = int(random.uniform(*rr_range))
        
        # Oxygen saturation
        o2_range = VITAL_SIGNS_RANGES['oxygen_saturation']['normal']
        vital_signs['oxygen_saturation'] = int(random.uniform(*o2_range))
        
        return vital_signs
    
    def select_conditions(self, num_conditions: int = None) -> List[str]:
        """
        Select conditions for a patient.
        
        Args:
            num_conditions: Number of conditions (random if None)
            
        Returns:
            List of condition names
        """
        if not self.conditions_pool:
            # Default conditions if no pool provided
            common_conditions = [
                'Type 2 Diabetes', 'Hypertension', 'Asthma', 'COPD',
                'Coronary Artery Disease', 'Breast Cancer', 'Lung Cancer',
                'Colorectal Cancer', 'Chronic Kidney Disease', 'Heart Failure',
                'Atrial Fibrillation', 'Osteoarthritis', 'Depression', 'Anxiety'
            ]
            pool = common_conditions
        else:
            pool = self.conditions_pool
        
        if num_conditions is None:
            num_conditions = random.choices([1, 2, 3, 4], weights=[0.4, 0.35, 0.2, 0.05])[0]
        
        num_conditions = min(num_conditions, len(pool))
        return random.sample(pool, num_conditions)
    
    def select_medications(self, conditions: List[str]) -> List[str]:
        """
        Select medications based on conditions.
        
        Args:
            conditions: List of patient conditions
            
        Returns:
            List of medications
        """
        medications = []
        conditions_lower = [c.lower() for c in conditions]
        
        # Map conditions to medication categories
        for condition in conditions_lower:
            if 'diabetes' in condition:
                medications.extend(random.sample(MEDICATION_CATEGORIES['diabetes'], 
                                                random.randint(1, 2)))
            if 'hypertension' in condition or 'blood pressure' in condition:
                medications.extend(random.sample(MEDICATION_CATEGORIES['hypertension'],
                                                random.randint(1, 2)))
            if 'heart' in condition or 'cardiac' in condition or 'cardiovascular' in condition:
                medications.extend(random.sample(MEDICATION_CATEGORIES['cardiovascular'],
                                                random.randint(1, 2)))
            if 'asthma' in condition or 'copd' in condition or 'respiratory' in condition:
                medications.extend(random.sample(MEDICATION_CATEGORIES['respiratory'],
                                                random.randint(1, 2)))
            if 'cancer' in condition:
                medications.extend(random.sample(MEDICATION_CATEGORIES['cancer'],
                                                random.randint(1, 2)))
        
        # Remove duplicates
        medications = list(set(medications))
        
        # Add some common medications
        if random.random() < 0.3:
            medications.extend(random.sample(MEDICATION_CATEGORIES['pain'], 1))
        
        return medications[:8]  # Limit to reasonable number
    
    def generate_medical_history_llm(self, demographics: Dict, conditions: List[str], medications: List[str]) -> str:
        """
        Generate medical history using LLM.
        
        Args:
            demographics: Patient demographics
            conditions: List of conditions
            medications: List of medications
            
        Returns:
            Medical history text
        """
        if not self.client:
            # Fallback to simple template
            return f"Patient is a {demographics['age']}-year-old {demographics['sex']} with {', '.join(conditions)}. Currently taking {', '.join(medications)}."
        
        try:
            prompt = f"""Generate a brief medical history (2-3 sentences) for a synthetic patient profile with the following information:

Age: {demographics['age']}
Sex: {demographics['sex']}
Conditions: {', '.join(conditions)}
Current Medications: {', '.join(medications) if medications else 'None'}

Keep it realistic and clinical. Focus on diagnosis dates, disease progression, and current management."""

            response = client.chat.completions.create(
                model=LLM_MODEL,
                messages=[
                    {"role": "system", "content": "You are a medical records assistant. Generate concise, realistic patient histories."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=200
            )
            
            return response.choices[0].message.content.strip()
        
        except Exception as e:
            logger.debug(f"Error generating medical history with LLM: {e}")
            return f"Patient is a {demographics['age']}-year-old {demographics['sex']} with {', '.join(conditions)}."
    
    def generate_patient(self, patient_id: str, num_conditions: int = None) -> PatientProfile:
        """
        Generate a complete synthetic patient profile.
        
        Args:
            patient_id: Unique patient identifier
            num_conditions: Number of conditions (random if None)
            
        Returns:
            PatientProfile object
        """
        # Demographics
        demographics = self.generate_demographics()
        
        # Conditions
        conditions = self.select_conditions(num_conditions)
        
        # Check for specific conditions
        has_diabetes = any('diabetes' in c.lower() for c in conditions)
        has_kidney = any('kidney' in c.lower() or 'renal' in c.lower() for c in conditions)
        has_hypertension = any('hypertension' in c.lower() for c in conditions)
        
        # Medications
        medications = self.select_medications(conditions)
        
        # Lab values
        lab_values = self.generate_lab_values(demographics['sex'], has_diabetes, has_kidney)
        
        # Vital signs
        vital_signs = self.generate_vital_signs(has_hypertension)
        
        # Performance status (ECOG 0-5)
        performance_status = random.choices([0, 1, 2, 3], weights=[0.4, 0.35, 0.2, 0.05])[0]
        
        # Allergies
        common_allergies = ['penicillin', 'sulfa drugs', 'aspirin', 'iodine', 'latex']
        num_allergies = random.choices([0, 1, 2], weights=[0.7, 0.2, 0.1])[0]
        allergies = random.sample(common_allergies, num_allergies) if num_allergies > 0 else []
        
        # Medical history
        medical_history = self.generate_medical_history_llm(demographics, conditions, medications)
        
        return PatientProfile(
            patient_id=patient_id,
            age=demographics['age'],
            sex=demographics['sex'],
            conditions=conditions,
            medications=medications,
            allergies=allergies,
            lab_values=lab_values,
            vital_signs=vital_signs,
            medical_history=medical_history,
            performance_status=performance_status,
            smoking_status=demographics['smoking_status'],
            pregnancy_status=demographics['pregnancy_status']
        )
    
    def generate_patients(self, num_patients: int) -> List[PatientProfile]:
        """
        Generate multiple patient profiles.
        
        Args:
            num_patients: Number of patients to generate
            
        Returns:
            List of PatientProfile objects
        """
        logger.info(f"Generating {num_patients} synthetic patients...")
        
        patients = []
        for i in tqdm(range(num_patients), desc="Generating patients"):
            patient_id = f"PAT_{i+1:05d}"
            patient = self.generate_patient(patient_id)
            patients.append(patient)
        
        logger.info(f"Generated {len(patients)} patients")
        return patients


def load_conditions_from_trials() -> List[str]:
    """Load unique conditions from trial data."""
    trials_file = RAW_DATA_DIR / "trials_parsed.json"
    
    if not trials_file.exists():
        logger.warning(f"Trials file not found: {trials_file}")
        return []
    
    with open(trials_file, 'r') as f:
        trials = json.load(f)
    
    # Extract all unique conditions
    conditions = set()
    for trial in trials:
        for condition in trial.get('conditions', []):
            if condition:
                conditions.add(condition)
    
    logger.info(f"Loaded {len(conditions)} unique conditions from trials")
    return list(conditions)


def save_patients(patients: List[PatientProfile], filename: str = "patients.json"):
    """
    Save patients to JSON file.
    
    Args:
        patients: List of PatientProfile objects
        filename: Output filename
    """
    output_path = PATIENTS_DIR / filename
    
    patients_data = [p.to_dict() for p in patients]
    
    with open(output_path, 'w') as f:
        json.dump(patients_data, f, indent=2)
    
    logger.info(f"Saved {len(patients)} patients to {output_path}")


def load_patients(filename: str = "patients.json") -> List[PatientProfile]:
    """
    Load patients from JSON file.
    
    Args:
        filename: Input filename
        
    Returns:
        List of PatientProfile objects
    """
    input_path = PATIENTS_DIR / filename
    
    if not input_path.exists():
        logger.error(f"File not found: {input_path}")
        return []
    
    with open(input_path, 'r') as f:
        patients_data = json.load(f)
    
    patients = [PatientProfile.from_dict(p) for p in patients_data]
    logger.info(f"Loaded {len(patients)} patients from {input_path}")
    return patients


def main():
    """Main function to generate synthetic patients."""
    logger.info("Starting patient generation")
    
    # Load conditions from trials
    conditions_pool = load_conditions_from_trials()
    
    # Get number of patients from config
    num_patients = CONFIG['evaluation']['num_patients']
    
    # Initialize generator
    generator = PatientGenerator(conditions_pool=conditions_pool)
    
    # Generate patients
    patients = generator.generate_patients(num_patients)
    
    # Save patients
    save_patients(patients)
    
    # Print summary
    print(f"\n{'='*60}")
    print(f"Patient Generation Summary")
    print(f"{'='*60}")
    print(f"Total patients generated: {len(patients)}")
    print(f"Condition pool size: {len(conditions_pool)}")
    print(f"Output location: {PATIENTS_DIR}")
    print(f"\nSample Patient:")
    print(f"{'-'*60}")
    print(patients[0].get_summary())
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
