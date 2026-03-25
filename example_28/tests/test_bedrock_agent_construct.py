import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from importlib import import_module

# Import the module dynamically to avoid issues with 'lambda' in the name
bedrock_agent_construct = import_module('bedrock_agent_construct')
BedrockAgentConstruct = bedrock_agent_construct.BedrockAgentConstruct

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
        agent_description="Test Agent Description"
    )
    return Template.from_stack(stack)

def test_action_group_lambda_created(template):
    # Test if the Lambda function is created
    template.resource_count_is("AWS::Lambda::Function", 1)

def test_action_group_lambda_properties(template):
    template.has_resource_properties("AWS::Lambda::Function", {
        "Runtime": "python3.13",
        "Timeout": 60,
        "MemorySize": 1024,
        "Handler": "action_group.lambda_handler",
        "Code": {
            "S3Bucket": {
                "Fn::Sub": Match.string_like_regexp("cdk-.*-assets-\${AWS::AccountId}-\${AWS::Region}")
            },
            "S3Key": Match.any_value()
        }
    })


def test_action_group_lambda_role(template):
    # Test if the IAM role for the Lambda function is created
    template.has_resource_properties("AWS::IAM::Role", {
        "AssumeRolePolicyDocument": {
            "Statement": [{
                "Action": "sts:AssumeRole",
                "Effect": "Allow",
                "Principal": {
                    "Service": "lambda.amazonaws.com"
                }
            }]
        },
    })

def test_action_group_lambda_role_policies(template):
    # Find the IAM role
    roles = template.find_resources("AWS::IAM::Role")
    role = next(iter(roles.values()))
    
    required_actions = {
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents",
        "logs:DescribeLogStreams",
        "logs:PutSubscriptionFilter"
    }
    
    found_actions = set()
    
    # Check inline policies (if any)
    policies = role["Properties"].get("Policies", [])
    for policy in policies:
        statements = policy["PolicyDocument"]["Statement"]
        if isinstance(statements, dict):
            statements = [statements]
        for statement in statements:
            actions = statement.get("Action", [])
            if isinstance(actions, str):
                actions = [actions]
            found_actions.update([action for action in actions if "logs:" in action])
    
    # Assert that required actions are included
    missing_actions = required_actions - found_actions
    assert not missing_actions, f"Missing required CloudWatch Logs permissions in inline policies: {missing_actions}"