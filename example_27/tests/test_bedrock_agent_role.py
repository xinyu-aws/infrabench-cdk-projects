
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from bedrock_agent_construct import BedrockAgentConstruct

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    construct = BedrockAgentConstruct(
        stack,
        "TestBedrockAgent",
        agent_name="TestAgent",
        agent_alias_name="TestAlias",
        agent_model_id="anthropic.claude-v2",
        agent_description="Test Bedrock Agent"
    )
    return Template.from_stack(stack)

def test_agent_role_policies(template):
    # Find the role with the correct service principal
    agent_roles = template.find_resources("AWS::IAM::Role", {
        "Properties": {
            "AssumeRolePolicyDocument": {
                "Statement": [{
                    "Action": "sts:AssumeRole",
                    "Effect": "Allow",
                    "Principal": {
                        "Service": "bedrock.amazonaws.com"
                    }
                }]
            }
        }
    })

    # Get the first (and should be only) matching role
    agent_role_id = list(agent_roles.keys())[0]
    
    # Find the IAM policy resources
    policy_resources = template.find_resources("AWS::IAM::Policy")
    
    # Find policies that are attached to our role
    role_policies = [
        policy for policy in policy_resources.values()
        if policy["Properties"]["Roles"][0]["Ref"] == agent_role_id
    ]

    assert len(role_policies) > 0, "Role should have attached policies"
    
    # Get the policy statements from the first policy
    policy_statements = role_policies[0]["Properties"]["PolicyDocument"]["Statement"]
    
    # Check for Bedrock model permission with specific model ARN
    bedrock_statements = [
        statement for statement in policy_statements
        if statement.get("Action") == "bedrock:InvokeModel" and statement.get("Effect") == "Allow"
    ]
    assert len(bedrock_statements) == 1, "Should have exactly one bedrock:InvokeModel permission"
    
    # Verify the Bedrock model ARN structure
    bedrock_resource = bedrock_statements[0]["Resource"]
    assert bedrock_resource["Fn::Join"][0] == "", "Should use empty string as join delimiter"
    assert bedrock_resource["Fn::Join"][1][4] == "::foundation-model/anthropic.claude-v2", "Should reference the correct Bedrock model"

    # Check for Lambda function permission with specific function
    lambda_statements = [
        statement for statement in policy_statements
        if statement.get("Action") == "lambda:InvokeFunction" and statement.get("Effect") == "Allow"
    ]
    assert len(lambda_statements) == 1, "Should have exactly one lambda:InvokeFunction permission"
    lambda_resource = lambda_statements[0]["Resource"]["Fn::GetAtt"][0]
    assert Match.string_like_regexp("TestBedrockAgentAgentGroupLambda.*").test(lambda_resource), "Should reference the AgentGroupLambda"
    