"""
Patient profile schema definition.
"""
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
import json


@dataclass
class PatientProfile:
    """Synthetic patient profile for clinical trial matching."""
    
    patient_id: str
    age: int
    sex: str  # 'MALE', 'FEMALE', 'OTHER'
    conditions: List[str]
    medications: List[str]
    allergies: List[str]
    lab_values: Dict[str, float]
    vital_signs: Dict[str, float]
    medical_history: str
    performance_status: Optional[int] = None  # ECOG 0-5
    smoking_status: Optional[str] = None
    pregnancy_status: Optional[bool] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)
    
    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), indent=2)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PatientProfile':
        """Create from dictionary."""
        return cls(**data)
    
    def matches_basic_eligibility(
        self,
        min_age: int,
        max_age: int,
        sex: str,
        required_conditions: List[str] = None
    ) -> bool:
        """
        Check if patient matches basic eligibility criteria.
        
        Args:
            min_age: Minimum age requirement
            max_age: Maximum age requirement
            sex: Required sex (MALE, FEMALE, ALL)
            required_conditions: List of required conditions
            
        Returns:
            True if patient matches basic criteria
        """
        # Check age
        if not (min_age <= self.age <= max_age):
            return False
        
        # Check sex
        if sex != 'ALL' and self.sex != sex:
            return False
        
        # Check required conditions
        if required_conditions:
            patient_conditions_lower = [c.lower() for c in self.conditions]
            for req_condition in required_conditions:
                if req_condition.lower() not in patient_conditions_lower:
                    return False
        
        return True
    
    def get_summary(self) -> str:
        """Get a human-readable summary of the patient."""
        summary = f"Patient {self.patient_id}\n"
        summary += f"Age: {self.age} | Sex: {self.sex}\n"
        summary += f"Conditions: {', '.join(self.conditions)}\n"
        summary += f"Medications: {', '.join(self.medications)}\n"
        
        if self.performance_status is not None:
            summary += f"ECOG Performance Status: {self.performance_status}\n"
        
        # Lab values
        if self.lab_values:
            summary += "Lab Values:\n"
            for test, value in self.lab_values.items():
                summary += f"  - {test}: {value}\n"
        
        return summary


# Common lab test reference ranges
LAB_REFERENCE_RANGES = {
    'hemoglobin': {
        'MALE': (13.5, 17.5),  # g/dL
        'FEMALE': (12.0, 15.5),
        'unit': 'g/dL'
    },
    'wbc': {  # White blood cell count
        'normal': (4.0, 11.0),  # K/uL
        'unit': 'K/uL'
    },
    'platelets': {
        'normal': (150, 400),  # K/uL
        'unit': 'K/uL'
    },
    'creatinine': {
        'MALE': (0.7, 1.3),  # mg/dL
        'FEMALE': (0.6, 1.1),
        'unit': 'mg/dL'
    },
    'glucose': {
        'fasting': (70, 100),  # mg/dL
        'normal': (70, 140),
        'unit': 'mg/dL'
    },
    'alt': {  # Liver enzyme
        'normal': (7, 56),  # U/L
        'unit': 'U/L'
    },
    'ast': {  # Liver enzyme
        'normal': (10, 40),  # U/L
        'unit': 'U/L'
    },
    'bilirubin': {
        'normal': (0.1, 1.2),  # mg/dL
        'unit': 'mg/dL'
    },
    'hba1c': {  # Diabetes marker
        'normal': (4.0, 5.6),  # %
        'prediabetic': (5.7, 6.4),
        'diabetic': (6.5, 14.0),
        'unit': '%'
    }
}

# Common vital signs reference ranges
VITAL_SIGNS_RANGES = {
    'systolic_bp': {
        'normal': (90, 120),  # mmHg
        'unit': 'mmHg'
    },
    'diastolic_bp': {
        'normal': (60, 80),  # mmHg
        'unit': 'mmHg'
    },
    'heart_rate': {
        'normal': (60, 100),  # bpm
        'unit': 'bpm'
    },
    'temperature': {
        'normal': (97.0, 99.0),  # Fahrenheit
        'unit': 'F'
    },
    'respiratory_rate': {
        'normal': (12, 20),  # breaths/min
        'unit': 'breaths/min'
    },
    'oxygen_saturation': {
        'normal': (95, 100),  # %
        'unit': '%'
    }
}

# Common medication categories
MEDICATION_CATEGORIES = {
    'diabetes': [
        'metformin', 'insulin', 'glipizide', 'sitagliptin',
        'empagliflozin', 'liraglutide'
    ],
    'hypertension': [
        'lisinopril', 'amlodipine', 'losartan', 'hydrochlorothiazide',
        'metoprolol', 'atenolol'
    ],
    'cardiovascular': [
        'aspirin', 'clopidogrel', 'atorvastatin', 'simvastatin',
        'warfarin', 'apixaban'
    ],
    'respiratory': [
        'albuterol', 'fluticasone', 'montelukast', 'budesonide',
        'tiotropium'
    ],
    'cancer': [
        'tamoxifen', 'letrozole', 'anastrozole', 'cisplatin',
        'carboplatin', 'paclitaxel', 'doxorubicin'
    ],
    'pain': [
        'ibuprofen', 'acetaminophen', 'naproxen', 'tramadol',
        'morphine', 'oxycodone'
    ]
}
