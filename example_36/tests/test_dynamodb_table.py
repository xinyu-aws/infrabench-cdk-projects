import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from ddb_zero_etl.ddb_to_aoss_zero_etl_stack import DdbToAossZeroEtlStack
import json

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return DdbToAossZeroEtlStack(app, "TestStack")

@pytest.fixture
def template(stack):
    template_obj = Template.from_stack(stack)
    
    return template_obj



def test_dynamodb_table_created(template):
    # Test if the DynamoDB table is created
    template.resource_count_is("AWS::DynamoDB::GlobalTable", 1)

def test_dynamodb_table_properties(template):
    # Test if the DynamoDB table has the correct properties
    template.has_resource_properties("AWS::DynamoDB::GlobalTable", {
        "TableName": Match.string_like_regexp(r"ddb-to-aoss-\d+-table"),
        "AttributeDefinitions": Match.array_with([
            {"AttributeName": "id", "AttributeType": "S"},
            {"AttributeName": "timestamp", "AttributeType": "N"}
        ]),
        "KeySchema": Match.array_with([
            {"AttributeName": "id", "KeyType": "HASH"},
            {"AttributeName": "timestamp", "KeyType": "RANGE"}
        ]),
        "BillingMode": "PAY_PER_REQUEST",
        "Replicas": Match.array_with([
            Match.object_like({
                "PointInTimeRecoverySpecification": {
                    "PointInTimeRecoveryEnabled": True
                }
            })
        ]),
        "StreamSpecification": {"StreamViewType": "NEW_IMAGE"}
    })


def test_dynamodb_table_removal_policy(template):
    # Test if the DynamoDB table has the correct removal policy
    template.has_resource("AWS::DynamoDB::GlobalTable", {
        "UpdateReplacePolicy": "Delete",
        "DeletionPolicy": "Delete"
    })
