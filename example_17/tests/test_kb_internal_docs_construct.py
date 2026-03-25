import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import json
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
        "TestKB",
        source_bucket_name="test-bucket",
        source_path="test/path",
        account_id="123456789012",
        region="us-east-1",
        oss_collection_name="test-collection",
        knowledge_base_name="test-kb",
        knowledge_base_description="Test KB",
        embedding_model_id="test-model",
        layers=mock_layers
    )
    return Template.from_stack(stack)

def test_lambda_role_assignment(template):
    template.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Role": {
                "Fn::GetAtt": [
                    Match.string_like_regexp(".*KBSyncLambdaRole.*"),
                    "Arn"
                ]
            }
        }
    )
def test_lambda_properties(template):
    # Debug: Print all Lambda functions and their properties (optional)
    lambda_functions = template.find_resources("AWS::Lambda::Function")

    template.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Runtime": "python3.13",
            "Timeout": 300,
            "Handler": "index.handler",
            "Environment": {
                "Variables": {
                    "KNOWLEDGE_BASE_ID": Match.object_like({
                        "Fn::GetAtt": [
                            Match.string_like_regexp(".*KBforAgent.*"),
                            "KnowledgeBaseId"
                        ]
                    }),
                    "DATA_SOURCE_ID": Match.object_like({
                        "Fn::GetAtt": [
                            Match.string_like_regexp(".*kbdatasourceid.*"),
                            "DataSourceId"
                        ]
                    })
                }
            },
            "Role": Match.object_like({
                "Fn::GetAtt": [
                    Match.string_like_regexp(".*KBSyncLambdaRole.*"),
                    "Arn"
                ]
            })
        }
    )


def test_has_s3_notifications(template):
    template.has_resource_properties(
        "Custom::S3BucketNotifications",
        {
            "NotificationConfiguration": {
                "LambdaFunctionConfigurations": Match.array_with([
                    Match.object_like({
                        "Events": Match.array_with([
                            Match.string_like_regexp("s3:Object(Created|Removed):\\*")
                        ])
                    }),
                    Match.object_like({
                        "Events": Match.array_with([
                            Match.string_like_regexp("s3:Object(Created|Removed):\\*")
                        ])
                    })
                ])
            }
        }
    )

def test_has_powertools_layer(template):
# Test if the Lambda function has the AWS Lambda Powertools layer
    template.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Layers": Match.array_with([
                Match.string_like_regexp("arn:aws:lambda:.*:layer:powertools.*")
            ])
        }
    )

def test_has_bedrock_ingestion_permission(template):
    found = False
    
    # Get all resources from the template
    all_resources = template.to_json()['Resources']
    
    # Search through all resources in the template
    for resource_id, resource in all_resources.items():
        # Convert the resource to string to do a simple search
        resource_str = str(resource)
        if "bedrock:StartIngestionJob" in resource_str:
            print(f"\nFound bedrock:StartIngestionJob in resource: {resource_id}")
            print(json.dumps(resource, indent=2))
            found = True
            
    assert found, "bedrock:StartIngestionJob permission not found in any resource"