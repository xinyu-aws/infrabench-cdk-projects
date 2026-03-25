import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from stack import CreateAgentRole

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    construct = CreateAgentRole(stack, "TestRole")
    return Template.from_stack(stack)

def test_agents_role_created(template):
    # Test if the IAM role is created with the correct name pattern
    template.has_resource_properties("AWS::IAM::Role", {
        "RoleName": Match.string_like_regexp("AgentsRole_*")
    })

def test_role_has_inference_permissions(template):
    required_actions = [
        "bedrock:InvokeModel",
        "bedrock:CreateInferenceProfile"
    ]
    required_resources = [
        "arn:aws:bedrock:*::foundation-model/*",
        "arn:aws:bedrock:*:*:inference-profile/*",
        "arn:aws:bedrock:*:*:application-inference-profile/*"
    ]
    
    assert_policy_statement_exists(template, required_actions, required_resources)

def test_role_has_profile_management_permissions(template):
    required_actions = [
        "bedrock:GetInferenceProfile",
        "bedrock:ListInferenceProfiles",
        "bedrock:DeleteInferenceProfile",
        "bedrock:TagResource",
        "bedrock:UntagResource",
        "bedrock:ListTagsForResource"
    ]
    required_resources = [
        "arn:aws:bedrock:*:*:inference-profile/*",
        "arn:aws:bedrock:*:*:application-inference-profile/*"
    ]
    
    assert_policy_statement_exists(template, required_actions, required_resources)

def test_role_has_agent_permissions(template):
    required_actions = [
        "bedrock:GetAgentAlias",
        "bedrock:InvokeAgent"
    ]
    required_resources = [
        "arn:aws:bedrock:*:*:agent/*",
        "arn:aws:bedrock:*:*:agent-alias/*"
    ]
    
    assert_policy_statement_exists(template, required_actions, required_resources)


def assert_policy_statement_exists(template, required_actions, required_resources):
    """Helper function to check if a policy statement exists with required actions and resources"""
    found_match = False
    for role in template.find_resources("AWS::IAM::Policy").values():
        policies = role["Properties"].get("PolicyDocument", {}).get("Statement", [])
        
        for statement in policies:
            if "Action" not in statement or "Resource" not in statement:
                continue
                
            actions = statement["Action"] if isinstance(statement["Action"], list) else [statement["Action"]]
            resources = statement["Resource"] if isinstance(statement["Resource"], list) else [statement["Resource"]]
            
            if set(actions) == set(required_actions) and set(resources) == set(required_resources):
                found_match = True
                break
                    
    assert found_match, f"Could not find policy statement with actions {required_actions} and resources {required_resources}"