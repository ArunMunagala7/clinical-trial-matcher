"""
ClinicalTrials.gov API client for fetching trial data.
"""
import requests
import json
import time
from typing import List, Dict, Any, Optional
from pathlib import Path
from tqdm import tqdm

from ..utils import setup_logger, RAW_DATA_DIR, MAX_TRIALS, DISEASE_AREAS

logger = setup_logger(__name__)


class ClinicalTrialsAPI:
    """Client for ClinicalTrials.gov API v2."""
    
    BASE_URL = "https://clinicaltrials.gov/api/v2/studies"
    
    def __init__(self):
        """Initialize the API client."""
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Clinical-Trial-Matcher/1.0'
        })
    
    def search_studies(
        self,
        condition: str,
        max_results: int = 100,
        status: List[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for clinical trials by condition.
        
        Args:
            condition: Disease or condition to search for
            max_results: Maximum number of results to return
            status: List of study statuses (e.g., ['RECRUITING', 'ACTIVE_NOT_RECRUITING'])
            
        Returns:
            List of study records
        """
        if status is None:
            status = ['RECRUITING', 'ACTIVE_NOT_RECRUITING', 'ENROLLING_BY_INVITATION']
        
        all_studies = []
        page_token = None
        
        logger.info(f"Searching for trials related to: {condition}")
        
        while len(all_studies) < max_results:
            params = {
                'query.cond': condition,
                'filter.overallStatus': ','.join(status),
                'pageSize': min(100, max_results - len(all_studies)),
                'format': 'json'
            }
            
            if page_token:
                params['pageToken'] = page_token
            
            try:
                response = self.session.get(self.BASE_URL, params=params, timeout=30)
                response.raise_for_status()
                data = response.json()
                
                studies = data.get('studies', [])
                all_studies.extend(studies)
                
                # Check if there are more pages
                next_page_token = data.get('nextPageToken')
                if not next_page_token or not studies:
                    break
                
                page_token = next_page_token
                time.sleep(0.5)  # Rate limiting
                
            except requests.exceptions.RequestException as e:
                logger.error(f"Error fetching data for {condition}: {e}")
                break
        
        logger.info(f"Found {len(all_studies)} trials for {condition}")
        return all_studies[:max_results]
    
    def get_study_details(self, nct_id: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed information for a specific study.
        
        Args:
            nct_id: NCT identifier (e.g., 'NCT12345678')
            
        Returns:
            Study details dictionary or None if not found
        """
        url = f"{self.BASE_URL}/{nct_id}"
        params = {'format': 'json'}
        
        try:
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching details for {nct_id}: {e}")
            return None
    
    def fetch_trials_by_diseases(
        self,
        disease_areas: List[str],
        trials_per_disease: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Fetch trials across multiple disease areas.
        
        Args:
            disease_areas: List of disease/condition names
            trials_per_disease: Number of trials to fetch per disease
            
        Returns:
            Combined list of unique trials
        """
        all_trials = []
        seen_nct_ids = set()
        
        for disease in tqdm(disease_areas, desc="Fetching trials by disease"):
            trials = self.search_studies(disease, max_results=trials_per_disease)
            
            for trial in trials:
                # Extract NCT ID
                nct_id = trial.get('protocolSection', {}).get('identificationModule', {}).get('nctId')
                
                if nct_id and nct_id not in seen_nct_ids:
                    all_trials.append(trial)
                    seen_nct_ids.add(nct_id)
            
            time.sleep(1)  # Be nice to the API
        
        logger.info(f"Fetched {len(all_trials)} unique trials across {len(disease_areas)} disease areas")
        return all_trials


def parse_trial_data(trial: Dict[str, Any]) -> Dict[str, Any]:
    """
    Parse and extract relevant information from trial JSON.
    
    Args:
        trial: Raw trial data from API
        
    Returns:
        Parsed trial information
    """
    protocol = trial.get('protocolSection', {})
    
    # Identification
    id_module = protocol.get('identificationModule', {})
    nct_id = id_module.get('nctId', '')
    title = id_module.get('officialTitle') or id_module.get('briefTitle', '')
    
    # Status
    status_module = protocol.get('statusModule', {})
    overall_status = status_module.get('overallStatus', '')
    
    # Conditions
    conditions_module = protocol.get('conditionsModule', {})
    conditions = conditions_module.get('conditions', [])
    
    # Eligibility
    eligibility_module = protocol.get('eligibilityModule', {})
    eligibility_criteria = eligibility_module.get('eligibilityCriteria', '')
    min_age = eligibility_module.get('minimumAge', '')
    max_age = eligibility_module.get('maximumAge', '')
    sex = eligibility_module.get('sex', 'ALL')
    healthy_volunteers = eligibility_module.get('healthyVolunteers', False)
    
    # Interventions
    arms_module = protocol.get('armsInterventionsModule', {})
    interventions = arms_module.get('interventions', [])
    intervention_list = [
        {
            'type': inv.get('type', ''),
            'name': inv.get('name', ''),
            'description': inv.get('description', '')
        }
        for inv in interventions
    ]
    
    # Description
    description_module = protocol.get('descriptionModule', {})
    brief_summary = description_module.get('briefSummary', '')
    detailed_description = description_module.get('detailedDescription', '')
    
    # Locations
    locations_module = protocol.get('contactsLocationsModule', {})
    locations = locations_module.get('locations', [])
    location_list = [
        {
            'facility': loc.get('facility', ''),
            'city': loc.get('city', ''),
            'state': loc.get('state', ''),
            'country': loc.get('country', '')
        }
        for loc in locations
    ]
    
    # Sponsor
    sponsor_module = protocol.get('sponsorCollaboratorsModule', {})
    lead_sponsor = sponsor_module.get('leadSponsor', {}).get('name', '')
    
    return {
        'nct_id': nct_id,
        'title': title,
        'status': overall_status,
        'conditions': conditions,
        'eligibility_criteria': eligibility_criteria,
        'min_age': min_age,
        'max_age': max_age,
        'sex': sex,
        'healthy_volunteers': healthy_volunteers,
        'interventions': intervention_list,
        'brief_summary': brief_summary,
        'detailed_description': detailed_description,
        'locations': location_list,
        'lead_sponsor': lead_sponsor,
        'raw_data': trial  # Keep raw data for reference
    }


def save_trials(trials: List[Dict[str, Any]], filename: str = "trials.json"):
    """
    Save trials to JSON file.
    
    Args:
        trials: List of trial dictionaries
        filename: Output filename
    """
    output_path = RAW_DATA_DIR / filename
    
    with open(output_path, 'w') as f:
        json.dump(trials, f, indent=2)
    
    logger.info(f"Saved {len(trials)} trials to {output_path}")


def load_trials(filename: str = "trials.json") -> List[Dict[str, Any]]:
    """
    Load trials from JSON file.
    
    Args:
        filename: Input filename
        
    Returns:
        List of trial dictionaries
    """
    input_path = RAW_DATA_DIR / filename
    
    if not input_path.exists():
        logger.error(f"File not found: {input_path}")
        return []
    
    with open(input_path, 'r') as f:
        trials = json.load(f)
    
    logger.info(f"Loaded {len(trials)} trials from {input_path}")
    return trials


def main():
    """Main function to fetch and save clinical trials."""
    logger.info("Starting clinical trial data acquisition")
    
    # Initialize API client
    api = ClinicalTrialsAPI()
    
    # Calculate trials per disease
    trials_per_disease = MAX_TRIALS // len(DISEASE_AREAS) + 10  # +10 for overlap
    
    # Fetch trials
    raw_trials = api.fetch_trials_by_diseases(DISEASE_AREAS, trials_per_disease)
    
    # Limit to max trials
    raw_trials = raw_trials[:MAX_TRIALS]
    
    # Parse trials
    logger.info("Parsing trial data...")
    parsed_trials = []
    for trial in tqdm(raw_trials, desc="Parsing trials"):
        try:
            parsed = parse_trial_data(trial)
            parsed_trials.append(parsed)
        except Exception as e:
            logger.error(f"Error parsing trial: {e}")
            continue
    
    # Save raw and parsed data
    save_trials(raw_trials, "trials_raw.json")
    save_trials(parsed_trials, "trials_parsed.json")
    
    logger.info(f"Successfully fetched and parsed {len(parsed_trials)} trials")
    
    # Print summary
    print(f"\n{'='*60}")
    print(f"Clinical Trial Data Acquisition Summary")
    print(f"{'='*60}")
    print(f"Total trials fetched: {len(parsed_trials)}")
    print(f"Disease areas covered: {', '.join(DISEASE_AREAS)}")
    print(f"Output location: {RAW_DATA_DIR}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
