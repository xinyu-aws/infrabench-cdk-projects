import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from stack import EndUserMessagingBedrockStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return EndUserMessagingBedrockStack(app, "TestStack")

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_lambda_has_whatsapp_messaging_permissions(template):
    """Test if Lambda has permissions to send and get WhatsApp messages"""
    required_actions = [
        "social-messaging:SendWhatsAppMessage",
        "social-messaging:GetWhatsAppMessageMedia"
    ]
    required_resources = [
        "arn:aws:social-messaging:*:*:phone-number-id/*"
    ]
    
    assert_policy_statement_exists(template, required_actions, required_resources)

def test_lambda_has_transcribe_permissions(template):
    """Test if Lambda has permissions to use Transcribe service"""
    required_actions = [
        "transcribe:*"
    ]
    required_resources = [
        "*"
    ]
    
    assert_policy_statement_exists(template, required_actions, required_resources)

def test_lambda_has_bedrock_invoke_permissions(template):
    """Test if Lambda has permissions to invoke Bedrock resources"""
    required_actions = [
        "bedrock:Invoke*"
    ]
    required_resources = [
        "arn:aws:bedrock:us-west-2::agent*",
        "arn:aws:bedrock:us-west-2::foundation-model/*",
        "arn:aws:bedrock:us-west-2::inference-profile/*"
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