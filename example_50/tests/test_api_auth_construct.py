import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from infra.graphql_api_construct.api_auth_construct import ApiAuthConstruct

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    construct = ApiAuthConstruct(
        stack, 
        "TestApiAuth",
        agent_id="test-agent-id",
        agent_alias_id="test-alias-id",
        region="us-east-1",
        account="123456789012",
        redirect_uri="https://example.com/callback"
    )
    return Template.from_stack(stack)

def test_cognito_user_pool_properties(template):
    template.has_resource_properties("AWS::Cognito::UserPool", {
        "AutoVerifiedAttributes": ["email"],
        "MfaConfiguration": "ON",
        "UserPoolAddOns": {
            "AdvancedSecurityMode": "ENFORCED"
        },
        "AccountRecoverySetting": {
            "RecoveryMechanisms": [
                {
                    "Name": "verified_email",
                    "Priority": 1
                }
            ]
        },
        "EnabledMfas": ["SOFTWARE_TOKEN_MFA"],
        "Policies": {
            "PasswordPolicy": {
                "MinimumLength": 8,
                "RequireLowercase": True,
                "RequireUppercase": True,
                "RequireNumbers": True,
                "RequireSymbols": True
            }
        }
    })

def test_cognito_user_pool_removal_policy(template):
    template.has_resource("AWS::Cognito::UserPool", {
        "DeletionPolicy": "Delete",
        "UpdateReplacePolicy": "Delete"
    })
