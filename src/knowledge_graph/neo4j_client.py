"""
Neo4j database client and connection management.
"""
from neo4j import GraphDatabase
from typing import List, Dict, Any, Optional
import time

from ..utils import setup_logger, NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD

logger = setup_logger(__name__)


class Neo4jClient:
    """Client for interacting with Neo4j database."""
    
    def __init__(self, uri: str = None, username: str = None, password: str = None):
        """
        Initialize Neo4j client.
        
        Args:
            uri: Neo4j connection URI
            username: Neo4j username
            password: Neo4j password
        """
        self.uri = uri or NEO4J_URI
        self.username = username or NEO4J_USERNAME
        self.password = password or NEO4J_PASSWORD
        
        logger.info(f"Connecting to Neo4j at {self.uri}")
        
        try:
            self.driver = GraphDatabase.driver(
                self.uri,
                auth=(self.username, self.password)
            )
            # Test connection
            self.driver.verify_connectivity()
            logger.info("Successfully connected to Neo4j")
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            raise
    
    def close(self):
        """Close the database connection."""
        if self.driver:
            self.driver.close()
            logger.info("Closed Neo4j connection")
    
    def __enter__(self):
        """Context manager entry."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
    
    def execute_query(self, query: str, parameters: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """
        Execute a Cypher query.
        
        Args:
            query: Cypher query string
            parameters: Query parameters
            
        Returns:
            List of result records
        """
        if parameters is None:
            parameters = {}
        
        with self.driver.session() as session:
            result = session.execute_read(
                lambda tx: [record.data() for record in tx.run(query, parameters)]
            )
            return result
    
    def execute_write(self, query: str, parameters: Dict[str, Any] = None) -> Any:
        """
        Execute a write transaction.
        
        Args:
            query: Cypher query string
            parameters: Query parameters
            
        Returns:
            Query result
        """
        if parameters is None:
            parameters = {}
        
        with self.driver.session() as session:
            result = session.execute_write(
                lambda tx: tx.run(query, parameters).data()
            )
            return result
    
    def clear_database(self):
        """Delete all nodes and relationships in the database."""
        logger.warning("Clearing entire database...")
        query = "MATCH (n) DETACH DELETE n"
        self.execute_write(query)
        logger.info("Database cleared")
    
    def create_constraints(self):
        """Create uniqueness constraints for node types."""
        constraints = [
            "CREATE CONSTRAINT trial_nct_id IF NOT EXISTS FOR (t:Trial) REQUIRE t.nct_id IS UNIQUE",
            "CREATE CONSTRAINT condition_name IF NOT EXISTS FOR (c:Condition) REQUIRE c.name IS UNIQUE",
            "CREATE CONSTRAINT intervention_name IF NOT EXISTS FOR (i:Intervention) REQUIRE i.name IS UNIQUE",
            "CREATE CONSTRAINT patient_id IF NOT EXISTS FOR (p:Patient) REQUIRE p.patient_id IS UNIQUE",
        ]
        
        for constraint in constraints:
            try:
                self.execute_write(constraint)
                logger.info(f"Created constraint: {constraint.split('FOR')[1].split('REQUIRE')[0].strip()}")
            except Exception as e:
                # Constraint might already exist
                logger.debug(f"Constraint creation note: {e}")
    
    def create_indexes(self):
        """Create indexes for better query performance."""
        indexes = [
            "CREATE INDEX trial_status IF NOT EXISTS FOR (t:Trial) ON (t.status)",
            "CREATE INDEX condition_name_idx IF NOT EXISTS FOR (c:Condition) ON (c.name)",
            "CREATE INDEX patient_age IF NOT EXISTS FOR (p:Patient) ON (p.age)",
        ]
        
        for index in indexes:
            try:
                self.execute_write(index)
                logger.info(f"Created index: {index.split('FOR')[1].split('ON')[0].strip()}")
            except Exception as e:
                logger.debug(f"Index creation note: {e}")
    
    def get_node_count(self, label: str) -> int:
        """
        Get count of nodes with a specific label.
        
        Args:
            label: Node label
            
        Returns:
            Number of nodes
        """
        query = f"MATCH (n:{label}) RETURN count(n) as count"
        result = self.execute_query(query)
        return result[0]['count'] if result else 0
    
    def get_relationship_count(self, rel_type: str = None) -> int:
        """
        Get count of relationships.
        
        Args:
            rel_type: Relationship type (optional)
            
        Returns:
            Number of relationships
        """
        if rel_type:
            query = f"MATCH ()-[r:{rel_type}]->() RETURN count(r) as count"
        else:
            query = "MATCH ()-[r]->() RETURN count(r) as count"
        
        result = self.execute_query(query)
        return result[0]['count'] if result else 0
    
    def get_database_stats(self) -> Dict[str, int]:
        """
        Get overall database statistics.
        
        Returns:
            Dictionary with node and relationship counts
        """
        stats = {
            'trials': self.get_node_count('Trial'),
            'conditions': self.get_node_count('Condition'),
            'interventions': self.get_node_count('Intervention'),
            'criteria': self.get_node_count('EligibilityCriterion'),
            'patients': self.get_node_count('Patient'),
            'locations': self.get_node_count('Location'),
            'total_relationships': self.get_relationship_count(),
        }
        return stats
    
    def find_trials_by_condition(self, condition: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Find trials related to a specific condition.
        
        Args:
            condition: Condition name
            limit: Maximum number of results
            
        Returns:
            List of trial nodes
        """
        query = """
        MATCH (t:Trial)-[:HAS_CONDITION]->(c:Condition)
        WHERE toLower(c.name) CONTAINS toLower($condition)
        RETURN t.nct_id as nct_id, t.title as title, 
               t.status as status, c.name as condition
        LIMIT $limit
        """
        return self.execute_query(query, {'condition': condition, 'limit': limit})
    
    def find_similar_trials(self, nct_id: str, limit: int = 5) -> List[Dict[str, Any]]:
        """
        Find trials similar to a given trial based on conditions and interventions.
        
        Args:
            nct_id: NCT ID of the reference trial
            limit: Maximum number of results
            
        Returns:
            List of similar trials
        """
        query = """
        MATCH (t1:Trial {nct_id: $nct_id})-[:HAS_CONDITION]->(c:Condition)<-[:HAS_CONDITION]-(t2:Trial)
        WHERE t1 <> t2
        WITH t2, count(c) as common_conditions
        OPTIONAL MATCH (t1)-[:REQUIRES_INTERVENTION]->(i:Intervention)<-[:REQUIRES_INTERVENTION]-(t2)
        WITH t2, common_conditions, count(i) as common_interventions
        RETURN t2.nct_id as nct_id, t2.title as title,
               common_conditions, common_interventions,
               (common_conditions + common_interventions) as similarity_score
        ORDER BY similarity_score DESC
        LIMIT $limit
        """
        return self.execute_query(query, {'nct_id': nct_id, 'limit': limit})
