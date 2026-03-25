import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import json
from stack.cdk import ImageContentSearchStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return ImageContentSearchStack(app, "TestStack")

@pytest.fixture
def template(stack):
    template_obj = Template.from_stack(stack)
    return template_obj

def test_cognito_user_pool_created(template):
    template.resource_count_is("AWS::Cognito::UserPool", 1)

def test_cognito_user_pool_email_attribute(template):
    template.has_resource_properties("AWS::Cognito::UserPool", {
        "AutoVerifiedAttributes": ["email"],
        "Schema": [{
            "Name": "email",
            "Required": True,
            "Mutable": True
        }]
    })

def test_cognito_user_pool_self_sign_up(template):
    template.has_resource_properties("AWS::Cognito::UserPool", {
        "AdminCreateUserConfig": {
            "AllowAdminCreateUserOnly": False
        },
        "EmailVerificationMessage": "The verification code to your new account is {####}",
        "EmailVerificationSubject": "Verify your new account"
    })

def test_cognito_user_pool_app_client(template):
    template.has_resource_properties("AWS::Cognito::UserPoolClient", {
        "SupportedIdentityProviders": ["COGNITO"],
        "AllowedOAuthFlows": ["implicit"],
        "AllowedOAuthFlowsUserPoolClient": True,
        "ExplicitAuthFlows": ["ALLOW_REFRESH_TOKEN_AUTH"],
        "AllowedOAuthScopes": ["phone", "email", "openid", "profile"]
    })

def test_cognito_user_pool_client_callback_urls(template):
    # Get the template as a dictionary
    template_dict = template.to_json()
    
    # Find the user pool client
    for resource in template_dict.get("Resources", {}).values():
        if resource.get("Type") == "AWS::Cognito::UserPoolClient":
            # Check that CallbackURLs contains a URL with the API Gateway endpoint
            callback_urls = resource.get("Properties", {}).get("CallbackURLs", [])
            assert len(callback_urls) > 0, "CallbackURLs should not be empty"
            
            # Check that the first callback URL is a Fn::Join that includes the API Gateway ID
            callback_url = callback_urls[0]
            assert isinstance(callback_url, dict) and "Fn::Join" in callback_url, "CallbackURL should be a Fn::Join"
            
            join_parts = callback_url["Fn::Join"][1]
            assert any("ICSAPIGATEWAY" in str(part) for part in join_parts), "CallbackURL should include the API Gateway ID"
            assert any("/web" in str(part) for part in join_parts), "CallbackURL should end with /web"
            return
    
    assert False, "No Cognito User Pool Client found"

def test_cognito_user_pool_domain(template):
    template.has_resource_properties("AWS::Cognito::UserPoolDomain", {
        "Domain": "image-content-search",
    })
