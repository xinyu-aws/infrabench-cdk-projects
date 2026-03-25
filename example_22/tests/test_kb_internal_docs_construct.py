import re
import json
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from infra.constructs.kb_internal_docs_construct import KnowledgeBaseInternalDocsConstruct
from unittest.mock import MagicMock
import aws_cdk.aws_lambda as lambda_

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def mock_layers(stack):
    mock = MagicMock()
    
    # Create actual LayerVersion objects with minimal configuration
    mock.psycopg2_layer = lambda_.LayerVersion.from_layer_version_arn(
        stack,
        "MockPsycopg2Layer",
        "arn:aws:lambda:us-east-1:123456789012:layer:psycopg2:1"
    )
    
    mock.source_data_processing_layer = lambda_.LayerVersion.from_layer_version_arn(
        stack,
        "MockProcessingLayer",
        "arn:aws:lambda:us-east-1:123456789012:layer:processing:1"
    )
    
    mock.aws_lambda_powertools_layer = lambda_.LayerVersion.from_layer_version_arn(
        stack,
        "MockPowertoolsLayer",
        "arn:aws:lambda:us-east-1:123456789012:layer:powertools:1"
    )
    
    mock.requests_layer = lambda_.LayerVersion.from_layer_version_arn(
        stack,
        "MockRequestsLayer",
        "XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"
    )
    return mock

@pytest.fixture
def template(stack, mock_layers):
    construct = KnowledgeBaseInternalDocsConstruct(
        stack,
        "TestKBInternalDocs",
        source_bucket_name="test-bucket",
        source_path="test-path",
        account_id="123456789012",
        region="us-east-1",
        oss_collection_name="test-collection",
        knowledge_base_name="test-kb",
        knowledge_base_description="Test KB",
        embedding_model_id="test-model",
        layers=mock_layers
    )
    return Template.from_stack(stack)

def test_opensearch_collection_created(template):
    template.resource_count_is("AWS::OpenSearchServerless::Collection", 1)

def test_collection_configured_for_vector_search(template):
    template.has_resource_properties(
        "AWS::OpenSearchServerless::Collection",
        {
            "Name": "test-collection",
            "Type": "VECTORSEARCH"
        }
    )

def test_security_policies_created(template):
    # Test for the two security policies (encryption and network)
    template.resource_count_is("AWS::OpenSearchServerless::SecurityPolicy", 2)
    
    # Test for the data access policy
    template.resource_count_is("AWS::OpenSearchServerless::AccessPolicy", 1)

def test_policy_types(template):
    # Test encryption security policy
    template.has_resource_properties(
        "AWS::OpenSearchServerless::SecurityPolicy",
        {
            "Type": "encryption"
        }
    )
    
    # Test network security policy
    template.has_resource_properties(
        "AWS::OpenSearchServerless::SecurityPolicy",
        {
            "Type": "network"
        }
    )
    
    # Test data access policy
    template.has_resource_properties(
        "AWS::OpenSearchServerless::AccessPolicy",
        {
            "Type": "data",
        }
    )

def test_collection_dependencies(template):
    collection_resources = template.find_resources("AWS::OpenSearchServerless::Collection")
    for resource in collection_resources.values():
        depends_on = resource.get("DependsOn", [])
        
        # Print for debugging
        print(f"Found dependencies: {depends_on}")
        
        assert any(re.search(r".*EncryptionPolicy*", dep) for dep in depends_on), "Missing encryption policy dependency"
        assert any(re.search(r".*NetworkPolicy*", dep) for dep in depends_on), "Missing network policy dependency"
        assert any(re.search(r".*DataAccessPolicy*", dep) for dep in depends_on), "Missing data access policy dependency"

def test_kb_role_opensearch_permissions(template):
    # Debug: Print all IAM roles and their properties
    iam_roles = template.find_resources("AWS::IAM::Role")
    print("\nIAM Roles in template:")
    print(json.dumps(iam_roles, indent=2))

    # Find all IAM policy statements (both inline and attached)
    found_permission = False
    for role_id, role in template.find_resources("AWS::IAM::Role").items():
        # Check inline policies
        if "Policies" in role["Properties"]:
            for policy in role["Properties"]["Policies"]:
                for statement in policy["PolicyDocument"]["Statement"]:
                    if ("Action" in statement and 
                        "aoss:APIAccessAll" in statement["Action"] and 
                        statement["Effect"] == "Allow"):
                        found_permission = True
                        break

        # Check attached policies
        role_logical_id = role_id.split('.')[-1]
        attached_policies = template.find_resources("AWS::IAM::Policy")
        for policy in attached_policies.values():
            if policy["Properties"]["Roles"][0]["Ref"] == role_logical_id:
                statements = policy["Properties"]["PolicyDocument"]["Statement"]
                if not isinstance(statements, list):
                    statements = [statements]
                for statement in statements:
                    if ("Action" in statement and 
                        "aoss:APIAccessAll" in statement["Action"] and 
                        statement["Effect"] == "Allow"):
                        found_permission = True
                        break

    assert found_permission, "No role found with aoss:APIAccessAll permission"