"""
Entity extraction from clinical trial text using NLP and LLMs.
"""
import re
import json
from typing import List, Dict, Any, Tuple
import spacy
from openai import OpenAI

from ..utils import setup_logger, OPENAI_API_KEY, LLM_MODEL, LLM_TEMPERATURE

logger = setup_logger(__name__)

# Initialize spaCy for NER
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    logger.warning("spaCy model not found. Run: python -m spacy download en_core_web_sm")
    nlp = None

# Initialize OpenAI client
client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None


class EntityExtractor:
    """Extract structured entities from clinical trial text."""
    
    def __init__(self):
        """Initialize the entity extractor."""
        self.nlp = nlp
        self.client = client
    
    def extract_conditions(self, text: str, existing_conditions: List[str] = None) -> List[str]:
        """
        Extract medical conditions from text.
        
        Args:
            text: Text containing condition mentions
            existing_conditions: Known conditions from structured data
            
        Returns:
            List of unique condition names
        """
        conditions = set()
        
        # Add existing conditions
        if existing_conditions:
            conditions.update([c.strip() for c in existing_conditions])
        
        # Use spaCy NER if available
        if self.nlp:
            doc = self.nlp(text.lower())
            for ent in doc.ents:
                if ent.label_ in ['DISEASE', 'CONDITION']:
                    conditions.add(ent.text.strip())
        
        # Pattern matching for common disease terms
        disease_patterns = [
            r'\b(cancer|carcinoma|tumor|malignancy)\b',
            r'\b(diabetes|diabetic)\b',
            r'\b(hypertension|hypertensive)\b',
            r'\b(asthma|copd|emphysema)\b',
            r'\b(heart disease|cardiovascular|coronary)\b',
            r'\b(stroke|cerebrovascular)\b',
        ]
        
        for pattern in disease_patterns:
            matches = re.finditer(pattern, text.lower())
            for match in matches:
                conditions.add(match.group(0))
        
        return list(conditions)
    
    def parse_eligibility_criteria(self, criteria_text: str) -> Dict[str, List[str]]:
        """
        Parse eligibility criteria into inclusion and exclusion lists.
        
        Args:
            criteria_text: Full eligibility criteria text
            
        Returns:
            Dictionary with 'inclusion' and 'exclusion' lists
        """
        # Split by common section headers
        inclusion_pattern = r'(?:inclusion criteria|eligible patients)[:\s]+(.*?)(?=exclusion criteria|$)'
        exclusion_pattern = r'(?:exclusion criteria)[:\s]+(.*?)$'
        
        inclusion_match = re.search(inclusion_pattern, criteria_text.lower(), re.DOTALL)
        exclusion_match = re.search(exclusion_pattern, criteria_text.lower(), re.DOTALL)
        
        inclusion_text = inclusion_match.group(1) if inclusion_match else ""
        exclusion_text = exclusion_match.group(1) if exclusion_match else ""
        
        # If no clear sections, try to split by "must not" or "cannot"
        if not inclusion_text and not exclusion_text:
            parts = re.split(r'\b(?:must not|cannot|should not|exclusion)\b', criteria_text, maxsplit=1)
            inclusion_text = parts[0] if len(parts) > 0 else criteria_text
            exclusion_text = parts[1] if len(parts) > 1 else ""
        
        # Split into individual criteria (by bullet points, numbers, or newlines)
        def split_criteria(text: str) -> List[str]:
            # Remove common prefixes
            text = re.sub(r'^\s*[-•*]\s*', '', text, flags=re.MULTILINE)
            text = re.sub(r'^\s*\d+[\.)]\s*', '', text, flags=re.MULTILINE)
            
            # Split by newlines or sentence boundaries
            criteria = [c.strip() for c in text.split('\n') if c.strip()]
            
            # If very few criteria, try splitting by periods
            if len(criteria) < 3:
                criteria = [c.strip() + '.' for c in text.split('.') if c.strip()]
            
            return [c for c in criteria if len(c) > 10]  # Filter very short items
        
        return {
            'inclusion': split_criteria(inclusion_text),
            'exclusion': split_criteria(exclusion_text)
        }
    
    def extract_age_range(self, min_age: str, max_age: str) -> Tuple[int, int]:
        """
        Extract numeric age range from age strings.
        
        Args:
            min_age: Minimum age string (e.g., "18 Years")
            max_age: Maximum age string (e.g., "65 Years")
            
        Returns:
            Tuple of (min_age_years, max_age_years)
        """
        def parse_age(age_str: str) -> int:
            if not age_str or age_str.lower() == 'n/a':
                return None
            
            # Extract number
            match = re.search(r'(\d+)', age_str)
            if not match:
                return None
            
            age_num = int(match.group(1))
            
            # Convert to years
            if 'month' in age_str.lower():
                age_num = age_num // 12
            elif 'day' in age_str.lower():
                age_num = age_num // 365
            
            return age_num
        
        min_years = parse_age(min_age) if min_age else 0
        max_years = parse_age(max_age) if max_age else 120
        
        return (min_years or 0, max_years or 120)
    
    def categorize_criterion(self, criterion_text: str) -> str:
        """
        Categorize an eligibility criterion.
        
        Args:
            criterion_text: Criterion text
            
        Returns:
            Category string
        """
        text_lower = criterion_text.lower()
        
        categories = {
            'age': ['age', 'years old', 'older than', 'younger than'],
            'condition': ['diagnosis', 'disease', 'condition', 'disorder'],
            'lab': ['laboratory', 'lab value', 'hemoglobin', 'creatinine', 'glucose', 'test'],
            'medication': ['treatment', 'therapy', 'medication', 'drug', 'chemotherapy'],
            'performance': ['performance status', 'ecog', 'karnofsky'],
            'pregnancy': ['pregnant', 'pregnancy', 'nursing', 'breastfeeding'],
            'organ_function': ['liver', 'kidney', 'renal', 'hepatic', 'cardiac'],
            'other': []
        }
        
        for category, keywords in categories.items():
            if any(keyword in text_lower for keyword in keywords):
                return category
        
        return 'other'
    
    def extract_structured_criterion_data(self, criterion_text: str, category: str) -> Dict[str, Any]:
        """
        Extract structured data from criterion text using LLM.
        
        Args:
            criterion_text: Criterion text
            category: Criterion category
            
        Returns:
            Dictionary with structured data
        """
        if not self.client:
            return {}
        
        try:
            prompt = f"""Extract structured information from this clinical trial eligibility criterion.

Criterion: {criterion_text}
Category: {category}

Extract the following if present:
- operator: comparison operator (e.g., ">", "<", ">=", "<=", "==", "between")
- value: numeric value or range
- unit: unit of measurement
- condition: medical condition mentioned
- test_name: name of lab test or assessment

Return as JSON only, no explanation."""

            response = client.chat.completions.create(
                model=LLM_MODEL,
                messages=[
                    {"role": "system", "content": "You are a medical information extraction expert. Return only valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0,
                max_tokens=500
            )
            
            result_text = response.choices[0].message.content.strip()
            
            # Try to parse JSON
            # Remove markdown code blocks if present
            result_text = re.sub(r'```json\s*|\s*```', '', result_text)
            
            return json.loads(result_text)
        
        except Exception as e:
            logger.debug(f"Error extracting structured data: {e}")
            return {}
    
    def extract_all_entities(self, trial_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract all entities from a trial.
        
        Args:
            trial_data: Parsed trial data
            
        Returns:
            Dictionary with extracted entities
        """
        # Extract conditions
        conditions = self.extract_conditions(
            trial_data.get('brief_summary', '') + ' ' + trial_data.get('detailed_description', ''),
            trial_data.get('conditions', [])
        )
        
        # Parse eligibility criteria
        eligibility_text = trial_data.get('eligibility_criteria', '')
        parsed_criteria = self.parse_eligibility_criteria(eligibility_text)
        
        # Create criterion objects
        criteria = []
        for idx, text in enumerate(parsed_criteria['inclusion']):
            category = self.categorize_criterion(text)
            criteria.append({
                'criterion_id': f"{trial_data['nct_id']}_inc_{idx}",
                'type': 'inclusion',
                'text': text,
                'category': category,
                'structured_data': {}  # Can be enhanced with LLM extraction
            })
        
        for idx, text in enumerate(parsed_criteria['exclusion']):
            category = self.categorize_criterion(text)
            criteria.append({
                'criterion_id': f"{trial_data['nct_id']}_exc_{idx}",
                'type': 'exclusion',
                'text': text,
                'category': category,
                'structured_data': {}
            })
        
        # Extract age range
        min_age, max_age = self.extract_age_range(
            trial_data.get('min_age', ''),
            trial_data.get('max_age', '')
        )
        
        return {
            'conditions': conditions,
            'interventions': trial_data.get('interventions', []),
            'criteria': criteria,
            'locations': trial_data.get('locations', []),
            'age_range': (min_age, max_age)
        }
