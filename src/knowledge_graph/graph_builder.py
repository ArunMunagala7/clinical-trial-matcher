"""
Build knowledge graph from clinical trial data.
"""
import json
from typing import List, Dict, Any
from tqdm import tqdm

from .neo4j_client import Neo4jClient
from .schema import GraphSchema
from .entity_extractor import EntityExtractor
from ..utils import setup_logger, RAW_DATA_DIR, PROCESSED_DATA_DIR

logger = setup_logger(__name__)


class GraphBuilder:
    """Build knowledge graph from parsed clinical trial data."""
    
    def __init__(self, neo4j_client: Neo4jClient = None):
        """
        Initialize graph builder.
        
        Args:
            neo4j_client: Neo4j client instance
        """
        self.client = neo4j_client or Neo4jClient()
        self.extractor = EntityExtractor()
        self.schema = GraphSchema()
    
    def initialize_graph(self, clear_existing: bool = False):
        """
        Initialize graph database with constraints and indexes.
        
        Args:
            clear_existing: Whether to clear existing data
        """
        if clear_existing:
            logger.warning("Clearing existing graph data...")
            self.client.clear_database()
        
        logger.info("Creating constraints and indexes...")
        self.client.create_constraints()
        self.client.create_indexes()
        logger.info("Graph initialization complete")
    
    def create_trial_node(self, trial_data: Dict[str, Any]) -> bool:
        """
        Create Trial node in the graph.
        
        Args:
            trial_data: Parsed trial data
            
        Returns:
            True if successful
        """
        try:
            # Extract age range
            min_age, max_age = self.extractor.extract_age_range(
                trial_data.get('min_age', ''),
                trial_data.get('max_age', '')
            )
            
            properties = {
                'nct_id': trial_data['nct_id'],
                'title': trial_data['title'],
                'status': trial_data.get('status', 'UNKNOWN'),
                'min_age': min_age,
                'max_age': max_age,
                'sex': trial_data.get('sex', 'ALL'),
                'healthy_volunteers': trial_data.get('healthy_volunteers', False),
                'brief_summary': trial_data.get('brief_summary', '')[:1000],  # Limit length
                'sponsor': trial_data.get('lead_sponsor', '')
            }
            
            query, params = self.schema.get_create_node_query('Trial', properties)
            self.client.execute_write(query, params)
            return True
        
        except Exception as e:
            logger.error(f"Error creating Trial node for {trial_data.get('nct_id')}: {e}")
            return False
    
    def create_condition_nodes(self, conditions: List[str]) -> List[str]:
        """
        Create Condition nodes.
        
        Args:
            conditions: List of condition names
            
        Returns:
            List of created condition names
        """
        created = []
        for condition in conditions:
            if not condition or len(condition) < 2:
                continue
            
            try:
                properties = {'name': condition.strip()}
                query, params = self.schema.get_create_node_query('Condition', properties)
                self.client.execute_write(query, params)
                created.append(condition.strip())
            except Exception as e:
                logger.debug(f"Error creating Condition node '{condition}': {e}")
        
        return created
    
    def create_intervention_nodes(self, interventions: List[Dict[str, Any]]) -> List[str]:
        """
        Create Intervention nodes.
        
        Args:
            interventions: List of intervention dictionaries
            
        Returns:
            List of created intervention names
        """
        created = []
        for intervention in interventions:
            name = intervention.get('name', '').strip()
            if not name:
                continue
            
            try:
                properties = {
                    'name': name,
                    'type': intervention.get('type', 'OTHER'),
                    'description': intervention.get('description', '')[:500]
                }
                query, params = self.schema.get_create_node_query('Intervention', properties)
                self.client.execute_write(query, params)
                created.append(name)
            except Exception as e:
                logger.debug(f"Error creating Intervention node '{name}': {e}")
        
        return created
    
    def create_criterion_nodes(self, criteria: List[Dict[str, Any]]) -> List[str]:
        """
        Create EligibilityCriterion nodes.
        
        Args:
            criteria: List of criterion dictionaries
            
        Returns:
            List of created criterion IDs
        """
        created = []
        for criterion in criteria:
            try:
                properties = {
                    'criterion_id': criterion['criterion_id'],
                    'type': criterion['type'],
                    'text': criterion['text'][:1000],  # Limit text length
                    'category': criterion.get('category', 'other'),
                    'structured_data': json.dumps(criterion.get('structured_data', {}))
                }
                query, params = self.schema.get_create_node_query('EligibilityCriterion', properties)
                self.client.execute_write(query, params)
                created.append(criterion['criterion_id'])
            except Exception as e:
                logger.debug(f"Error creating Criterion node: {e}")
        
        return created
    
    def create_location_nodes(self, locations: List[Dict[str, Any]]) -> int:
        """
        Create Location nodes.
        
        Args:
            locations: List of location dictionaries
            
        Returns:
            Number of locations created
        """
        created = 0
        for location in locations:
            country = location.get('country', '').strip()
            if not country:
                continue
            
            try:
                properties = {
                    'facility': location.get('facility', '')[:200],
                    'city': location.get('city', ''),
                    'state': location.get('state', ''),
                    'country': country
                }
                
                # Create a unique identifier for the location
                loc_id = f"{properties['facility']}_{properties['city']}_{properties['country']}"
                
                # Use MERGE to avoid duplicates
                query = """
                MERGE (l:Location {
                    facility: $facility,
                    city: $city,
                    state: $state,
                    country: $country
                })
                RETURN l
                """
                self.client.execute_write(query, properties)
                created += 1
            except Exception as e:
                logger.debug(f"Error creating Location node: {e}")
        
        return created
    
    def create_relationships(self, nct_id: str, entities: Dict[str, Any]):
        """
        Create relationships between trial and its entities.
        
        Args:
            nct_id: Trial NCT ID
            entities: Extracted entities dictionary
        """
        # Trial -> Conditions
        for condition in entities.get('conditions', []):
            try:
                query = """
                MATCH (t:Trial {nct_id: $nct_id})
                MATCH (c:Condition {name: $condition})
                MERGE (t)-[:HAS_CONDITION]->(c)
                """
                self.client.execute_write(query, {'nct_id': nct_id, 'condition': condition})
            except Exception as e:
                logger.debug(f"Error creating HAS_CONDITION relationship: {e}")
        
        # Trial -> Interventions
        for intervention in entities.get('interventions', []):
            intervention_name = intervention.get('name', '').strip()
            if not intervention_name:
                continue
            
            try:
                query = """
                MATCH (t:Trial {nct_id: $nct_id})
                MATCH (i:Intervention {name: $intervention})
                MERGE (t)-[:REQUIRES_INTERVENTION]->(i)
                """
                self.client.execute_write(query, {'nct_id': nct_id, 'intervention': intervention_name})
            except Exception as e:
                logger.debug(f"Error creating REQUIRES_INTERVENTION relationship: {e}")
        
        # Trial -> Criteria
        for idx, criterion in enumerate(entities.get('criteria', [])):
            try:
                query = """
                MATCH (t:Trial {nct_id: $nct_id})
                MATCH (c:EligibilityCriterion {criterion_id: $criterion_id})
                MERGE (t)-[:HAS_CRITERION {criterion_order: $order}]->(c)
                """
                self.client.execute_write(query, {
                    'nct_id': nct_id,
                    'criterion_id': criterion['criterion_id'],
                    'order': idx
                })
            except Exception as e:
                logger.debug(f"Error creating HAS_CRITERION relationship: {e}")
        
        # Trial -> Locations
        for location in entities.get('locations', []):
            if not location.get('country'):
                continue
            
            try:
                query = """
                MATCH (t:Trial {nct_id: $nct_id})
                MATCH (l:Location {facility: $facility, city: $city, country: $country})
                MERGE (t)-[:LOCATED_AT]->(l)
                """
                self.client.execute_write(query, {
                    'nct_id': nct_id,
                    'facility': location.get('facility', '')[:200],
                    'city': location.get('city', ''),
                    'country': location.get('country', '')
                })
            except Exception as e:
                logger.debug(f"Error creating LOCATED_AT relationship: {e}")
    
    def build_graph_from_trials(self, trials: List[Dict[str, Any]]):
        """
        Build complete graph from list of trials.
        
        Args:
            trials: List of parsed trial data
        """
        logger.info(f"Building graph from {len(trials)} trials...")
        
        for trial in tqdm(trials, desc="Creating trial nodes"):
            # Create trial node
            self.create_trial_node(trial)
            
            # Extract entities
            entities = self.extractor.extract_all_entities(trial)
            
            # Create entity nodes
            self.create_condition_nodes(entities['conditions'])
            self.create_intervention_nodes(entities['interventions'])
            self.create_criterion_nodes(entities['criteria'])
            self.create_location_nodes(entities['locations'])
            
            # Create relationships
            self.create_relationships(trial['nct_id'], entities)
        
        # Print statistics
        stats = self.client.get_database_stats()
        logger.info("Graph building complete!")
        logger.info(f"Statistics: {json.dumps(stats, indent=2)}")
    
    def close(self):
        """Close database connection."""
        self.client.close()


def main():
    """Main function to build the knowledge graph."""
    logger.info("Starting knowledge graph construction")
    
    # Load parsed trials
    trials_file = RAW_DATA_DIR / "trials_parsed.json"
    if not trials_file.exists():
        logger.error(f"Trials file not found: {trials_file}")
        logger.error("Please run data acquisition first: python -m src.data_acquisition.fetch_trials")
        return
    
    with open(trials_file, 'r') as f:
        trials = json.load(f)
    
    logger.info(f"Loaded {len(trials)} trials")
    
    # Initialize graph builder
    builder = GraphBuilder()
    
    # Initialize graph (set clear_existing=True to start fresh)
    builder.initialize_graph(clear_existing=True)
    
    # Build graph
    builder.build_graph_from_trials(trials)
    
    # Save statistics
    stats = builder.client.get_database_stats()
    stats_file = PROCESSED_DATA_DIR / "graph_stats.json"
    with open(stats_file, 'w') as f:
        json.dump(stats, f, indent=2)
    
    logger.info(f"Graph statistics saved to {stats_file}")
    
    # Print summary
    print(f"\n{'='*60}")
    print(f"Knowledge Graph Construction Summary")
    print(f"{'='*60}")
    print(f"Trials: {stats.get('trials', 0)}")
    print(f"Conditions: {stats.get('conditions', 0)}")
    print(f"Interventions: {stats.get('interventions', 0)}")
    print(f"Eligibility Criteria: {stats.get('criteria', 0)}")
    print(f"Locations: {stats.get('locations', 0)}")
    print(f"Total Relationships: {stats.get('total_relationships', 0)}")
    print(f"{'='*60}\n")
    
    builder.close()


if __name__ == "__main__":
    main()
