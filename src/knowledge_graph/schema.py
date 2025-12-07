"""
Knowledge graph schema definition and management.
"""
from typing import Dict, List, Any
from ..utils import setup_logger

logger = setup_logger(__name__)


class GraphSchema:
    """Defines the knowledge graph schema for clinical trials."""
    
    # Node types
    NODE_TYPES = {
        'Trial': {
            'properties': [
                'nct_id',      # Unique identifier
                'title',       # Trial title
                'status',      # Recruitment status
                'phase',       # Trial phase
                'min_age',     # Minimum age
                'max_age',     # Maximum age
                'sex',         # Gender eligibility
                'healthy_volunteers',  # Accept healthy volunteers
                'brief_summary',
                'sponsor'
            ],
            'required': ['nct_id', 'title']
        },
        'Condition': {
            'properties': [
                'name',        # Condition/disease name
                'category'     # Disease category (optional)
            ],
            'required': ['name']
        },
        'Intervention': {
            'properties': [
                'name',        # Intervention name
                'type',        # Type (drug, procedure, etc.)
                'description'  # Description
            ],
            'required': ['name', 'type']
        },
        'EligibilityCriterion': {
            'properties': [
                'criterion_id',     # Unique ID
                'type',             # 'inclusion' or 'exclusion'
                'text',             # Criterion text
                'category',         # Category (age, condition, lab, etc.)
                'structured_data'   # JSON with parsed values
            ],
            'required': ['criterion_id', 'type', 'text']
        },
        'Patient': {
            'properties': [
                'patient_id',       # Unique patient ID
                'age',              # Age in years
                'sex',              # Gender
                'conditions',       # List of conditions
                'medications',      # List of medications
                'lab_values',       # Lab test results (JSON)
                'medical_history'   # Medical history summary
            ],
            'required': ['patient_id', 'age', 'sex']
        },
        'Location': {
            'properties': [
                'facility',    # Facility name
                'city',        # City
                'state',       # State/province
                'country'      # Country
            ],
            'required': ['country']
        }
    }
    
    # Relationship types
    RELATIONSHIP_TYPES = {
        'HAS_CONDITION': {
            'from': 'Trial',
            'to': 'Condition',
            'description': 'Trial studies this condition'
        },
        'REQUIRES_INTERVENTION': {
            'from': 'Trial',
            'to': 'Intervention',
            'description': 'Trial uses this intervention'
        },
        'HAS_CRITERION': {
            'from': 'Trial',
            'to': 'EligibilityCriterion',
            'description': 'Trial has this eligibility criterion',
            'properties': ['criterion_order']
        },
        'INCLUDES': {
            'from': 'EligibilityCriterion',
            'to': 'Condition',
            'description': 'Inclusion criterion mentions condition'
        },
        'EXCLUDES': {
            'from': 'EligibilityCriterion',
            'to': 'Condition',
            'description': 'Exclusion criterion mentions condition'
        },
        'LOCATED_AT': {
            'from': 'Trial',
            'to': 'Location',
            'description': 'Trial is conducted at this location'
        },
        'PATIENT_HAS_CONDITION': {
            'from': 'Patient',
            'to': 'Condition',
            'description': 'Patient has this condition'
        },
        'MATCHES': {
            'from': 'Patient',
            'to': 'Trial',
            'description': 'Patient matches this trial',
            'properties': ['match_score', 'match_reason', 'matched_by']
        }
    }
    
    @classmethod
    def get_create_node_query(cls, node_type: str, properties: Dict[str, Any]) -> tuple:
        """
        Generate Cypher query to create a node.
        
        Args:
            node_type: Type of node (e.g., 'Trial', 'Condition')
            properties: Node properties
            
        Returns:
            Tuple of (query_string, parameters)
        """
        if node_type not in cls.NODE_TYPES:
            raise ValueError(f"Unknown node type: {node_type}")
        
        # Filter properties based on schema
        valid_props = cls.NODE_TYPES[node_type]['properties']
        filtered_props = {k: v for k, v in properties.items() if k in valid_props}
        
        # Check required properties
        required_props = cls.NODE_TYPES[node_type]['required']
        for prop in required_props:
            if prop not in filtered_props:
                raise ValueError(f"Missing required property '{prop}' for node type '{node_type}'")
        
        # Build property string
        prop_keys = ', '.join(f"{k}: ${k}" for k in filtered_props.keys())
        
        query = f"""
        MERGE (n:{node_type} {{{prop_keys}}})
        RETURN n
        """
        
        return query, filtered_props
    
    @classmethod
    def get_create_relationship_query(
        cls,
        rel_type: str,
        from_node: Dict[str, Any],
        to_node: Dict[str, Any],
        rel_properties: Dict[str, Any] = None
    ) -> tuple:
        """
        Generate Cypher query to create a relationship.
        
        Args:
            rel_type: Type of relationship
            from_node: Source node (type and identifier)
            to_node: Target node (type and identifier)
            rel_properties: Relationship properties
            
        Returns:
            Tuple of (query_string, parameters)
        """
        if rel_type not in cls.RELATIONSHIP_TYPES:
            raise ValueError(f"Unknown relationship type: {rel_type}")
        
        rel_schema = cls.RELATIONSHIP_TYPES[rel_type]
        
        # Validate node types
        if from_node['type'] != rel_schema['from']:
            raise ValueError(f"Invalid source node type. Expected {rel_schema['from']}, got {from_node['type']}")
        if to_node['type'] != rel_schema['to']:
            raise ValueError(f"Invalid target node type. Expected {rel_schema['to']}, got {to_node['type']}")
        
        # Build match clauses
        from_match = f"(a:{from_node['type']} {{{from_node['id_key']}: $from_id}})"
        to_match = f"(b:{to_node['type']} {{{to_node['id_key']}: $to_id}})"
        
        # Build relationship properties
        if rel_properties:
            rel_props_str = '{' + ', '.join(f"{k}: ${k}" for k in rel_properties.keys()) + '}'
            rel_clause = f"[r:{rel_type} {rel_props_str}]"
        else:
            rel_clause = f"[r:{rel_type}]"
        
        query = f"""
        MATCH {from_match}
        MATCH {to_match}
        MERGE (a)-{rel_clause}->(b)
        RETURN r
        """
        
        parameters = {
            'from_id': from_node['id_value'],
            'to_id': to_node['id_value']
        }
        
        if rel_properties:
            parameters.update(rel_properties)
        
        return query, parameters
    
    @classmethod
    def validate_node(cls, node_type: str, properties: Dict[str, Any]) -> bool:
        """
        Validate node properties against schema.
        
        Args:
            node_type: Type of node
            properties: Node properties
            
        Returns:
            True if valid, False otherwise
        """
        if node_type not in cls.NODE_TYPES:
            logger.error(f"Unknown node type: {node_type}")
            return False
        
        schema = cls.NODE_TYPES[node_type]
        
        # Check required properties
        for prop in schema['required']:
            if prop not in properties:
                logger.error(f"Missing required property '{prop}' for {node_type}")
                return False
        
        return True
    
    @classmethod
    def get_schema_summary(cls) -> str:
        """
        Get a human-readable summary of the graph schema.
        
        Returns:
            Schema summary string
        """
        lines = ["Knowledge Graph Schema", "=" * 50, ""]
        
        lines.append("Node Types:")
        for node_type, schema in cls.NODE_TYPES.items():
            lines.append(f"  • {node_type}")
            lines.append(f"    Required: {', '.join(schema['required'])}")
            lines.append(f"    Properties: {', '.join(schema['properties'])}")
            lines.append("")
        
        lines.append("Relationship Types:")
        for rel_type, schema in cls.RELATIONSHIP_TYPES.items():
            lines.append(f"  • {rel_type}")
            lines.append(f"    ({schema['from']})-[{rel_type}]->({schema['to']})")
            lines.append(f"    Description: {schema['description']}")
            if 'properties' in schema:
                lines.append(f"    Properties: {', '.join(schema['properties'])}")
            lines.append("")
        
        return "\n".join(lines)
